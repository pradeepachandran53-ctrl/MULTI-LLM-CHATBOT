# MULTI-LLM CHATBOT

**🚀 Live App: [Click Here to Open Chatbot](https://multi-llm-chatbot-zifmeenlqvfj5dungu7wy8.streamlit.app/)**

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
