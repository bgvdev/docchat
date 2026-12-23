"""Import docs from a GitHub repo into DocChat, through GitHub's official MCP server.

DocChat is the CLIENT. GitHub runs the SERVER on its own machines, so we connect
to a URL over HTTPS (not stdio) and log in with a Personal Access Token.

Run from the backend folder:
    venv/bin/python github_import.py OWNER/REPO            # the repo's top-level folder
    venv/bin/python github_import.py OWNER/REPO plans      # one sub-folder
"""

import asyncio
import json
import sys

from mcp import Client
from mcp.client.oauth import BearerAuth

from app import config, database
from app.repositories import document_repository
from app.services import rag_service

# GitHub's remote MCP server. Nothing to install: it runs at GitHub.
GITHUB_MCP_URL = "https://api.githubcopilot.com/mcp/"

IMPORT_EXTENSIONS = (".md", ".txt")
MAX_FILE_BYTES = 200_000  # skip very large files: they cost a lot to embed


def file_text(result) -> str | None:
    """A FILE result = a text block (status message) + a RESOURCE block (the file). Return the file."""
    for block in result.content:
        if block.type == "resource":
            return block.resource.text
    return None


def folder_entries(result) -> list[dict]:
    """A FOLDER result = one TEXT block holding a JSON list of entries."""
    return json.loads(result.content[0].text)


async def import_repo(owner: str, repo: str, folder: str):
    if not config.GITHUB_TOKEN:
        print("GITHUB_TOKEN is missing in backend/.env")
        return

    # Files already in DocChat are skipped, so running this twice adds no duplicates
    async with database.SessionLocal() as db:
        existing = {d.filename for d in await document_repository.list_all(db)}

    # Client("https://...") connects to a server somewhere else.
    # BearerAuth sends our token with every request:  Authorization: Bearer <token>
    async with Client(GITHUB_MCP_URL, auth=BearerAuth(config.GITHUB_TOKEN)) as client:

        # 1. List the folder
        listing = await client.call_tool("get_file_contents", {"owner": owner, "repo": repo, "path": folder})
        if listing.is_error:
            print("Could not list the folder:", listing.content[0].text)
            return

        # 2. Keep only small .md / .txt FILES (not folders, not images, not huge files)
        files = [
            entry
            for entry in folder_entries(listing)
            if entry["type"] == "file"
            and entry["name"].lower().endswith(IMPORT_EXTENSIONS)
            and entry["size"] <= MAX_FILE_BYTES
        ]
        print(f"Found {len(files)} .md/.txt file(s) in {owner}/{repo}/{folder.strip('/')}")

        for entry in files:
            # Name it after where it came from, e.g. "bgvdev/docchat/README.md".
            # That name shows up in DocChat's answers as the source.
            doc_name = f"{owner}/{repo}/{entry['path']}"
            if doc_name in existing:
                print(f"  skip   {doc_name} (already in DocChat)")
                continue

            # 3. Read the file
            result = await client.call_tool(
                "get_file_contents", {"owner": owner, "repo": repo, "path": entry["path"]}
            )
            text = None if result.is_error else file_text(result)
            if not text:
                print(f"  error  {doc_name}: could not read the file")
                continue

            # 4. Same pipeline as the web upload button and the add_document MCP tool
            async with database.SessionLocal() as db:
                try:
                    saved = await rag_service.ingest_file(db, doc_name, text.encode("utf-8"))
                except ValueError as e:  # e.g. an empty file
                    print(f"  error  {doc_name}: {e}")
                    continue
            print(f"  added  {doc_name} ({saved.chunk_count} chunks)")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or "/" not in sys.argv[1]:
        print("Usage: venv/bin/python github_import.py OWNER/REPO [FOLDER]")
        sys.exit(1)

    owner, repo = sys.argv[1].split("/", 1)
    folder = sys.argv[2] if len(sys.argv) == 3 else "/"
    asyncio.run(import_repo(owner, repo, folder))
