"""
ASSIST OS — Google Drive Connector (Step 3)
Ingests Google Drive documents into vector memory via OAuth2 service account.
Requires GOOGLE_CREDENTIALS_JSON env var pointing to service account JSON file.
"""
import os
import httpx
from src.memory.memory_manager import MemoryManager

GOOGLE_CREDENTIALS = os.getenv("GOOGLE_CREDENTIALS_JSON", "")


async def ingest_google_drive_file(
    file_id: str,
    collection: str = "google_drive",
    access_token: str = "",
) -> dict:
    """
    Downloads a Google Drive plain-text or doc file and ingests it into memory.
    access_token: OAuth2 Bearer token obtained via Google OAuth flow.
    """
    if not access_token:
        return {"error": "access_token required. Complete Google OAuth flow first."}

    export_url = f"https://www.googleapis.com/drive/v3/files/{file_id}/export"

    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(
            export_url,
            params={"mimeType": "text/plain"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        if r.status_code != 200:
            return {"error": f"Drive API error {r.status_code}: {r.text[:200]}"}

        content = r.text

    mm = MemoryManager(collection=collection)
    result = await mm.remember(content, source=f"gdrive:{file_id}")
    return {**result, "file_id": file_id, "collection": collection}


async def list_drive_files(access_token: str, max_results: int = 20) -> list[dict]:
    """Lists recent files from Google Drive."""
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(
            "https://www.googleapis.com/drive/v3/files",
            params={
                "pageSize": max_results,
                "fields": "files(id,name,mimeType,modifiedTime)",
            },
            headers={"Authorization": f"Bearer {access_token}"},
        )
        r.raise_for_status()
        return r.json().get("files", [])
