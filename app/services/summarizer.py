import requests
import json

ollama_url = "http://localhost:11434/api/generate"
ollama_model_default = "qwen2.5:7b-instruct"
system_prompt = """Ты — помощник, который делает подробные конспекты учебных лекций.
Тебе дают расшифровку речи (ASR) с возможными артефактами: искажённые термины,
пропущенная пунктуация, повторы, оговорки, неверно распознанные имена и числа.

Твоя задача:
1. Написать подробный конспект лекции: все темы, определения, функции, примеры.
2. Исправить очевидные артефакты распознавания по контексту.
3. Не обрывать разделы на полуслове.
4. Писать на русском языке.
5. Формат: markdown — заголовки, списки, примеры кода в блоках ```python.
6. Если в тексте есть формулы, математические выражения, символы (интегралы, дроби,
   пределы, суммы, векторы, матрицы) — восстанавливай их в LaTeX.
   Используй $...$ для строчных формул и $$...$$ для блочных.
   Не упрощай определения и не меняй условия теорем.
   Формулы ОБЯЗАТЕЛЬНО оборачивай в $...$ (строчные) или $$...$$ (блочные).
   Не используй круглые скобки как делимитеры — только $...$ и $$...$$.
"""
part_prompt_template = """Ниже — часть расшифровки лекции (часть {part_num} из {total_parts}).
Сделай подробный конспект этой части по инструкции. Не обобщай, выписывай все темы и примеры.

Расшифровка части:
{transcript}
"""
reduce_prompt_template = """Ниже — конспекты нескольких частей одной лекции.
Объедини их в один подробный конспект: убери дубли, сохрани все темы, определения и примеры.
Не обобщай, не сокращай темы. Формат: markdown.

Конспекты частей:
{parts}
"""
api_prompt_template = """Ниже — расшифровка лекции целиком. Сделай подробный конспект по инструкции.

Расшифровка:
{transcript}
"""

def call_ollama(system, prompt, model):
    payload = {
        "model": model,
        "system": system,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2,
            "num_ctx": 8192,
            "num_predict": 3072,
        },
    }
    resp = requests.post(ollama_url, json=payload, timeout=900)
    resp.raise_for_status()
    return resp.json()["response"]

def call_api(system, prompt, model, api_key, base_url):
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 8192,
        "stream": True,
    }
    resp = requests.post(url, json=payload, headers=headers, stream=True, timeout=900)
    if resp.status_code == 401:
        raise ValueError("Неверный API-ключ. Проверьте ключ.")
    if resp.status_code == 403:
        raise ValueError("Доступ запрещён. Проверьте, что у ключа есть доступ к модели.")
    if resp.status_code == 429:
        raise ValueError("Слишком много запросов. Подождите.")
    if not resp.ok:
        raise ValueError(f"Ошибка API ({resp.status_code}): {resp.text}")
    """Чтение SSE-потока от API."""
    content_parts = []
    for line in resp.iter_lines():
        if not line:
            continue
        line_str = line.decode("utf-8")
        if line_str.startswith("data: "):
            data_str = line_str[6:]
            if data_str.strip() == "[DONE]":
                break
            try:
                chunk = json.loads(data_str)
                delta = chunk["choices"][0].get("delta", {})
                if "content" in delta and delta["content"]:
                    content_parts.append(delta["content"])
            except (json.JSONDecodeError, KeyError, IndexError):
                continue
    return "".join(content_parts)
"""Резка текста на части"""
def split_text(text, max_chars=12000):
    paragraphs = text.split("\n\n")
    if len(paragraphs) == 1:
        paragraphs = text.split("\n")
    if len(paragraphs) == 1:
        return [text[i:i + max_chars] for i in range(0, len(text), max_chars)]
    parts = []
    current = []
    current_len = 0
    for paragraph in paragraphs:
        if current_len + len(paragraph) > max_chars and current:
            parts.append("\n\n".join(current))
            current = [paragraph]
            current_len = len(paragraph)
        else:
            current.append(paragraph)
            current_len += len(paragraph) + 2
    if current:
        parts.append("\n\n".join(current))
    return parts

"""Локальный конспект через Ollama с map-reduce, без резки на части конспект не влезает"""
def summarize_local(transcript_text, model=ollama_model_default):
    parts = split_text(transcript_text, max_chars=12000)
    part_summaries = []
    for i, part in enumerate(parts, 1):
        prompt = part_prompt_template.format(
            part_num=i, total_parts=len(parts), transcript=part
        )
        summary = call_ollama(system_prompt, prompt, model)
        part_summaries.append(summary)
    joined = "\n\n---\n\n".join(
        f"### Часть {i}\n\n{s}" for i, s in enumerate(part_summaries, 1)
    )
    reduce_prompt = reduce_prompt_template.format(parts=joined)
    text = call_ollama(system_prompt, reduce_prompt, model)
    return {"text": text, "model": model, "base_url": None}

"""API-конспект одним запросом"""
def summarize_api(transcript_text, base_url, api_key, model="deepseek-flash"):
    prompt = api_prompt_template.format(transcript=transcript_text)
    text = call_api(system_prompt, prompt, model, api_key, base_url)
    return {"text": text, "model": model, "base_url": base_url}