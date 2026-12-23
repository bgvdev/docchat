# MCP Learning Roadmap

Goal: learn MCP (Model Context Protocol) by connecting it to DocChat, one small step at a time.

**Status: done.** All 9 steps are built and tested.

## What is MCP, in one line

MCP is a standard "plug" that lets AI apps (Claude Desktop, Claude Code, Cursor) use tools and data
from other programs, like DocChat.

## The 3 building blocks of an MCP server

| Block | Simple meaning | Who picks it | DocChat example |
|---|---|---|---|
| **Tool** | An action the AI can call | the AI | "search my documents" |
| **Resource** | Data at an address | the user or app | "the text of document 3" |
| **Prompt** | A ready-made instruction | the user | "summarize document 3" |

## Steps

### Part 1: DocChat as an MCP server (other AI apps use DocChat)

All of it is in `backend/mcp_server.py`. Each piece is a thin wrapper over `app/services/tools.py`.

- [x] **1. Hello MCP.** `backend/mcp_hello.py`: the smallest server, with one `add(a, b)` tool.
  Learned: a tool is a function, the docstring and type hints are what the AI sees, and stdio means the client starts the server.
- [x] **2. `list_documents` tool.** Learned: an MCP server is not FastAPI, so it opens its own database session.
- [x] **3. `search_documents` tool.** Learned: required vs optional inputs, and never trusting AI input (`top_k` is clamped).
- [x] **4. `read_document` tool.** Learned: tools chain together, and errors are returned so the AI can retry.
- [x] **Connect Claude Code.** `claude mcp add docchat -- <venv python> <path>/mcp_server.py`.
- [x] **5. Resources.** `docchat://documents` and `docchat://documents/{document_id}`.
- [x] **6. Prompts.** `summarize_document` and `ask_my_docs`, which show up as slash commands in Claude Code.
- [x] **7. `add_document` tool.** The first write tool. Learned: check input before doing work, and annotations are only hints. Real safety is what the code allows.

### Part 2: DocChat as an MCP client (DocChat uses other MCP servers)

- [x] **8. Import from GitHub.** `backend/github_import.py` connects to GitHub's remote MCP server over HTTPS
  with a token, then imports a repo folder's `.md` and `.txt` files.
  Learned: remote (HTTP) vs local (stdio) servers, logging in with a token, exploring an unknown server's
  result shapes before using them, and keeping the token's permissions as small as possible.
- [x] **9. Extra agent tools.** `backend/app/services/mcp_tools.py` gives DocChat's agent the tools of an
  MCP server (`mcp_hello.py`) at runtime. Turn it on with `AGENT_MCP_ENABLED=true`.
  Learned: MCP tools convert to the OpenAI format by renaming one field, prefixes avoid name clashes,
  and the connection must stay open for the whole agent loop.

## Rules we followed

- One step at a time, with an explanation of each.
- Reuse existing DocChat code. Don't copy logic.
- MCP lives in separate files. The web app changed only where Step 9 needed it, behind a setting that is off by default.
- No delete tool over MCP. Safety first.

## Ideas for later

- **OAuth instead of a static token.** "Connect your GitHub" per user, the way chatbots do it. It needs user accounts in DocChat first.
- **Google Drive import.** Google's Drive MCP server only supports OAuth, so it comes after the item above.
- **One MCP connection for the whole backend.** Start it once in FastAPI's `lifespan` instead of once per agent question.
- **GitHub import improvements.** Read subfolders, read a branch with `ref`, and re-import changed files.
