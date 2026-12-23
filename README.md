# DocChat

**Chat with your documents. Every answer cites its source.**

Upload `.txt` and `.pdf` files and ask questions about them. Answers come only from your documents, and each one lists the passages it used.

**[Live demo](https://aidocchat.vercel.app)** · **[API docs](https://docchat-fut7.onrender.com/docs)**

![DocChat](docs/screenshots/chat-desktop.png)

## Contents

- [Features](#features)
- [Tech stack](#tech-stack)
- [How it works](#how-it-works)
- [Run it locally](#run-it-locally)
- [Configuration](#configuration)
- [MCP](#mcp)
- [Deployment](#deployment)
- [API](#api)
- [Project structure](#project-structure)

## Features

- **Answers with sources.** Every answer shows the document chunks it came from.
- **Two answer modes.** A fast, fixed RAG pipeline, or an agent that picks its own tools.
- **Live streaming.** Answers, sources and agent steps stream to the browser as they happen.
- **Conversation memory.** Agent mode remembers the last 20 messages.
- **Safe by design.** The agent can only *propose* a delete. Nothing is removed until you confirm it.
- **No framework magic.** The agent uses plain tool calling, with no LangChain or LangGraph.
- **Speaks MCP.** Claude Code and other AI apps can search your documents, and DocChat can import docs from GitHub's MCP server.
- **Works on mobile.**

## Tech stack

| Layer | Technology | Hosted on |
|---|---|---|
| Frontend | React 19, Vite | [Vercel](https://aidocchat.vercel.app) |
| Backend | FastAPI, SQLAlchemy (async), Alembic | [Render](https://docchat-fut7.onrender.com) |
| Database | PostgreSQL + [pgvector](https://github.com/pgvector/pgvector) | [Neon](https://neon.tech) |
| LLM and embeddings | [OpenRouter](https://openrouter.ai) (`gpt-4o-mini`, `text-embedding-3-small` by default) | — |

## How it works

When you upload a file, the backend extracts its text, splits it into chunks, embeds each chunk and stores the vectors in pgvector.

When you ask a question, one of two modes answers it:

| Mode | How it works |
|---|---|
| **Normal** | A fixed pipeline: embed the question, fetch the top 3 chunks from pgvector, then stream the answer. |
| **Agent** | The LLM decides which tools to call and in what order (in parallel or chained, up to 5 rounds). It streams its steps live, remembers the conversation, and asks you before changing anything. |

### Agent tools

| Tool | Purpose |
|---|---|
| `search_documents` | Semantic search for specific facts |
| `list_documents` | List the uploaded files and their ids |
| `read_document` | Read a whole document in order, for summaries and "list all" questions |
| `get_neighbouring_chunks` | Read the text around a search result that was cut off |
| `delete_document` | **Propose** a delete. Nothing happens until you click **Delete** in the chat. |

## Run it locally

You need Python 3.12+, Node 20+, PostgreSQL with [pgvector](https://github.com/pgvector/pgvector), and an [OpenRouter API key](https://openrouter.ai/keys).

**1. Create the database**

```bash
sudo -u postgres psql -c "CREATE DATABASE rag_db_002;"
```

**2. Start the backend** (from `backend/`)

Create `backend/.env` first (see [Configuration](#configuration)), then:

```bash
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head            # creates the pgvector extension, tables and indexes
uvicorn app.main:app --reload   # http://localhost:8000/docs
```

**3. Start the frontend** (from `frontend/`)

```bash
cd frontend
cp .env.example .env
npm install
npm run dev                     # http://localhost:5173
```

## Configuration

### Backend: `backend/.env`

```env
DATABASE_URL=postgresql://postgres:YOUR_DB_PASSWORD@localhost:5432/rag_db_002
OPENROUTER_API_KEY=YOUR_OPENROUTER_KEY
LLM_MODEL=openai/gpt-4o-mini
EMBEDDING_MODEL=openai/text-embedding-3-small
CORS_ORIGINS=http://localhost:5173
```

| Variable | Required | Default | Description |
|---|---|---|---|
| `DATABASE_URL` | Yes | — | PostgreSQL connection string. The database needs pgvector. |
| `OPENROUTER_API_KEY` | Yes | — | Your OpenRouter key |
| `LLM_MODEL` | No | `openai/gpt-4o-mini` | Chat model, as an OpenRouter model id |
| `EMBEDDING_MODEL` | No | `openai/text-embedding-3-small` | Embedding model. It must return 1536-dimension vectors. |
| `OPENROUTER_BASE_URL` | No | `https://openrouter.ai/api/v1` | Any OpenAI-compatible API |
| `CORS_ORIGINS` | No | `http://localhost:5173` | Frontend URLs that may call the API, separated by commas |
| `GITHUB_TOKEN` | No | — | GitHub token for `github_import.py`. Read-only access to Contents is enough. |
| `AGENT_MCP_ENABLED` | No | `false` | Set to `true` to give the agent the tools of `mcp_hello.py` |

### Frontend: `frontend/.env`

```env
VITE_API_URL=http://localhost:8000
```

`VITE_API_URL` is the backend URL. Only variables that start with `VITE_` reach the frontend, and they end up in the browser bundle, so never put secrets such as `DATABASE_URL` there.

### Database migrations

To change the schema, edit a model, then run:

```bash
alembic revision --autogenerate -m "describe the change"
alembic upgrade head
```

## MCP

[MCP](https://modelcontextprotocol.io) (Model Context Protocol) is a standard way for AI apps to use tools and data from other programs. DocChat uses it in both directions. Run every command below from `backend/`.

### DocChat as an MCP server

`mcp_server.py` lets AI apps such as Claude Code, Claude Desktop and Cursor use your documents. It talks to the database directly, so the web app doesn't need to be running.

| Type | Name | What it does |
|---|---|---|
| Tool | `list_documents` | List the uploaded files |
| Tool | `search_documents` | Semantic search, with the source filename |
| Tool | `read_document` | Read a whole document |
| Tool | `add_document` | Save a text note (up to 50,000 characters) |
| Resource | `docchat://documents` | The document list |
| Resource | `docchat://documents/{document_id}` | One document's full text |
| Prompt | `summarize_document`, `ask_my_docs` | Ready-made instructions |

There is no delete tool. Deletes only happen in the web app.

Try it in MCP Inspector:

```bash
npx @modelcontextprotocol/inspector venv/bin/python mcp_server.py
```

Connect it to Claude Code (use absolute paths):

```bash
claude mcp add docchat -- /path/to/backend/venv/bin/python /path/to/backend/mcp_server.py
```

`mcp_hello.py` is a minimal example server with a single `add(a, b)` tool.

### DocChat as an MCP client

**Import docs from GitHub.** `github_import.py` connects to GitHub's remote MCP server with `GITHUB_TOKEN` and imports the `.md` and `.txt` files from one folder of a repo. Files over 200 KB are skipped. Each document is named `owner/repo/path`, and running the import again skips files you already have.

```bash
venv/bin/python github_import.py OWNER/REPO           # top-level folder
venv/bin/python github_import.py OWNER/REPO docs      # one sub-folder
```

**Extra agent tools.** With `AGENT_MCP_ENABLED=true`, the agent starts `mcp_hello.py` for each question and can call its tools, which appear in the agent's steps as `mcp_add`. The code is in `app/services/mcp_tools.py`.

## Deployment

The live demo runs on three free-tier-friendly services:

| Part | Service | URL |
|---|---|---|
| Frontend | Vercel | https://aidocchat.vercel.app |
| Backend | Render | https://docchat-fut7.onrender.com |
| Database | Neon (Postgres + pgvector) | — |

## API

Interactive docs: [docchat-fut7.onrender.com/docs](https://docchat-fut7.onrender.com/docs)

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Backend status |
| POST | `/documents/upload` | Upload a `.txt`, `.md` or `.pdf` file (multipart field `file`) |
| GET | `/documents` | List documents |
| DELETE | `/documents/{id}` | Delete a document and its chunks |
| POST | `/chat/stream` | Normal mode, NDJSON stream |
| POST | `/chat/agent/stream` | Agent mode, NDJSON stream. Accepts an optional `history` (the last 20 messages). |
| POST | `/chat/ask`, `/chat/agent` | The same as above, returned as one JSON response |

The streams send one JSON object per line. Each object has a `type`:

| Type | Meaning |
|---|---|
| `step` | A tool call (Agent mode only) |
| `confirm` | An action waiting for your approval (Agent mode only) |
| `sources` | The chunks used for the answer |
| `token` | A piece of the answer text |
| `done` | The answer is finished |
| `error` | Something went wrong |

## Project structure

```
backend/
├── mcp_server.py       DocChat's MCP server (tools, resources, prompts)
├── mcp_hello.py        minimal example MCP server
└── github_import.py    MCP client that imports docs from GitHub
backend/app/
├── routes/         HTTP endpoints
├── services/       RAG pipeline, agent loop, tools, MCP agent tools, LLM and embedding calls
├── repositories/   SQL, including the vector search
├── models/         SQLAlchemy tables (documents, chunks)
└── schemas/        Pydantic request and response models
frontend/src/
├── api/            backend calls and the NDJSON stream reader
├── hooks/          useChat (messages, streaming, memory) and useDocuments
└── components/     chat/ (thread, messages, composer) and sidebar/ (upload, document list)
```
