# main.py - ChatGPT + Claude + Meta AI + Gemini
#Terminal-la chat pannanumna -> python main.py
#Website maadhiri chat pannanumna -> streamlit run app.py
#uvicorn main:app --reload
#uvicorn is used to start the server.
# http://127.0.0.1:8000 
# Ne browser la 127.0.0.1:8000 nu potta odane, browser server kitta poi "home page enna?" nu kettuchu.
# Server un home() function-a run panni, indha badhil-a anuppiduchu:
# {"message": "Chatbot is running"}
#127.0.0.1:8000/docs
#

# ============================================================
# MULTI-LLM DOCUMENT ASSISTANT - CORE ENGINE
# Python 3.12 | Gemini | Groq | OpenAI | RAG | OCR | Voice
# ============================================================

import os
import re
import io
import csv
import json
import zipfile
import tempfile
import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional

from dotenv import load_dotenv

load_dotenv(override=True)

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploaded_docs"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

SUPPORTED_EXTENSIONS = [
    "pdf", "docx", "doc", "pptx", "txt", "md", "csv", "tsv",
    "xlsx", "xls", "json", "jsonl", "html", "htm", "xml",
    "rtf", "odt", "png", "jpg", "jpeg", "tiff", "bmp", "webp"
]

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150

PROVIDER_MODELS = {
    "OpenAI": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
    "Gemini": os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    "Groq": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
}

# Models are selected from the models actually exposed by each API key.
_gemini_model_cache = None
_groq_model_cache = None


# ------------------------------------------------------------
# PROVIDER AVAILABILITY
# ------------------------------------------------------------

def available_providers() -> List[str]:
    providers = []

    if os.getenv("GOOGLE_API_KEY"):
        providers.append("Gemini")

    if os.getenv("GROQ_API_KEY"):
        providers.append("Groq")

    if os.getenv("OPENAI_API_KEY"):
        providers.append("OpenAI")

    return providers


def provider_status() -> Dict[str, bool]:
    return {
        "Gemini": bool(os.getenv("GOOGLE_API_KEY")),
        "Groq": bool(os.getenv("GROQ_API_KEY")),
        "OpenAI": bool(os.getenv("OPENAI_API_KEY")),
    }


def provider_order(selected="Auto"):
    configured = available_providers()

    if selected == "Auto":
        preferred = ["Gemini", "Groq", "OpenAI"]
        return [p for p in preferred if p in configured]

    order = [selected] if selected in configured else []
    order.extend(
        p for p in ["Gemini", "Groq", "OpenAI"]
        if p in configured and p not in order
    )
    return order


def _normalise_model_name(name):
    return str(name or "").replace("models/", "").strip()


# ------------------------------------------------------------
# DYNAMIC GEMINI MODEL DISCOVERY
# ------------------------------------------------------------

def _get_gemini_model():
    global _gemini_model_cache

    if _gemini_model_cache:
        return _gemini_model_cache

    from google import genai

    client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
    available = []

    try:
        for model in client.models.list():
            name = _normalise_model_name(getattr(model, "name", ""))
            actions = getattr(model, "supported_actions", []) or []

            if name and (
                not actions or
                any("generateContent" in str(action) for action in actions)
            ):
                available.append(name)
    except Exception:
        # Use the configured model if model discovery is unavailable.
        available = []

    preferred = _normalise_model_name(PROVIDER_MODELS["Gemini"])

    if preferred and preferred in available:
        _gemini_model_cache = preferred
    elif available:
        candidates = [
            "gemini-3.8-flash",
            "gemini-3.1-flash",
            "gemini-2.5-flash",
        ]
        _gemini_model_cache = next(
            (name for candidate in candidates
             for name in available
             if name == candidate),
            available[0]
        )
    else:
        _gemini_model_cache = preferred or "gemini-3.8-flash"

    return _gemini_model_cache


# ------------------------------------------------------------
# DYNAMIC GROQ MODEL DISCOVERY
# ------------------------------------------------------------

def _get_groq_model():
    global _groq_model_cache

    if _groq_model_cache:
        return _groq_model_cache

    from groq import Groq

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    available = []

    try:
        response = client.models.list()
        available = [
            _normalise_model_name(getattr(model, "id", ""))
            for model in response.data
            if getattr(model, "id", None)
        ]
    except Exception:
        available = []

    preferred = _normalise_model_name(PROVIDER_MODELS["Groq"])

    if preferred and preferred in available:
        _groq_model_cache = preferred
    elif available:
        candidates = [
            "llama-3.3-70b-versatile",
            "openai/gpt-oss-120b",
            "meta-llama/llama-4-scout-17b-16e-instruct",
            "qwen/qwen3-32b",
            "llama-3.1-8b-instant",
        ]
        _groq_model_cache = next(
            (name for candidate in candidates
             for name in available
             if name == candidate),
            available[0]
        )
    else:
        _groq_model_cache = preferred or "llama-3.3-70b-versatile"

    return _groq_model_cache


def refresh_model_cache():
    global _gemini_model_cache, _groq_model_cache
    _gemini_model_cache = None
    _groq_model_cache = None


# ------------------------------------------------------------
# TEXT EXTRACTION
# ------------------------------------------------------------

def _decode_bytes(data):
    for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="ignore")


def _extract_pdf(data):
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = []

    for number, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        if text.strip():
            pages.append(f"\n[Page {number}]\n{text}")

    return "\n".join(pages)


def _extract_docx(data):
    from docx import Document

    doc = Document(io.BytesIO(data))
    parts = []

    for paragraph in doc.paragraphs:
        if paragraph.text.strip():
            parts.append(paragraph.text)

    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))

    return "\n".join(parts)


def _extract_doc(data):
    with tempfile.NamedTemporaryFile(suffix=".doc", delete=False) as temp:
        temp.write(data)
        temp_path = temp.name

    try:
        result = subprocess.run(
            ["antiword", temp_path],
            capture_output=True,
            text=True,
            timeout=60
        )
        if result.returncode == 0:
            return result.stdout

        raise RuntimeError(
            "Legacy DOC extraction failed. Install antiword or convert "
            "the document to DOCX."
        )
    finally:
        try:
            os.remove(temp_path)
        except OSError:
            pass


def _extract_pptx(data):
    from pptx import Presentation

    presentation = Presentation(io.BytesIO(data))
    slides = []

    for number, slide in enumerate(presentation.slides, 1):
        parts = []

        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                if shape.text.strip():
                    parts.append(shape.text)

            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    parts.append(
                        " | ".join(cell.text for cell in row.cells)
                    )

        if parts:
            slides.append(
                f"\n[Slide {number}]\n" + "\n".join(parts)
            )

    return "\n".join(slides)


def _extract_excel(data, extension):
    import pandas as pd

    engine = "xlrd" if extension == "xls" else "openpyxl"
    sheets = pd.read_excel(
        io.BytesIO(data),
        sheet_name=None,
        engine=engine
    )

    parts = []

    for name, dataframe in sheets.items():
        parts.append(f"\n[Sheet: {name}]")
        parts.append(dataframe.fillna("").to_string(index=False))

    return "\n".join(parts)


def _extract_csv(data, delimiter=","):
    reader = csv.reader(
        io.StringIO(_decode_bytes(data)),
        delimiter=delimiter
    )
    return "\n".join(" | ".join(row) for row in reader)


def _extract_image(data):
    from PIL import Image
    import pytesseract

    command = os.getenv("TESSERACT_CMD", "").strip()
    if command:
        pytesseract.pytesseract.tesseract_cmd = command

    image = Image.open(io.BytesIO(data))
    return pytesseract.image_to_string(image)


def _extract_odt(data):
    from xml.etree import ElementTree

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        content = archive.read("content.xml")

    root = ElementTree.fromstring(content)
    return "\n".join(
        item.strip() for item in root.itertext() if item.strip()
    )


def _extract_rtf(data):
    raw = _decode_bytes(data)

    try:
        from striprtf.striprtf import rtf_to_text
        return rtf_to_text(raw)
    except ImportError:
        raw = re.sub(r"\\'[0-9a-fA-F]{2}", " ", raw)
        raw = re.sub(r"\\[a-zA-Z]+-?\d* ?", " ", raw)
        raw = re.sub(r"[{}]", " ", raw)
        return re.sub(r"\s+", " ", raw)


def extract_text(filename, file_bytes):
    extension = Path(filename).suffix.lower().lstrip(".")

    if extension == "pdf":
        text = _extract_pdf(file_bytes)
    elif extension == "docx":
        text = _extract_docx(file_bytes)
    elif extension == "doc":
        text = _extract_doc(file_bytes)
    elif extension == "pptx":
        text = _extract_pptx(file_bytes)
    elif extension in ("xlsx", "xls"):
        text = _extract_excel(file_bytes, extension)
    elif extension == "csv":
        text = _extract_csv(file_bytes, ",")
    elif extension == "tsv":
        text = _extract_csv(file_bytes, "\t")
    elif extension in ("txt", "md", "json", "jsonl", "xml"):
        text = _decode_bytes(file_bytes)
    elif extension in ("html", "htm"):
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(_decode_bytes(file_bytes), "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        text = soup.get_text(separator="\n")
    elif extension == "rtf":
        text = _extract_rtf(file_bytes)
    elif extension == "odt":
        text = _extract_odt(file_bytes)
    elif extension in ("png", "jpg", "jpeg", "tiff", "bmp", "webp"):
        text = _extract_image(file_bytes)
    else:
        raise ValueError(f"Unsupported file format: .{extension}")

    text = text.strip()
    if not text:
        raise ValueError(
            f"No readable text was extracted from {filename}. "
            "For scanned PDFs, OCR is required."
        )

    return text


# ------------------------------------------------------------
# CHUNKING
# ------------------------------------------------------------

def split_text(text, chunk_size=CHUNK_SIZE, overlap=CHUNK_OVERLAP):
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + chunk_size, len(text))

        if end < len(text):
            boundary = max(
                text.rfind("\n\n", start, end),
                text.rfind(". ", start, end),
                text.rfind("\n", start, end)
            )
            if boundary > start + int(chunk_size * 0.60):
                end = boundary + 1

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = max(end - overlap, start + 1)

    return chunks


def make_document(filename, file_bytes):
    text = extract_text(filename, file_bytes)
    return [
        {
            "text": chunk,
            "source": filename,
            "chunk_id": index + 1
        }
        for index, chunk in enumerate(split_text(text))
    ]


# ------------------------------------------------------------
# RETRIEVAL
# ------------------------------------------------------------

def _tokens(text):
    return set(re.findall(r"\b[a-zA-Z0-9_]{2,}\b", text.lower()))


def retrieve_chunks(question, documents, top_k=5):
    if not documents:
        return []

    question_tokens = _tokens(question)
    if not question_tokens:
        return []

    scored = []

    for item in documents:
        chunk_text = item.get("text", "")
        chunk_tokens = _tokens(chunk_text)

        if not chunk_tokens:
            continue

        overlap = len(question_tokens.intersection(chunk_tokens))
        coverage = overlap / max(len(question_tokens), 1)
        density = overlap / max(len(chunk_tokens), 1)
        score = (coverage * 0.75) + (density * 0.25)

        if score > 0:
            scored.append((score, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in scored[:top_k]]


# ------------------------------------------------------------
# PROVIDER CALLS
# ------------------------------------------------------------

def _call_gemini(prompt):
    from google import genai

    client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))
    model = _get_gemini_model()

    response = client.models.generate_content(
        model=model,
        contents=prompt
    )

    answer = getattr(response, "text", None)
    if not answer:
        raise RuntimeError(f"Gemini ({model}) returned an empty response.")

    return answer.strip()


def _call_groq(prompt):
    from groq import Groq

    client = Groq(api_key=os.getenv("GROQ_API_KEY"))
    model = _get_groq_model()

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a helpful, accurate AI assistant. "
                    "Use supplied document context when relevant. "
                    "Never invent document facts."
                )
            },
            {"role": "user", "content": prompt}
        ],
        temperature=0.2
    )

    answer = response.choices[0].message.content
    if not answer:
        raise RuntimeError(f"Groq ({model}) returned an empty response.")

    return answer.strip()


def _call_openai(prompt):
    from openai import OpenAI

    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    response = client.chat.completions.create(
        model=PROVIDER_MODELS["OpenAI"],
        messages=[
            {
                "role": "system",
                "content": "You are a helpful and accurate AI assistant."
            },
            {"role": "user", "content": prompt}
        ],
        temperature=0.2
    )

    answer = response.choices[0].message.content
    if not answer:
        raise RuntimeError("OpenAI returned an empty response.")

    return answer.strip()


def call_llm(prompt, selected_provider="Auto"):
    errors = []

    for provider in provider_order(selected_provider):
        try:
            if provider == "Gemini":
                answer = _call_gemini(prompt)
            elif provider == "Groq":
                answer = _call_groq(prompt)
            elif provider == "OpenAI":
                answer = _call_openai(prompt)
            else:
                continue

            if answer:
                return answer, provider

        except Exception as exc:
            message = " ".join(str(exc).split())
            errors.append(f"{provider}: {message[:500]}")

    if not errors:
        raise RuntimeError(
            "No API keys configured. Add GOOGLE_API_KEY or "
            "GROQ_API_KEY to your .env file."
        )

    raise RuntimeError(
        "All configured AI providers failed:\n" + "\n".join(errors)
    )


# ------------------------------------------------------------
# RESPONSE GENERATION
# ------------------------------------------------------------

def get_response(
    question,
    documents=None,
    history=None,
    provider="Auto"
):
    documents = documents or []
    history = history or []

    relevant = retrieve_chunks(question, documents, top_k=5)

    context = "\n\n".join(
        f"[Source: {item.get('source', 'Document')} | "
        f"Chunk {item.get('chunk_id', '')}]\n{item['text']}"
        for item in relevant
    )

    conversation = []
    for message in history[-8:]:
        role = message.get("role", "user")
        content = message.get("content", "")
        if content:
            conversation.append(f"{role.upper()}: {content}")

    history_text = "\n".join(conversation)

    if context:
        instruction = """
Use the retrieved document context when the question relates to
uploaded documents. If the answer is absent, say so clearly.
You may separately provide general knowledge, labelled as such.
"""
    else:
        instruction = """
No document context was retrieved. Answer using general knowledge.
"""

    prompt = f"""
You are a professional AI assistant.

{instruction}

{f"CONVERSATION HISTORY:{chr(10)}{history_text}" if history_text else ""}

RETRIEVED DOCUMENT CONTEXT:
{context if context else "No document context retrieved."}

USER QUESTION:
{question}

GUIDELINES:
- Answer the actual question directly.
- Use headings and bullet points where useful.
- Do not invent document facts or references.
- Answer general questions normally.
- Mention source filenames when using document context.
- Be transparent when information is missing.

ANSWER:
"""

    answer, used_provider = call_llm(prompt, provider)

    sources = list(dict.fromkeys(
        item.get("source", "Document") for item in relevant
    ))

    return {
        "answer": answer,
        "provider": used_provider,
        "sources": sources,
        "retrieved_chunks": len(relevant)
    }


# ------------------------------------------------------------
# ANSWER EVALUATION
# ------------------------------------------------------------

def evaluate_answer(question, answer):
    question_words = _tokens(question)
    answer_words = _tokens(answer)

    relevance = (
        round(
            100 * len(question_words.intersection(answer_words))
            / max(len(question_words), 1)
        )
        if answer_words else 0
    )

    return {
        "question_length": len(question),
        "answer_length": len(answer),
        "answer_word_count": len(answer.split()),
        "question_answer_keyword_overlap": min(relevance, 100)
    }


# ------------------------------------------------------------
# AUDIO TRANSCRIPTION
# ------------------------------------------------------------

def transcribe_audio(audio_bytes, filename="voice_input.wav"):
    errors = []

    if os.getenv("GROQ_API_KEY"):
        try:
            from groq import Groq

            client = Groq(api_key=os.getenv("GROQ_API_KEY"))
            result = client.audio.transcriptions.create(
                file=(filename, audio_bytes),
                model=os.getenv(
                    "GROQ_WHISPER_MODEL", "whisper-large-v3"
                ),
                response_format="text"
            )

            if isinstance(result, str):
                return result.strip()

            return getattr(result, "text", "").strip()

        except Exception as exc:
            errors.append(f"Groq transcription: {exc}")

    if os.getenv("OPENAI_API_KEY"):
        try:
            from openai import OpenAI

            client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            result = client.audio.transcriptions.create(
                file=(filename, audio_bytes),
                model=os.getenv("OPENAI_WHISPER_MODEL", "whisper-1")
            )
            return result.text.strip()

        except Exception as exc:
            errors.append(f"OpenAI transcription: {exc}")

    raise RuntimeError(
        "Voice transcription is unavailable. Check the configured "
        "Groq/OpenAI transcription API. " + " | ".join(errors)
    )
