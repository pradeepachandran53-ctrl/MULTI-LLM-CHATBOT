# app.py -
# gemini api from "aistudio.google.com/api-keys"
# groq api from "console.groq.com"
# GOOGLE_API_KEY=
# GROQ_API_KEY=


# ============================================================
# MULTI-LLM AI DOCUMENT ASSISTANT
# Multi-LLM | RAG | Inline Photos, Videos, Camera & Voice
# Right-Corner Login | Share App | Install App | 5GB Upload
# ============================================================

import os
import re
import io
import uuid
import time
import json
import sqlite3
import hashlib
import html
import zipfile
from pathlib import Path
from datetime import datetime
from urllib.parse import quote

import streamlit as st

from main import (
    BASE_DIR,
    UPLOAD_DIR,
    SUPPORTED_EXTENSIONS,
    available_providers,
    provider_status,
    make_document,
    get_response,
    evaluate_answer,
    transcribe_audio,
    extract_text,
)

# ------------------------------------------------------------
# PAGE CONFIGURATION
# ------------------------------------------------------------

st.set_page_config(
    page_title="AI Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_PATH = BASE_DIR / "assistant_data.sqlite3"

MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "5120"))
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
DEFAULT_APP_URL = os.getenv("APP_PUBLIC_URL", "http://localhost:8501")

IMAGE_EXTENSIONS = ["png", "jpg", "jpeg", "bmp", "tiff", "webp"]
VIDEO_EXTENSIONS = ["mp4", "mov", "webm", "avi", "mkv", "m4v"]
MEDIA_EXTENSIONS = IMAGE_EXTENSIONS + VIDEO_EXTENSIONS


# ------------------------------------------------------------
# DATABASE
# ------------------------------------------------------------

def get_connection():
    conn = sqlite3.connect(DB_PATH, timeout=60)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS profiles (
                user_key TEXT PRIMARY KEY,
                email TEXT,
                display_name TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                session_id TEXT PRIMARY KEY,
                user_key TEXT NOT NULL,
                title TEXT,
                provider TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                user_key TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                provider TEXT,
                created_at TEXT,
                response_time REAL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_key TEXT NOT NULL,
                filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                file_hash TEXT,
                file_size INTEGER,
                uploaded_at TEXT,
                UNIQUE(user_key, file_hash)
            )
        """)
        conn.commit()


initialize_database()


# ------------------------------------------------------------
# UTILITIES
# ------------------------------------------------------------

def current_time():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def display_time(value):
    if not value:
        return "Time unavailable"
    try:
        dt = datetime.fromisoformat(value)
        return dt.astimezone().strftime("%d %b %Y, %I:%M:%S %p")
    except Exception:
        return value


def safe_filename(filename):
    name = Path(filename).name
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    return name[:150] or "uploaded_file"


def file_hash(file_bytes):
    return hashlib.sha256(file_bytes).hexdigest()


def ensure_pwa_files(app_url: str) -> Path:
    clean_url = (app_url or DEFAULT_APP_URL).strip()
    streamlit_cfg_dir = BASE_DIR / ".streamlit"
    static_dir = BASE_DIR / "static"
    streamlit_cfg_dir.mkdir(parents=True, exist_ok=True)
    static_dir.mkdir(parents=True, exist_ok=True)

    config_toml = streamlit_cfg_dir / "config.toml"
    if not config_toml.exists():
        config_toml.write_text(
            '[server]\nenableStaticServing = true\n',
            encoding="utf-8"
        )

    manifest_data = {
        "name": "AI Assistant",
        "short_name": "AI Assistant",
        "start_url": clean_url,
        "scope": "/",
        "display": "standalone",
        "background_color": "#efeae2",
        "theme_color": "#008069",
        "description": "Multi-LLM AI Assistant with chat, RAG, voice & image input."
    }
    manifest_path = static_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest_data, indent=2), encoding="utf-8")
    return manifest_path


def build_app_installer_bundle(app_url: str) -> bytes:
    clean_url = (app_url or DEFAULT_APP_URL).strip()
    buf = io.BytesIO()

    win_install_and_run = (
        "@echo off\r\n"
        "cd /d \"%~dp0\"\r\n"
        "if exist requirements.txt pip install -r requirements.txt\r\n"
        "python -m streamlit run app.py --server.maxUploadSize 5120\r\n"
        "pause\r\n"
    )

    mac_linux_install_and_run = (
        "#!/usr/bin/env bash\n"
        "cd \"$(dirname \"$0\")\"\n"
        "if [ -f requirements.txt ]; then pip install -r requirements.txt; fi\n"
        "python3 -m streamlit run app.py --server.maxUploadSize 5120\n"
    )

    pwa_manifest = {
        "name": "AI Assistant",
        "short_name": "AI Assistant",
        "start_url": clean_url,
        "scope": "/",
        "display": "standalone",
        "background_color": "#efeae2",
        "theme_color": "#008069",
        "description": "Multi-LLM AI Assistant with chat, RAG, voice & image input."
    }

    install_guide = (
        "INSTALL & USE AI ASSISTANT ON PC OR MOBILE\n"
        "========================================\n"
        f"App URL: {clean_url}\n\n"
        "1. FOR ANYTIME / ANYWHERE ACCESS:\n"
        "   - Host your project on a cloud URL (HTTPS) so it stays online 24/7.\n"
        "   - Mobile Chrome/Safari will only install as a standalone app over HTTPS\n"
        "     (or localhost on the hosting device).\n\n"
        "2. INSTALL ON ANDROID / iPHONE:\n"
        "   - Open the HTTPS URL in Chrome or Safari.\n"
        "   - Tap Menu (⋮) or Share -> 'Add to Home Screen'.\n\n"
        "3. INSTALL ON PC (CHROME / EDGE):\n"
        "   - Open the URL in Chrome/Edge -> Menu (⋮) -> Cast, save, and share\n"
        "     -> 'Install page as app' (or use install_and_run.bat / .sh).\n"
    )

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("install_and_run.bat", win_install_and_run)
        zf.writestr("install_and_run.sh", mac_linux_install_and_run)
        zf.writestr(".streamlit/config.toml", '[server]\nenableStaticServing = true\n')
        zf.writestr("static/manifest.json", json.dumps(pwa_manifest, indent=2))
        zf.writestr("INSTALL_GUIDE.txt", install_guide)

    buf.seek(0)
    return buf.getvalue()


def build_app_share_message(app_url: str, sender_name: str, session_id: str, messages_rows) -> str:
    clean_url = (app_url or DEFAULT_APP_URL).strip()
    lines = [
        "AI Assistant (Gemini • Groq • OpenAI • RAG)",
        f"App Link: {clean_url}",
        f"Shared by: {sender_name or 'Guest'}",
        f"Session: {session_id[:8]}",
        "-" * 42,
    ]
    for row in messages_rows[-10:]:
        role = row["role"]
        if role not in ("user", "assistant"):
            continue
        speaker = "You" if role == "user" else f"AI ({row['provider'] or 'Assistant'})"
        lines.append(f"{speaker}: {row['content']}\n")
    return "\n".join(lines).strip()


def get_profile(user_key):
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM profiles WHERE user_key = ?",
            (user_key,)
        ).fetchone()


def save_login_user(email: str, display_name: str = ""):
    cleaned_email = email.strip().lower()
    user_key = f"email_{cleaned_email}"
    resolved_name = display_name.strip() or cleaned_email.split("@")[0]
    now = current_time()
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO profiles (
                user_key, email, display_name, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_key) DO UPDATE SET
                email = excluded.email,
                display_name = CASE
                    WHEN excluded.display_name != '' THEN excluded.display_name
                    ELSE profiles.display_name
                END,
                updated_at = excluded.updated_at
        """, (user_key, cleaned_email, resolved_name, now, now))
        conn.commit()
    return user_key, cleaned_email, resolved_name


def create_chat(user_key):
    session_id = str(uuid.uuid4())
    now = current_time()
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO chats (
                session_id, user_key, title, provider, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            session_id, user_key, "New conversation",
            "Auto", now, now
        ))
        conn.commit()
    return session_id


def get_messages(session_id, user_key):
    with get_connection() as conn:
        return conn.execute("""
            SELECT role, content, provider, created_at, response_time
            FROM messages
            WHERE session_id = ? AND user_key = ?
            ORDER BY id
        """, (session_id, user_key)).fetchall()


def save_message(
    session_id, user_key, role, content,
    provider=None, response_time=None
):
    now = current_time()
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO messages (
                session_id, user_key, role, content,
                provider, created_at, response_time
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            session_id, user_key, role, content,
            provider, now, response_time
        ))

        conn.execute("""
            UPDATE chats
            SET updated_at = ?
            WHERE session_id = ? AND user_key = ?
        """, (now, session_id, user_key))

        if role == "user":
            chat = conn.execute("""
                SELECT title FROM chats
                WHERE session_id = ? AND user_key = ?
            """, (session_id, user_key)).fetchone()

            if chat and chat["title"] == "New conversation":
                title = content.strip().replace("\n", " ")
                title = title[:55] + (
                    "..." if len(title) > 55 else ""
                )
                conn.execute("""
                    UPDATE chats
                    SET title = ?
                    WHERE session_id = ? AND user_key = ?
                """, (
                    title or "Conversation",
                    session_id, user_key
                ))
        conn.commit()


def update_chat_provider(session_id, user_key, provider):
    with get_connection() as conn:
        conn.execute("""
            UPDATE chats
            SET provider = ?
            WHERE session_id = ? AND user_key = ?
        """, (provider, session_id, user_key))
        conn.commit()


# ------------------------------------------------------------
# DOCUMENT STORAGE
# ------------------------------------------------------------

def get_documents(user_key):
    with get_connection() as conn:
        return conn.execute("""
            SELECT id, filename, stored_path, file_size, uploaded_at
            FROM documents
            WHERE user_key = ?
            ORDER BY uploaded_at DESC
        """, (user_key,)).fetchall()


def user_document_folder(user_key):
    folder_name = hashlib.sha256(
        user_key.encode("utf-8")
    ).hexdigest()[:20]
    folder = UPLOAD_DIR / folder_name
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def validate_uploaded_file(uploaded_file):
    file_bytes = uploaded_file.getvalue()

    if not file_bytes:
        raise ValueError("The uploaded file is empty.")

    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        raise ValueError(
            f"File exceeds the configured {MAX_FILE_SIZE_MB:,} MB limit."
        )

    extension = Path(uploaded_file.name).suffix.lower().lstrip(".")
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: .{extension}")

    return file_bytes


def save_uploaded_document(user_key, uploaded_file):
    file_bytes = validate_uploaded_file(uploaded_file)
    digest = file_hash(file_bytes)

    with get_connection() as conn:
        existing = conn.execute("""
            SELECT id FROM documents
            WHERE user_key = ? AND file_hash = ?
        """, (user_key, digest)).fetchone()

    if existing:
        return "duplicate"

    safe_name = safe_filename(uploaded_file.name)
    destination = (
        user_document_folder(user_key)
        / f"{uuid.uuid4().hex[:12]}_{safe_name}"
    )
    destination.write_bytes(file_bytes)

    try:
        chunks = make_document(safe_name, file_bytes)
        if not chunks:
            raise ValueError(
                "No text could be extracted from this file."
            )

        with get_connection() as conn:
            conn.execute("""
                INSERT INTO documents (
                    user_key, filename, stored_path,
                    file_hash, file_size, uploaded_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                user_key, safe_name, str(destination),
                digest, len(file_bytes), current_time()
            ))
            conn.commit()
    except Exception:
        destination.unlink(missing_ok=True)
        raise

    return len(chunks)


def remove_document(document_id, user_key):
    with get_connection() as conn:
        document = conn.execute("""
            SELECT stored_path FROM documents
            WHERE id = ? AND user_key = ?
        """, (document_id, user_key)).fetchone()

        if not document:
            return

        conn.execute("""
            DELETE FROM documents
            WHERE id = ? AND user_key = ?
        """, (document_id, user_key))
        conn.commit()

    try:
        Path(document["stored_path"]).unlink(missing_ok=True)
    except Exception:
        pass


@st.cache_data(show_spinner=False)
def cached_document_chunks(path_string, modified_time, file_size):
    path = Path(path_string)
    if not path.exists():
        return []
    return make_document(path.name, path.read_bytes())


def load_all_document_chunks(user_key):
    chunks = []
    for document in get_documents(user_key):
        path = Path(document["stored_path"])
        if not path.exists():
            continue

        try:
            stat = path.stat()
            extracted = cached_document_chunks(
                str(path), stat.st_mtime, stat.st_size
            )
            for chunk in extracted:
                chunk["source"] = document["filename"]
            chunks.extend(extracted)
        except Exception as exc:
            st.warning(
                f"Could not process {document['filename']}: {exc}"
            )
    return chunks


# ------------------------------------------------------------
# SESSION STATE
# ------------------------------------------------------------

defaults = {
    "guest_id": "guest_" + uuid.uuid4().hex,
    "user_key": None,
    "display_name": "Guest",
    "email": "",
    "is_logged_in": False,
    "show_login_panel": False,
    "session_id": None,
    "upload_widget_version": 0,
    "media_widget_version": 0,
    "last_provider": "Auto",
    "pending_question": None,
    "show_share_panel": False,
    "show_install_panel": False,
    "attach_menu_mode": None,
    "app_share_url": DEFAULT_APP_URL,
    "camera_active": False,
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

if not st.session_state.user_key:
    st.session_state.user_key = st.session_state.guest_id

if st.session_state.is_logged_in and st.session_state.user_key:
    profile = get_profile(st.session_state.user_key)
    if profile:
        st.session_state.email = profile["email"] or ""
        st.session_state.display_name = profile["display_name"] or st.session_state.email

if st.session_state.session_id is None:
    st.session_state.session_id = create_chat(st.session_state.user_key)


# ------------------------------------------------------------
# HIGH-CONTRAST CSS (ALL BUTTONS & UPLOADERS VISIBLE)
# ------------------------------------------------------------

st.markdown("""
<style>
.stApp {
    background: #efeae2;
}

.block-container {
    padding-top: 3.2rem;
    padding-bottom: 3rem;
    max-width: 1180px;
}

/* SIDEBAR */
[data-testid="stSidebar"] {
    background: #111b21 !important;
}

[data-testid="stSidebar"] * {
    color: #e9edef;
}

[data-testid="stSidebar"] input {
    color: #111b21 !important;
    background-color: #ffffff !important;
}

[data-testid="stSidebar"] div.stButton > button,
[data-testid="stSidebar"] div.stDownloadButton > button {
    background: #008069 !important;
    color: #ffffff !important;
    border: 1px solid #00a884 !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
}

[data-testid="stSidebar"] div.stButton > button *,
[data-testid="stSidebar"] div.stDownloadButton > button * {
    color: #ffffff !important;
}

[data-testid="stSidebar"] div.stButton > button:hover,
[data-testid="stSidebar"] div.stDownloadButton > button:hover {
    background: #017561 !important;
    color: #ffffff !important;
}

/* MAIN BUTTONS */
div.stButton > button,
div.stDownloadButton > button {
    background: #008069 !important;
    color: #ffffff !important;
    border: 1px solid #008069 !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    min-height: 40px;
}

div.stButton > button *,
div.stDownloadButton > button * {
    color: #ffffff !important;
}

div.stButton > button:hover,
div.stDownloadButton > button:hover {
    background: #017561 !important;
    color: #ffffff !important;
}

/* FILE UPLOADER */
[data-testid="stFileUploader"] {
    width: 100% !important;
}

[data-testid="stFileUploader"] section {
    background-color: #ffffff !important;
    color: #111b21 !important;
    border: 1.5px dashed #008069 !important;
    border-radius: 12px !important;
    padding: 12px !important;
}

[data-testid="stFileUploader"] section label,
[data-testid="stFileUploader"] section small,
[data-testid="stFileUploader"] section span,
[data-testid="stFileUploader"] section div {
    color: #111b21 !important;
}

[data-testid="stFileUploader"] button,
[data-testid="stFileUploader"] section button {
    background-color: #111b21 !important;
    color: #ffffff !important;
    border: 1px solid #111b21 !important;
    border-radius: 8px !important;
    font-weight: 700 !important;
    opacity: 1 !important;
}

[data-testid="stFileUploader"] button *,
[data-testid="stFileUploader"] section button * {
    color: #ffffff !important;
    opacity: 1 !important;
}

/* HEADER CARD */
.app-top-header {
    background: #f8fafc;
    border: 1px solid #d1d7db;
    border-radius: 14px;
    padding: 12px 18px;
    margin-bottom: 10px;
}

.app-top-title {
    font-size: 1.35rem;
    font-weight: 800;
    color: #111b21 !important;
    margin: 0;
    line-height: 1.25;
}

.app-top-sub {
    font-size: 0.85rem;
    color: #54656f !important;
    margin: 3px 0 0 0;
}

/* CHAT BUBBLES */
div[data-testid="stChatMessage"] {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 10px 14px;
    margin-bottom: 8px;
}

/* COMPOSER BOX */
div[data-testid="stChatInput"] {
    border: 1.5px solid #008069 !important;
    border-radius: 14px !important;
    background: #ffffff !important;
}

.document-limit {
    background: #e7f8f4;
    color: #065f46 !important;
    border: 1px solid #6ee7b7;
    padding: 8px 12px;
    border-radius: 10px;
    font-weight: 700;
    font-size: 0.84rem;
    margin: 6px 0 10px 0;
}

.side-heading {
    font-size: 1rem;
    font-weight: 800;
    color: #e9edef;
    margin-top: 10px;
    margin-bottom: 6px;
}

[data-testid="stMetric"] {
    background: #ffffff;
    border: 1px solid #d1d7db;
    padding: 12px 16px;
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------
# SIDEBAR (MODELS & STORED KNOWLEDGE ONLY)
# ------------------------------------------------------------

with st.sidebar:
    st.markdown("### AI Assistant")
    st.caption("Gemini • Groq • OpenAI • RAG")

    st.divider()

    # MULTI-LLM PROVIDER SELECTION
    st.markdown('<div class="side-heading">🧠 AI Model / LLM</div>', unsafe_allow_html=True)
    configured_providers = available_providers()
    provider_options = ["Auto"] + configured_providers

    selected_provider = st.selectbox(
        "Active LLM",
        options=provider_options,
        index=0,
        help="Auto routes across your configured LLMs (Gemini, Groq, OpenAI)."
    )

    statuses = provider_status()
    for name in ["Gemini", "Groq", "OpenAI"]:
        st.caption(
            f"{'🟢' if statuses.get(name) else '⚪'} {name}: "
            f"{'Ready' if statuses.get(name) else 'No key'}"
        )

    st.divider()

    # STORED DOCUMENTS (NO DUPLICATE UPLOADER IN SIDEBAR)
    st.markdown('<div class="side-heading">📁 Stored Knowledge</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="document-limit">Max size: {MAX_FILE_SIZE_MB:,} MB (5 GB)</div>',
        unsafe_allow_html=True
    )

    saved_documents = get_documents(st.session_state.user_key)
    st.caption(f"Stored documents: {len(saved_documents)}")

    for doc in saved_documents:
        with st.expander(f"📄 {doc['filename']}"):
            st.caption(f"Size: {doc['file_size'] / (1024 * 1024):.2f} MB")
            st.caption(f"Uploaded: {display_time(doc['uploaded_at'])}")
            if st.button("Remove", key=f"remove_doc_{doc['id']}", use_container_width=True):
                remove_document(doc["id"], st.session_state.user_key)
                st.cache_data.clear()
                st.rerun()


# ------------------------------------------------------------
# TOP BAR + RIGHT-CORNER LOGIN OPTION
# ------------------------------------------------------------

current_messages_for_share = get_messages(
    st.session_state.session_id,
    st.session_state.user_key
)

top_left_col, top_right_col = st.columns([7.5, 2.5], vertical_alignment="center")

with top_left_col:
    st.markdown(
        f"""
        <div class="app-top-header">
            <div class="app-top-title">AI Assistant</div>
            <div class="app-top-sub">
                Model: <b>{html.escape(selected_provider)}</b> •
                Account: <b>{html.escape(st.session_state.email if st.session_state.is_logged_in else "Guest")}</b>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

with top_right_col:
    login_btn_label = (
        f"🔐 {st.session_state.email}"
        if st.session_state.is_logged_in and st.session_state.email
        else "🔐 Login"
    )
    if st.button(login_btn_label, use_container_width=True, key="right_corner_login_btn"):
        st.session_state.show_login_panel = not st.session_state.show_login_panel
        if st.session_state.show_login_panel:
            st.session_state.show_share_panel = False
            st.session_state.show_install_panel = False


# RIGHT-CORNER LOGIN PANEL (STORES USER DATA IN SQLITE ON LOGIN)
if st.session_state.show_login_panel:
    with st.container(border=True):
        st.markdown("#### 🔐 Login")
        if st.session_state.is_logged_in:
            st.success(f"Logged in as {st.session_state.email} ({st.session_state.display_name})")
            if st.button("Logout", key="logout_user_btn"):
                st.session_state.is_logged_in = False
                st.session_state.email = ""
                st.session_state.display_name = "Guest"
                st.session_state.user_key = st.session_state.guest_id
                st.session_state.session_id = create_chat(st.session_state.user_key)
                st.session_state.show_login_panel = False
                st.rerun()
        else:
            login_email = st.text_input(
                "Email address",
                value=st.session_state.email,
                placeholder="you@example.com",
                key="login_email_input"
            )
            login_name = st.text_input(
                "Name (optional)",
                value="",
                placeholder="Your name",
                key="login_name_input"
            )
            if st.button("Login & Save", use_container_width=True, key="submit_login_btn"):
                cleaned = login_email.strip().lower()
                if not cleaned or "@" not in cleaned or "." not in cleaned:
                    st.error("Please enter a valid email address to login.")
                else:
                    new_key, saved_email, saved_name = save_login_user(cleaned, login_name)
                    st.session_state.user_key = new_key
                    st.session_state.email = saved_email
                    st.session_state.display_name = saved_name
                    st.session_state.is_logged_in = True
                    st.session_state.show_login_panel = False
                    st.session_state.session_id = create_chat(new_key)
                    st.rerun()


# INSTALL APP & SHARE CONTROLS
act_install_col, act_share_col = st.columns(2)

with act_install_col:
    if st.button("📲 Install App", use_container_width=True, key="toggle_install_app_btn"):
        st.session_state.show_install_panel = not st.session_state.show_install_panel
        if st.session_state.show_install_panel:
            st.session_state.show_share_panel = False
            st.session_state.show_login_panel = False

with act_share_col:
    if st.button("🔗 Share", use_container_width=True, key="toggle_share_app_btn"):
        st.session_state.show_share_panel = not st.session_state.show_share_panel
        if st.session_state.show_share_panel:
            st.session_state.show_install_panel = False
            st.session_state.show_login_panel = False


# INSTALL APP PANEL
if st.session_state.show_install_panel:
    with st.container(border=True):
        st.markdown("#### 📲 Install App (Mobile & PC)")
        install_target_url = st.text_input(
            "App URL (use HTTPS or localhost)",
            value=st.session_state.app_share_url,
            key="install_url_input"
        )
        st.session_state.app_share_url = install_target_url.strip() or DEFAULT_APP_URL

        if st.button("⚙️ Generate PWA config & manifest now", use_container_width=True, key="gen_pwa_files_btn"):
            manifest_file = ensure_pwa_files(st.session_state.app_share_url)
            st.success(f"Updated PWA manifest at {manifest_file} and enabled static serving in .streamlit/config.toml.")

        st.download_button(
            label="⬇️ Download App Installer Package (.zip)",
            data=build_app_installer_bundle(st.session_state.app_share_url),
            file_name="AI_Assistant_Install_Bundle.zip",
            mime="application/zip",
            use_container_width=True,
            key="download_installer_zip_btn"
        )

        st.markdown("""
- **Phone (Android Chrome / iPhone Safari):** Open your HTTPS URL → tap **Menu (`⋮`)** or **Share** → **Add to Home Screen**.
- **PC (Chrome / Edge):** Open the URL → **Menu (`⋮`)** → **Cast, save, and share** → **Install page as app** (or use `install_and_run.bat` / `install_and_run.sh` from the ZIP).
""")


# SHARE PANEL
if st.session_state.show_share_panel:
    with st.container(border=True):
        st.markdown("#### 🔗 Share This App With Anyone")
        entered_share_url = st.text_input(
            "App URL to share",
            value=st.session_state.app_share_url,
            key="share_url_input"
        )
        st.session_state.app_share_url = entered_share_url.strip() or DEFAULT_APP_URL

        share_invite_text = build_app_share_message(
            st.session_state.app_share_url,
            st.session_state.display_name,
            st.session_state.session_id,
            current_messages_for_share
        )

        st.code(share_invite_text, language=None)

        s_col1, s_col2, s_col3 = st.columns(3)
        with s_col1:
            st.link_button(
                "💬 WhatsApp",
                url=f"https://wa.me/?text={quote(share_invite_text[:1200])}",
                use_container_width=True
            )
        with s_col2:
            st.link_button(
                "✉️ Email",
                url=(
                    f"mailto:?subject={quote('Try AI Assistant')}"
                    f"&body={quote(share_invite_text[:1200])}"
                ),
                use_container_width=True
            )
        with s_col3:
            st.download_button(
                label="💾 Download Share (.txt)",
                data=share_invite_text.encode("utf-8"),
                file_name="AI_Assistant_Share.txt",
                mime="text/plain",
                use_container_width=True,
                key="download_share_card_btn"
            )


# METRICS ROW
document_rows = get_documents(st.session_state.user_key)
m1, m2, m3 = st.columns(3)
m1.metric("Saved Docs", len(document_rows))
m2.metric("Configured LLMs", len(configured_providers))
m3.metric("Active Model", selected_provider)


# ------------------------------------------------------------
# CHAT STREAM
# ------------------------------------------------------------

st.divider()

for message in current_messages_for_share:
    role = message["role"]
    if role not in ("user", "assistant"):
        continue

    with st.chat_message(role):
        st.markdown(message["content"])
        timestamp = display_time(message["created_at"])

        if role == "assistant":
            duration = message["response_time"]
            provider_label = message["provider"] or "Assistant"
            if duration is not None:
                st.caption(f"{provider_label} • {duration:.2f}s • {timestamp}")
            else:
                st.caption(f"{provider_label} • {timestamp}")
            with st.expander("📋 Copy response"):
                st.code(message["content"], language=None)
        else:
            st.caption(f"You • {timestamp}")


# ------------------------------------------------------------
# QUESTION & RAG PROCESSING
# ------------------------------------------------------------

def process_question(question: str):
    question = question.strip()
    if not question:
        return

    session_id = st.session_state.session_id
    user_key = st.session_state.user_key
    asked_at = current_time()

    save_message(session_id, user_key, "user", question)

    with st.chat_message("user"):
        st.markdown(question)
        st.caption(f"You • {display_time(asked_at)}")

    with st.chat_message("assistant"):
        answer_placeholder = st.empty()
        meta_placeholder = st.empty()
        start_time = time.perf_counter()

        try:
            with st.spinner("Thinking..."):
                document_chunks = load_all_document_chunks(user_key)
                prior_messages = get_messages(session_id, user_key)

                history = [
                    {"role": item["role"], "content": item["content"]}
                    for item in prior_messages[-24:]
                    if item["role"] in ("user", "assistant")
                ]

                result = get_response(
                    question=question,
                    documents=document_chunks,
                    history=history[:-1],
                    provider=selected_provider
                )

                elapsed = time.perf_counter() - start_time
                answer = result["answer"]
                used_provider = result["provider"]
                sources = result["sources"]

            answered_at = current_time()
            answer_placeholder.markdown(answer)
            st.session_state.last_provider = used_provider

            save_message(
                session_id,
                user_key,
                "assistant",
                answer,
                provider=used_provider,
                response_time=elapsed
            )
            update_chat_provider(session_id, user_key, used_provider)

            meta_placeholder.caption(
                f"{used_provider} • {elapsed:.2f}s • {display_time(answered_at)}"
            )

            with st.expander("📋 Copy response"):
                st.code(answer, language=None)

            if sources:
                with st.expander("📚 Sources used"):
                    for src in sources:
                        st.write(f"• {src}")

            evaluation = evaluate_answer(question, answer)
            with st.expander("📊 Response metrics"):
                c1, c2, c3 = st.columns(3)
                c1.metric("Latency", f"{elapsed:.2f}s")
                c2.metric("Words", evaluation["answer_word_count"])
                c3.metric("Keyword overlap", f"{evaluation['question_answer_keyword_overlap']}%")
                st.caption(f"Retrieved chunks: {result['retrieved_chunks']}")

        except Exception as exc:
            elapsed = time.perf_counter() - start_time
            error_message = (
                "Could not generate a response. Please verify your API keys or model settings.\n\n"
                f"**Details:** {str(exc)[:1500]}"
            )
            answer_placeholder.error(error_message)
            save_message(
                session_id,
                user_key,
                "assistant",
                error_message,
                provider="Error",
                response_time=elapsed
            )
            meta_placeholder.caption(f"Failed after {elapsed:.2f}s")


# ------------------------------------------------------------
# INLINE QUICK ACTIONS (DOCUMENT | PHOTOS & VIDEOS | CAMERA | VOICE)
# ------------------------------------------------------------

att_col_doc, att_col_img, att_col_cam, att_col_mic = st.columns(4)

with att_col_doc:
    if st.button("📄 Document", use_container_width=True, key="wa_menu_doc_btn"):
        st.session_state.attach_menu_mode = (
            None if st.session_state.attach_menu_mode == "document" else "document"
        )

with att_col_img:
    if st.button("🖼️ Photos & videos", use_container_width=True, key="wa_menu_photos_btn"):
        st.session_state.attach_menu_mode = (
            None if st.session_state.attach_menu_mode == "photos" else "photos"
        )

with att_col_cam:
    if st.button("📷 Camera", use_container_width=True, key="wa_menu_camera_btn"):
        if st.session_state.attach_menu_mode == "camera":
            st.session_state.attach_menu_mode = None
            st.session_state.camera_active = False
        else:
            st.session_state.attach_menu_mode = "camera"
            st.session_state.camera_active = True

with att_col_mic:
    if hasattr(st, "audio_input"):
        if st.button("🎤 Voice", use_container_width=True, key="wa_menu_voice_btn"):
            st.session_state.attach_menu_mode = (
                None if st.session_state.attach_menu_mode == "voice" else "voice"
            )


if st.session_state.attach_menu_mode == "document":
    with st.container(border=True):
        st.markdown("**📄 Select document (Up to 5 GB)**")
        wa_docs = st.file_uploader(
            "Select document",
            type=SUPPORTED_EXTENSIONS,
            accept_multiple_files=True,
            key=f"wa_inline_doc_uploader_{st.session_state.upload_widget_version}"
        )
        if wa_docs and st.button("Save document to knowledge base", key="wa_save_doc_btn"):
            saved = 0
            dupes = 0
            for f in wa_docs:
                res = save_uploaded_document(st.session_state.user_key, f)
                if res == "duplicate":
                    dupes += 1
                else:
                    saved += 1
            st.session_state.upload_widget_version += 1
            st.cache_data.clear()
            st.success(f"Saved {saved} document(s) (Duplicates: {dupes}).")
            st.rerun()

elif st.session_state.attach_menu_mode == "photos":
    with st.container(border=True):
        st.markdown("**🖼️ Photos & videos**")
        wa_media = st.file_uploader(
            "Choose photo or video",
            type=MEDIA_EXTENSIONS,
            key=f"wa_inline_media_input_{st.session_state.media_widget_version}"
        )
        if wa_media is not None:
            ext = Path(wa_media.name).suffix.lower().lstrip(".")
            if ext in IMAGE_EXTENSIONS:
                st.image(wa_media, caption=wa_media.name, width=300)
                custom_img_note = st.text_input(
                    "Question or note about this photo (optional)",
                    value="",
                    placeholder="Explain or extract text from this image",
                    key="wa_img_note_input"
                )
                if st.button("Extract text & send photo", key="wa_send_gallery_btn"):
                    ocr_text = extract_text(wa_media.name, wa_media.getvalue())
                    combined = (
                        f"{custom_img_note.strip()}\n\n" if custom_img_note.strip() else ""
                    ) + (
                        f"Extracted image text ({wa_media.name}):\n{ocr_text}"
                        if ocr_text.strip()
                        else f"Image attached: {wa_media.name} (no text detected via OCR)."
                    )
                    st.session_state.pending_question = combined.strip()
                    st.session_state.media_widget_version += 1
                    st.rerun()
            elif ext in VIDEO_EXTENSIONS:
                st.video(wa_media)
                video_prompt = st.text_input(
                    "Message about this video",
                    value="",
                    placeholder="Ask a question about this video",
                    key="wa_video_prompt_input"
                )
                if st.button("Send video reference", key="wa_send_video_btn"):
                    size_mb = len(wa_media.getvalue()) / (1024 * 1024)
                    msg = (
                        video_prompt.strip()
                        or f"Please help with video file '{wa_media.name}' ({size_mb:.2f} MB)."
                    )
                    st.session_state.pending_question = f"{msg}\n[Attached video: {wa_media.name}]"
                    st.session_state.media_widget_version += 1
                    st.rerun()

elif st.session_state.attach_menu_mode == "camera":
    with st.container(border=True):
        st.markdown("**📷 Camera**")
        if st.button("✖️ Turn off camera", key="wa_close_camera_btn"):
            st.session_state.camera_active = False
            st.session_state.attach_menu_mode = None
            st.rerun()
        if st.session_state.camera_active:
            wa_camera = st.camera_input("Take photo", key="wa_inline_camera_input")
            if wa_camera is not None:
                cam_note = st.text_input(
                    "Question or note about this camera photo (optional)",
                    value="",
                    placeholder="Read or analyze this photo",
                    key="wa_cam_note_input"
                )
                if st.button("Extract text & send photo", key="wa_send_camera_btn"):
                    ocr_text = extract_text("camera_photo.png", wa_camera.getvalue())
                    combined = (
                        f"{cam_note.strip()}\n\n" if cam_note.strip() else ""
                    ) + (
                        f"Extracted camera photo text:\n{ocr_text}"
                        if ocr_text.strip()
                        else "Camera photo attached (no text detected via OCR)."
                    )
                    st.session_state.pending_question = combined.strip()
                    st.session_state.camera_active = False
                    st.rerun()

elif st.session_state.attach_menu_mode == "voice":
    with st.container(border=True):
        st.markdown("**🎤 Voice**")
        if hasattr(st, "audio_input"):
            wa_audio = st.audio_input("Record voice", key="wa_inline_voice_input")
            if wa_audio is not None and st.button("Transcribe & send", key="wa_send_voice_btn"):
                spoken_text = transcribe_audio(wa_audio.getvalue(), "voice_input.wav")
                if spoken_text:
                    st.session_state.pending_question = spoken_text
                    st.rerun()
                else:
                    st.warning("No speech detected.")


# ------------------------------------------------------------
# CHAT INPUT BOX
# ------------------------------------------------------------

prompt = st.chat_input("Type a message...")
pending_question = st.session_state.pop("pending_question", None)

if pending_question:
    process_question(pending_question)
    st.rerun()
elif prompt:
    process_question(prompt)
    st.rerun()
