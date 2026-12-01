"""Sprint A — Vector retrieval (ChromaDB with automatic in-memory fallback when chromadb is not installed)"""
import os
from typing import Any
from src.memory.embeddings import embed_texts

try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    CHROMADB_AVAILABLE = True
except ImportError:
    chromadb = None  # type: ignore
    ChromaSettings = None  # type: ignore
    CHROMADB_AVAILABLE = False

CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_data")
_client = None


class _FallbackCollection:
    """In-memory Chroma-compatible collection when `chromadb` is not installed."""
    def __init__(self, name: str):
        self.name = name
        self._items: dict[str, dict[str, Any]] = {}

    def count(self) -> int:
        return len(self._items)

    def upsert(self, documents: list[str], ids: list[str], metadatas: list[dict[str, Any]] | None = None, embeddings: Any = None) -> None:
        metas = metadatas or [{} for _ in documents]
        for i, doc_id in enumerate(ids):
            self._items[doc_id] = {
                "id": doc_id,
                "document": documents[i],
                "metadata": metas[i] if i < len(metas) else {},
            }

    def get(self, limit: int = 10_000) -> dict[str, list[Any]]:
        items = list(self._items.values())[:limit]
        return {
            "ids": [x["id"] for x in items],
            "documents": [x["document"] for x in items],
            "metadatas": [x["metadata"] for x in items],
        }

    def query(self, query_texts: list[str] | None = None, query_embeddings: Any = None, n_results: int = 5) -> dict[str, list[list[Any]]]:
        q = (query_texts[0] if query_texts else "").lower()
        q_tokens = set(q.split())
        scored = []
        for item in self._items.values():
            doc_lower = item["document"].lower()
            overlap = sum(1 for t in q_tokens if t in doc_lower) if q_tokens else 1
            dist = max(0.0, 1.0 - min(0.95, overlap * 0.25))
            scored.append((dist, item))
        scored.sort(key=lambda x: x[0])
        top = [x[1] for x in scored[:n_results]]
        dists = [x[0] for x in scored[:n_results]]
        return {
            "ids": [[x["id"] for x in top]],
            "documents": [[x["document"] for x in top]],
            "metadatas": [[x["metadata"] for x in top]],
            "distances": [dists],
        }


class _FallbackClient:
    def __init__(self):
        self._cols: dict[str, _FallbackCollection] = {}

    def get_or_create_collection(self, name: str, metadata: dict[str, Any] | None = None) -> _FallbackCollection:
        if name not in self._cols:
            self._cols[name] = _FallbackCollection(name)
        return self._cols[name]

    def list_collections(self) -> list[_FallbackCollection]:
        return list(self._cols.values())

    def delete_collection(self, name: str) -> None:
        if name not in self._cols:
            raise ValueError(f"Collection {name} does not exist")
        del self._cols[name]


def _chroma():
    global _client
    if _client is None:
        if CHROMADB_AVAILABLE:
            _client = chromadb.PersistentClient(path=CHROMA_PATH, settings=ChromaSettings(anonymized_telemetry=False))
        else:
            _client = _FallbackClient()
    return _client


def _col(name: str):
    return _chroma().get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})


async def upsert(collection: str, documents: list[str], ids: list[str], metadatas: list[dict] | None = None, embeddings=None) -> int:
    if not documents:
        return 0
    col = _col(collection)
    kwargs: dict[str, Any] = {"documents": documents, "ids": ids, "metadatas": metadatas or [{} for _ in documents]}
    if embeddings and len(embeddings) == len(documents):
        kwargs["embeddings"] = embeddings
    col.upsert(**kwargs)
    return len(documents)


async def search(query: str, collection: str = "default", top_k: int = 5) -> list[dict[str, Any]]:
    col = _col(collection)
    total = col.count()
    if total == 0:
        return []
    embs = await embed_texts([query])
    n_res = min(top_k, total)
    if embs:
        results = col.query(query_embeddings=embs, n_results=n_res)
    else:
        results = col.query(query_texts=[query], n_results=n_res)
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]
    ids = results.get("ids", [[]])[0]
    return [
        {
            "id": ids[i],
            "document": docs[i],
            "metadata": metas[i],
            "score": round(1 - dists[i], 4) if i < len(dists) else 1.0,
        }
        for i in range(len(docs))
    ]


_collection = _col  # name used by training/finetune.py


def collection_count(name: str) -> int:
    return _col(name).count()


def list_collections() -> list[str]:
    return [c.name for c in _chroma().list_collections()]
