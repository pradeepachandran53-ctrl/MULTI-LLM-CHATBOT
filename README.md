
# MULTI-LLM CHATBOT

An advanced conversational AI chatbot with Retrieval-Augmented Generation (RAG), document analysis, multi-LLM routing, evaluation, Redis caching, and optional MCP integration.

## Features

### Multiple LLM Providers
- Google Gemini
- Groq / Llama
- Automatic model routing
- Manual model selection

### Conversational Chat
- Context-aware conversations
- Last three conversation turns
- Incremental prompting
- Session-isolated chat history

### Document Upload and Management
- PDF
- DOCX
- PPTX
- XLSX
- CSV
- TSV
- TXT
- Markdown
- HTML
- JSON
- XML
- PNG
- JPG / JPEG
- WebP
- BMP
- TIFF

Re-uploading a document with the same filename replaces the existing version in the current session.

Users can remove documents and download extracted text.

Legacy DOC, XLS, and PPT files should be converted to DOCX, XLSX, or PPTX before uploading.

### Document Parser and Analyzer
- PDF text extraction
- Word paragraph extraction
- Word table extraction
- Word embedded-image OCR
- PowerPoint text and table extraction
- PowerPoint image OCR
- Excel worksheet extraction
- CSV and TSV parsing
- HTML text extraction
- JSON and XML extraction
- Image OCR when Tesseract is installed

### RAG
- Recursive text chunking
- Gemini embeddings
- In-memory vector search
- Top-K retrieval
- Context-aware generation
- Session-specific document indexes

### Generation Evaluation

| Metric | Purpose |
|---|---|
| Faithfulness | Checks whether the answer is supported by context |
| Answer Relevance | Checks whether the answer addresses the question |
| Answer Correctness | Compares generated and reference answers |
| Semantic Similarity | Compares generated and reference answer embeddings |

### Retrieval Evaluation

| Metric | Purpose |
|---|---|
| Precision@K | Relevant retrieved results divided by K |
| Context Precision | Ranking quality of relevant retrieved chunks |
| Recall@K | Relevant indexed chunks retrieved |
| Context Recall | Reference-answer coverage in retrieved context |
| Hit Rate | Whether a relevant result was retrieved |
| MRR | Reciprocal rank of the first relevant result |

The initial implementation uses token-overlap relevance estimates. For formal evaluation, use human-labelled relevant document IDs and a benchmark dataset.

### Redis
- Optional shared Redis infrastructure
- Answer caching
- Configurable TTL
- Session-specific cache keys
- Document hash included in cache keys
- Graceful fallback when Redis is unavailable

### MCP
- Optional MCP server connection
- MCP tool discovery
- Optional LangGraph-compatible MCP agent execution

### Optional LangSmith
- LLM tracing
- Workflow monitoring
- Project-level traces

LangSmith is disabled by default. A LangSmith API key is not required.

### Login and Downloads
- Optional environment-configured login
- Guest mode when login credentials are not configured
- Download conversation history
- Download evaluation results
- Download extracted document text

### API
- FastAPI application
- Chat endpoint
- Document upload endpoint
- Document removal endpoint
- Health endpoint

---

## Project Structure

Only four application source/documentation files are required:

```text
MULTI-LLM-CHATBOT/
│
├── app.py
├── main.py
├── requirement.txt
└── README.md
```

The application creates session data in memory. Redis is an optional external service.

---

## Installation

### 1. Create a virtual environment

Windows PowerShell:

```powershell
python -m venv venv
```

Activate:

```powershell
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirement.txt
```

### 3. Configure API keys

Set your Google API key:

```powershell
$env:GOOGLE_API_KEY="YOUR_GOOGLE_API_KEY"
```

Set your Groq API key:

```powershell
$env:GROQ_API_KEY="YOUR_GROQ_API_KEY"
```

At least one provider API key is required.

### 4. Optional login

```powershell
$env:APP_USERNAME="admin"
$env:APP_PASSWORD="YOUR_PASSWORD"
```

If these are not configured, the application opens in guest mode.

### 5. Optional Redis

```powershell
$env:REDIS_URL="redis://localhost:6379/0"
```

Redis must be running for caching to work.

### 6. Optional LangSmith

LangSmith is not required.

To enable it later:

```powershell
$env:LANGSMITH_TRACING="true"
$env:LANGSMITH_API_KEY="YOUR_LANGSMITH_API_KEY"
$env:LANGSMITH_PROJECT="multi-llm-chatbot"
```

Without these settings, tracing remains disabled.

### 7. Optional MCP

Configure an existing MCP server:

```powershell
$env:MCP_SERVERS_JSON='{"my_server":{"transport":"http","url":"http://localhost:8000/mcp"}}'
```

The server must be available at the configured URL.

---

## Run the Application

### Streamlit

The configured application-level upload limit is 5 GB:

```powershell
python -m streamlit run app.py --server.maxUploadSize 5120
```

**Large-file warning:** The Streamlit uploader and document parsers may use substantial memory. A 5 GB file requires a suitable machine, sufficient disk space, and a production-grade upload/storage strategy. The configured limit does not guarantee safe processing of a 5 GB file.

### FastAPI

Use Python's module launcher:

```powershell
python -m uvicorn main:app --reload
```

If Windows Application Control blocks the Uvicorn executable, this module-based command may avoid that executable restriction. If the policy blocks Python from launching Uvicorn too, contact your administrator; do not attempt to bypass organizational security controls.

URLs:

- Streamlit: http://localhost:8501
- FastAPI: http://127.0.0.1:8000
- API documentation: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health

---

## FastAPI Endpoints

### Health

```http
GET /health
```

### Upload a document

```http
POST /upload/{session_id}
```

Form field: `file`

### Chat

```http
POST /chat
```

Example JSON:

```json
{
  "question": "Summarize the uploaded document",
  "session_id": "session-001",
  "history": [],
  "model": "gemini",
  "reference_answer": null
}
```

### Delete a document

```http
DELETE /documents/{session_id}/{filename}
```

---

## Important Notes

1. Gemini embeddings require a Google API key.
2. Groq can generate answers, but the current RAG embedding implementation uses Gemini embeddings.
3. Each Streamlit session has its own in-memory document index.
4. The Redis cache uses session and document identifiers to prevent cross-session answer reuse.
5. The in-memory vector index is cleared when the application restarts.
6. Scanned documents require OCR.
7. Tesseract OCR must be installed separately on Windows.
8. Legacy Office files should be converted before uploading.
9. Correctness and semantic similarity need reference answers.
10. Retrieval metrics are estimates until human-labelled relevance data is supplied.
11. LangSmith is optional.
12. MCP requires a configured server.
13. A 5 GB upload limit is not a guarantee that a 5 GB file can be processed in memory.

## Technologies

- Python
- Streamlit
- Google Gemini
- Groq
- LangChain
- LangGraph
- LangSmith (optional)
- MCP
- Redis
- FastAPI
- RAG
- OCR
- Document parsing
- Embedding similarity

---

## Project Goal

Build a conversational multi-LLM chatbot that can understand uploaded documents, retrieve relevant context, generate answers, evaluate answer quality, and maintain isolated user sessions.
