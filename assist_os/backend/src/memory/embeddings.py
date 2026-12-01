"""Sprint A — embeddings stub"""
import os, httpx

OLLAMA_HOST = os.getenv("OLLAMA_HOST","http://localhost:11434")
EMBED_MODEL = os.getenv("EMBED_MODEL","nomic-embed-text")

async def embed_texts(texts: list[str], provider: str = "ollama") -> list[list[float]] | None:
    try:
        async with httpx.AsyncClient(timeout=2.0) as c:
            results = []
            for text in texts:
                r = await c.post(f"{OLLAMA_HOST}/api/embeddings", json={"model":EMBED_MODEL,"prompt":text})
                r.raise_for_status()
                results.append(r.json()["embedding"])
            return results
    except Exception:
        return None
