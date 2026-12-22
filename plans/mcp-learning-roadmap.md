# MCP Learning Roadmap

Goal: learn MCP (Model Context Protocol) by connecting it to DocChat, one small step at a time.

## What is MCP, in one line

MCP is a standard "plug" that lets AI apps (Claude Desktop, Claude Code, Cursor) use tools and data
from other programs, like DocChat.

## The 3 building blocks of an MCP server

| Block | Simple meaning | DocChat example |
|---|---|---|
| **Tool** | An action the AI can call | "search my documents" |
| **Resource** | Data the AI can read | "the text of document 3" |
| **Prompt** | A ready-made instruction | "summarize document 3" |

## Steps

Each step is small. We finish and test one before starting the next.

### Part 1: DocChat as an MCP server (other AI apps use DocChat)

1. **Hello MCP.** The smallest possible MCP server with one fake tool (`add(a, b)`).
   We learn how a server starts and how Claude finds its tools. No DocChat code yet.
2. **First real tool: `list_documents`.** Shows the files uploaded to DocChat.
   It reuses the function we already have in `backend/app/services/tools.py`.
3. **`search_documents` tool.** Claude can search our documents and quote the sources.
4. **`read_document` tool.** Claude can read a whole document.
5. **Resource:** each document as readable data (`docchat://documents/{id}`).
6. **Prompt:** a "summarize this document" template.
7. **`add_document` tool.** Claude can save a note into DocChat. This is our first tool that writes data.

### Part 2: DocChat as an MCP client (DocChat uses other MCP servers). Later, optional

8. **Import files** from another MCP server (e.g. a filesystem server) into DocChat.
9. **Extra agent tools:** DocChat's own agent uses tools from other MCP servers.

## Rules we follow

- One step at a time, with an explanation of each.
- Reuse existing DocChat code. Don't copy logic.
- The MCP server is a new, separate file. The web app does not change.
- No delete tool over MCP. Safety first.

## How we test each step

- **MCP Inspector**: a small web page where we click a tool and see its result.
- **Claude Code**: add our server and ask a real question.
