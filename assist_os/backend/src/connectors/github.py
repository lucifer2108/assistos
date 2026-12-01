"""
ASSIST OS — GitHub Connector (Step 3)
Clones/fetches GitHub repositories and ingests source files into vector memory.
Requires GITHUB_ACCESS_TOKEN env var.
"""
import os
import httpx
import base64
from src.memory.memory_manager import MemoryManager

GITHUB_TOKEN = os.getenv("GITHUB_ACCESS_TOKEN", "")
GITHUB_API = "https://api.github.com"
INGESTABLE_EXTENSIONS = {".py", ".js", ".ts", ".md", ".txt", ".go", ".java", ".cpp", ".c", ".rs"}


async def _get_repo_tree(owner: str, repo: str, branch: str = "main") -> list[dict]:
    """Fetches the full file tree of a GitHub repository."""
    headers = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(
            f"{GITHUB_API}/repos/{owner}/{repo}/git/trees/{branch}",
            headers=headers,
            params={"recursive": "1"},
        )
        r.raise_for_status()
        return r.json().get("tree", [])


async def _get_file_content(owner: str, repo: str, path: str) -> str:
    """Fetches and decodes a single file from GitHub."""
    headers = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(
            f"{GITHUB_API}/repos/{owner}/{repo}/contents/{path}",
            headers=headers,
        )
        r.raise_for_status()
        data = r.json()
        if data.get("encoding") == "base64":
            return base64.b64decode(data["content"]).decode("utf-8", errors="replace")
        return data.get("content", "")


async def ingest_github_repo(
    owner: str,
    repo: str,
    branch: str = "main",
    collection: str = "github",
    max_files: int = 50,
) -> dict:
    """
    Ingests source code files from a GitHub repository into vector memory.
    Filters to INGESTABLE_EXTENSIONS only. Respects max_files limit.
    """
    tree = await _get_repo_tree(owner, repo, branch)
    files = [
        f for f in tree
        if f["type"] == "blob"
        and any(f["path"].endswith(ext) for ext in INGESTABLE_EXTENSIONS)
        and f.get("size", 0) < 100_000  # Skip files > 100KB
    ][:max_files]

    mm = MemoryManager(collection=collection)
    ingested = 0
    errors = []

    for file in files:
        try:
            content = await _get_file_content(owner, repo, file["path"])
            if content.strip():
                ext = "." + file["path"].rsplit(".", 1)[-1]
                strategy = "code" if ext in {".py", ".js", ".ts", ".go"} else "paragraph"
                await mm.remember(
                    content,
                    source=f"github:{owner}/{repo}/{file['path']}",
                    strategy=strategy,
                )
                ingested += 1
        except Exception as e:
            errors.append({"file": file["path"], "error": str(e)})

    return {
        "repo": f"{owner}/{repo}",
        "branch": branch,
        "files_ingested": ingested,
        "files_found": len(files),
        "errors": errors,
        "collection": collection,
    }
