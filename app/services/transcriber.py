import requests
from pathlib import Path
from faster_whisper import WhisperModel
import subprocess

"""Транскрибация локально через faster-whisper на хосте"""
def transcribe_local(audio_path: str, model_size: str = "medium") -> dict:
    if not Path(audio_path).exists():
        raise FileNotFoundError(f"Файл не найден: {audio_path}")
    model = WhisperModel(model_size, device="auto", compute_type="auto")
    segments_iter, info = model.transcribe(
        audio_path,
        language="ru",
        beam_size=5,
        vad_filter=True,
        condition_on_previous_text=True,
    )
    segments = []
    for seg in segments_iter:
        segments.append({
            "start": round(seg.start, 2),
            "end": round(seg.end, 2),
            "text": seg.text.strip(),
        })
    return {
        "language": info.language,
        "duration": info.duration,
        "segments": segments,
    }

"""резка аудио на части через ffmpeg, чтобы обойти лимиты API на размер файла"""
def split_audio(audio_path, segment_seconds=300):
    audio_path = Path(audio_path)
    parts_dir = audio_path.parent / f"{audio_path.stem}_parts"
    parts_dir.mkdir(exist_ok=True)
    for old in parts_dir.glob("part*"):
        old.unlink()
    pattern = str(parts_dir / f"part%03d{audio_path.suffix}")
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(audio_path),
            "-f", "segment",
            "-segment_time", str(segment_seconds),
            "-c", "copy",
            pattern,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    parts = sorted(parts_dir.glob("part*"))
    return [str(p) for p in parts], str(parts_dir)

"""Получение длительности аудио через ffprobe"""
def get_duration(audio_path):
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(result.stdout.strip())

"""Транскрибация через API"""
def transcribe_api(audio_path, base_url, api_key, model="whisper-large-v3"):
    parts, parts_dir = split_audio(audio_path, segment_seconds=300)
    all_segments = []
    total_duration = get_duration(audio_path)
    language = "ru"
    for part_path in parts:
        url = base_url.rstrip("/") + "/audio/transcriptions"
        headers = {"Authorization": f"Bearer {api_key}"}
        with open(part_path, "rb") as f:
            files = {"file": f}
            data = {"model": model, "language": "ru"}
            for attempt in range(2):
                try:
                    resp = requests.post(url, headers=headers, files=files, data=data, timeout=(10, 120))
                    break
                except requests.exceptions.ReadTimeout:
                    if attempt == 1:
                        raise
                f.seek(0)
        if resp.status_code == 401:
            raise ValueError("Неверный API-ключ. Проверьте ключ.")
        if resp.status_code == 403:
            raise ValueError("Доступ запрещён. Проверьте, что у ключа есть доступ к модели.")
        if resp.status_code == 429:
            raise ValueError("Слишком много запросов. Подождите.")
        if not resp.ok:
            raise ValueError(f"Ошибка API ({resp.status_code}): {resp.text}")
        result = resp.json()
        language = result.get("language", language)
        segments = result.get("segments", [])
        if not segments and result.get("text"):
            segments = [{"start": 0, "end": 0, "text": result["text"]}]
        all_segments.extend(segments)
    for part_path in parts:
        Path(part_path).unlink(missing_ok=True)
    Path(parts_dir).rmdir()
    return {
        "language": language,
        "duration": total_duration,
        "segments": all_segments,
    }