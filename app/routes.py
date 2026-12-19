from app.database import get_db
from fastapi import APIRouter, Request, Depends, UploadFile, File, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from pathlib import Path
import uuid
import requests
import json
import markdown
from app.models import Lecture, Transcript, Summary
from app.services.transcriber import transcribe_local, transcribe_api
from app.services.summarizer import summarize_local, summarize_api

"""Обработка http-запросов"""
router = APIRouter()
templates = Jinja2Templates(directory="templates")
audio_dir = Path("data/audio")
audio_dir.mkdir(parents=True, exist_ok=True)

"""Главная страница показывает список лекций"""
@router.get("/", response_class=HTMLResponse)
def index(request: Request, db: Session = Depends(get_db)):
    lectures = db.query(Lecture).order_by(Lecture.created_at.desc()).all()
    grouped = {}
    for l in lectures:
        grouped.setdefault(l.subject, []).append(l)
    return templates.TemplateResponse("index.html", {"request": request, "grouped": grouped})

"""Загрузка файлов"""
@router.post("/upload")
async def upload(
    title: str = Form(...),
    subject: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    ext = Path(file.filename).suffix or ".mp3"
    filename = f"{uuid.uuid4().hex}{ext}"
    audio_path = audio_dir / filename
    with open(audio_path, "wb") as f:
        content = await file.read()
        f.write(content)
    lecture = Lecture(
        title=title,
        subject=subject,
        audio_path=str(audio_path),
        status="uploaded",
    )
    db.add(lecture)
    db.commit()
    db.refresh(lecture)
    return RedirectResponse(url=f"/lecture/{lecture.id}", status_code=303)

"""Транскрибация"""
@router.post("/transcribe/{lecture_id}")
async def transcribe_lecture(
    lecture_id: int,
    mode: str = Form(...),
    base_url: str = Form(""),
    api_key: str = Form(""),
    model: str = Form(""),
    db: Session = Depends(get_db),
):
    lecture = db.query(Lecture).filter(Lecture.id == lecture_id).first()
    if not lecture:
        return RedirectResponse(url="/", status_code=303)
    try:
        if mode == "local":
            result = transcribe_local(lecture.audio_path, model_size="medium")
        else:
            result = transcribe_api(
                lecture.audio_path,
                base_url,
                api_key,
                model or "whisper-large-v3",
            )
    except (ValueError, FileNotFoundError, requests.exceptions.RequestException) as e:
        return RedirectResponse(url=f"/lecture/{lecture_id}?error={e}", status_code=303)
    segments_json = json.dumps(result["segments"], ensure_ascii=False)
    model_used = "medium" if mode == "local" else (model or "whisper-large-v3")
    api_base_url = base_url or None if mode == "api" else None
    if lecture.transcript:
        lecture.transcript.language = result["language"]
        lecture.transcript.duration_sec = int(result["duration"])
        lecture.transcript.segments_json = segments_json
        lecture.transcript.model_used = model_used
        lecture.transcript.api_base_url = api_base_url
    else:
        transcript = Transcript(
            lecture_id=lecture.id,
            language=result["language"],
            duration_sec=int(result["duration"]),
            segments_json=segments_json,
            model_used=model_used,
            api_base_url=api_base_url,
        )
        db.add(transcript)
    lecture.status = "transcribed"
    db.commit()
    return RedirectResponse(url=f"/lecture/{lecture_id}", status_code=303)

"""Поиск лекции по id и отдача lecture.html """
@router.get("/lecture/{lecture_id}", response_class=HTMLResponse)
def lecture_page(lecture_id: int, request: Request, db: Session = Depends(get_db)):
    lecture = db.query(Lecture).filter(Lecture.id == lecture_id).first()
    return templates.TemplateResponse("lecture.html", {"request": request, "lecture": lecture})

"""Парсит segments_json в список сегментов, передаёт в шаблон"""
@router.get("/lecture/{lecture_id}/transcript", response_class=HTMLResponse)
def transcript_page(lecture_id: int, request: Request, db: Session = Depends(get_db)):
    lecture = db.query(Lecture).filter(Lecture.id == lecture_id).first()
    segments = []
    if lecture and lecture.transcript:
        segments = json.loads(lecture.transcript.segments_json)
    return templates.TemplateResponse(
        "transcript.html",
        {"request": request, "lecture": lecture, "segments": segments},
    )

"""Страница конспекта, конвертирует markdown в HTML"""
@router.get("/lecture/{lecture_id}/summary", response_class=HTMLResponse)
def summary_page(lecture_id: int, request: Request, db: Session = Depends(get_db)):
    lecture = db.query(Lecture).filter(Lecture.id == lecture_id).first()
    summary_html = None
    if lecture and lecture.summary:
        summary_html = markdown.markdown(
            lecture.summary.text,
            extensions=["fenced_code"]
        )
    return templates.TemplateResponse(
        "summary.html",
        {"request": request, "lecture": lecture, "summary_html": summary_html},
    )

"""Удаление с диска аудиозаписи и записи в БД"""
@router.post("/lecture/{lecture_id}/delete")
def delete_lecture(lecture_id: int, db: Session = Depends(get_db)):
    lecture = db.query(Lecture).filter(Lecture.id == lecture_id).first()
    if lecture:
        if lecture.audio_path:
            audio_file = Path(lecture.audio_path)
            if audio_file.exists():
                audio_file.unlink()
        db.delete(lecture)
        db.commit()
    return RedirectResponse(url="/", status_code=303)

"""Конспект, проверка транскрипта и склеивание текста сегментов """
@router.post("/summarize/{lecture_id}")
async def summarize_lecture(
    lecture_id: int,
    mode: str = Form(...),
    base_url: str = Form(""),
    api_key: str = Form(""),
    model: str = Form(""),
    db: Session = Depends(get_db),
):
    lecture = db.query(Lecture).filter(Lecture.id == lecture_id).first()
    if not lecture:
        return RedirectResponse(url="/", status_code=303)
    if not lecture.transcript:
        return RedirectResponse(
            url=f"/lecture/{lecture_id}?error=Сначала нужна транскрибация",
            status_code=303,
        )
    segments = json.loads(lecture.transcript.segments_json)
    transcript_text = "\n".join(seg["text"] for seg in segments)
    try:
        if mode == "local":
            result = summarize_local(transcript_text)
        else:
            result = summarize_api(
                transcript_text,
                base_url,
                api_key,
                model or "deepseek/deepseek-v4-flash-0731",
            )
    except (ValueError, requests.exceptions.RequestException) as e:
        return RedirectResponse(url=f"/lecture/{lecture_id}?error={e}", status_code=303)
    if lecture.summary:
        lecture.summary.text = result["text"]
        lecture.summary.model_used = result["model"]
        lecture.summary.api_base_url = result["base_url"]
    else:
        summary = Summary(
            lecture_id=lecture.id,
            text=result["text"],
            model_used=result["model"],
            api_base_url=result["base_url"],
        )
        db.add(summary)

    lecture.status = "summarized"
    db.commit()
    return RedirectResponse(url=f"/lecture/{lecture_id}", status_code=303)