import os
from pathlib import Path

from dotenv import load_dotenv

# backend/.env  (this file is backend/app/config.py, so go up one folder)
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV_PATH)

# Read each setting from the environment (filled from .env above)
DATABASE_URL = os.getenv("DATABASE_URL")

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-4o-mini")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "openai/text-embedding-3-small")

# GitHub Personal Access Token, used only by github_import.py (read-only access is enough)
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")

# Give the agent extra tools from an MCP server (mcp_hello.py). Off unless set to "true".
AGENT_MCP_ENABLED = os.getenv("AGENT_MCP_ENABLED", "false").lower() == "true"

# Frontend URLs allowed to call this API (comma-separated list)
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

# Size of each embedding vector (must match the embedding model)
EMBEDDING_DIM = 1536
