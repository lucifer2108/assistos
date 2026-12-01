"""
ASSIST OS — Vector Store (v2.0)
Local ChromaDB RAG engine with nomic-embed-text via Ollama for embeddings.
Falls back to ChromaDB's default embeddings or in-memory store if ChromaDB is unavailable.
"""
from typing import Any
from src.memory.retrieval import _chroma, _col, embed_texts


def get_chroma_client():
    return _chroma()


def get_or_create_collection(name: str):
    return _col(name)


async def upsert_documents(
    collection_name: str,
    documents: list[str],
    ids: list[str],
    metadatas: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Upserts documents with Ollama embeddings into ChromaDB (or fallback store)."""
    if not documents:
        return {"upserted": 0, "collection": collection_name}
    collection = get_or_create_collection(collection_name)
    embeddings = await embed_texts(documents)

    kwargs: dict[str, Any] = {
        "documents": documents,
        "ids": ids,
        "metadatas": metadatas or [{} for _ in documents],
    }
    if embeddings:
        kwargs["embeddings"] = embeddings

    collection.upsert(**kwargs)
    return {"upserted": len(documents), "collection": collection_name}


async def query_documents(
    collection_name: str,
    query: str,
    n_results: int = 5,
) -> list[dict[str, Any]]:
    """Semantic similarity search — returns top-N relevant documents."""
    collection = get_or_create_collection(collection_name)
    total = collection.count()
    if total == 0:
        return []
    n_res = min(n_results, total)
    query_embedding = await embed_texts([query])

    if query_embedding:
        results = collection.query(query_embeddings=query_embedding, n_results=n_res)
    else:
        results = collection.query(query_texts=[query], n_results=n_res)

    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]
    ids = results.get("ids", [[]])[0]

    return [
        {
            "id": ids[i],
            "document": docs[i],
            "metadata": metas[i],
            "score": round(1 - distances[i], 4) if distances else None,
        }
        for i in range(len(docs))
    ]


def list_collections() -> list[str]:
    return [c.name for c in get_chroma_client().list_collections()]


def delete_collection(name: str) -> bool:
    try:
        get_chroma_client().delete_collection(name)
        return True
    except Exception:
        return False


def collection_stats(name: str) -> dict[str, Any]:
    col = get_or_create_collection(name)
    return {"name": name, "count": col.count()}
