"""DocChat's MCP server.

Lets AI apps (Claude Code, Claude Desktop, Cursor) use DocChat's documents.
Each tool is a thin wrapper around a function in app/services/tools.py,
the same functions DocChat's own agent uses. No logic is copied here.

Run from the backend folder (so Python can find the `app` package):
    npx @modelcontextprotocol/inspector venv/bin/python mcp_server.py
"""

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from app import database
from app.services import rag_service, tools

mcp = MCPServer("docchat")

MAX_NOTE_CHARS = 50_000  # add_document limit: ~12k tokens, keeps embedding cost and DB size small


# `async def`: our database code is async, so the tool is async too.
# The SDK sees that and awaits it for us.
@mcp.tool()
async def list_documents() -> dict:
    """List all documents uploaded to DocChat, with their document_id, filename and upload time.

    Use this to see which documents exist, or to find the document_id of a file by its name.
    """
    # The web app gets a session from FastAPI (get_db). We are not inside FastAPI,
    # so we open one ourselves: one session per tool call, closed when the block ends.
    async with database.SessionLocal() as db:
        return await tools.list_documents(db)


# Inputs come from the function's parameters:
#   query: str      -> required input (no default)
#   top_k: int = 3  -> optional input (has a default, so the AI may leave it out)
@mcp.tool()
async def search_documents(query: str, top_k: int = 3) -> dict:
    """Search the uploaded documents for passages that match a query (semantic search, by meaning).

    Use this whenever a question might be answered by the user's documents.
    For a question with several parts, call it once per part with a short, focused query.
    Each result has the filename and text of a passage: cite the filename in your answer.

    Args:
        query: What to look for, e.g. "refund policy for damaged items".
        top_k: How many passages to return, 1 to 10. Default 3.
    """
    async with database.SessionLocal() as db:
        # tools.search_documents already clamps top_k to 1..10,
        # so a bad value from the AI can't ask for 10,000 rows.
        return await tools.search_documents(db, query, top_k)


@mcp.tool()
async def read_document(document_id: int) -> dict:
    """Read a whole document from start to end, in order.

    Use this for summaries, or questions like "list all the rules", where you need the full text
    and not just the best-matching passages. Get the document_id from list_documents first.
    Very long documents are cut short: if "truncated" is true, say so, and use
    search_documents for details from later parts.

    Args:
        document_id: The id of the document, from list_documents.
    """
    async with database.SessionLocal() as db:
        # A wrong id does NOT raise an error. tools.read_document returns
        # {"error": "No document with document_id ..."}, so the AI can read it,
        # call list_documents, and try again with a valid id.
        return await tools.read_document(db, document_id)


# Our first WRITE tool. Annotations are labels for the CLIENT (not the AI's instructions):
#   read_only_hint=False   -> it changes data
#   destructive_hint=False -> it only adds, never overwrites or deletes
#   idempotent_hint=False  -> calling it twice makes TWO documents
#   open_world_hint=False  -> it only touches DocChat, not the outside world
# They are "hints": a client may use them to warn or ask the user, but can't be forced to.
@mcp.tool(
    annotations=ToolAnnotations(
        read_only_hint=False,
        destructive_hint=False,
        idempotent_hint=False,
        open_world_hint=False,
    )
)
async def add_document(title: str, text: str) -> dict:
    """Save a new text note into DocChat, so it can be searched later.

    Only use this when the user clearly asks to save or add something to DocChat.
    Each call creates a NEW document, so don't call it twice for the same note.

    Args:
        title: A short name for the note, e.g. "team meeting 2026-12-23". Saved as a .txt file.
        text: The note's plain text content (at most 50,000 characters).
    """
    # Guard rail 1: check the input BEFORE doing any work (embedding costs money)
    if not text.strip():
        return {"error": "The text is empty. Nothing was saved."}
    if len(text) > MAX_NOTE_CHARS:
        return {"error": f"The text is too long ({len(text)} characters). The limit is {MAX_NOTE_CHARS}."}

    # The upload pipeline picks the reader by file extension, so make sure it ends in .txt
    filename = title.strip() or "untitled"
    if not filename.lower().endswith(".txt"):
        filename += ".txt"

    async with database.SessionLocal() as db:
        try:
            # Reuse the SAME pipeline as the web app's upload button:
            # text -> chunks -> embeddings -> database
            result = await rag_service.ingest_file(db, filename, text.encode("utf-8"))
        except ValueError as e:
            # Our own "safe to show" errors, e.g. no text found
            return {"error": str(e)}

    # ingest_file returns a Pydantic object; turn it into a plain dict for the AI
    return {"saved": True, **result.model_dump()}


# ---------- Resources: data the USER (or app) picks, not actions the AI calls ----------
# A resource has an address (a URI), like a URL for a web page.


# Static resource: a fixed address, no inputs.
@mcp.resource("docchat://documents", name="all_documents", mime_type="application/json")
async def all_documents() -> dict:
    """The list of all uploaded documents (id, filename, upload time)."""
    async with database.SessionLocal() as db:
        return await tools.list_documents(db)


# Resource TEMPLATE: {document_id} in the address is filled in by the client,
# e.g. docchat://documents/1. The SDK passes that part to our function.
@mcp.resource("docchat://documents/{document_id}", name="document", mime_type="text/plain")
async def document(document_id: str) -> str:
    """The full text of one document."""
    async with database.SessionLocal() as db:
        # Values from the URI arrive as text, so turn "1" into 1 ourselves
        result = await tools.read_document(db, int(document_id))

    # A resource is read by a person or app, not retried by an AI,
    # so here an unknown id is a real error (the client shows it).
    if "error" in result:
        raise ValueError(result["error"])

    # Return plain text: the chunks joined back together
    # (chunks overlap by ~50 characters, so a few words may repeat at the joins)
    text = "\n\n".join(result["chunks"])
    if result["truncated"]:
        text += "\n\n[Document truncated: only the first part is shown.]"
    return text


# ---------- Prompts: ready-made instructions the USER picks (like saved message templates) ----------
# The function returns the message text. The client puts it in the chat as if the user typed it.
# Prompt inputs always arrive as text (strings), per the MCP spec.


@mcp.prompt()
def summarize_document(document_id: str) -> str:
    """Summarize one DocChat document in a few bullet points."""
    # This prompt reads no data itself: it tells the AI which TOOL to use.
    return (
        f"Use the read_document tool with document_id {document_id}. "
        "Then summarize the document in 5 short bullet points, in simple language. "
        "If the result says it was truncated, mention that the summary covers only the first part."
    )


@mcp.prompt()
def ask_my_docs(question: str) -> str:
    """Answer a question using only the DocChat documents, with sources."""
    return (
        f"Question: {question}\n\n"
        "Answer using ONLY the DocChat documents. Use the search_documents tool to find passages. "
        "After each fact, cite the filename it came from. "
        "If the documents don't contain the answer, say so. Don't guess."
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
