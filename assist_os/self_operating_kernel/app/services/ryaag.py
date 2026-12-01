from typing import Any

_DOCS: dict[str, list[dict[str, Any]]] = {}

def chunk(text: str, size: int = 400) -> list[str]:
    return [text[i:i+size] for i in range(0, len(text), size)] or [""]

def ingest(doc_id: str, text: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    metadata = metadata or {}
    chunks = chunk(text)
    _DOCS[doc_id] = [
        {"chunk_id": f"{doc_id}#{i}", "text": c, "metadata": metadata}
        for i, c in enumerate(chunks)
    ]
    return {"doc_id": doc_id, "chunks": len(chunks)}

def query(q: str, top_k: int = 5) -> list[dict[str, Any]]:
    ql = q.lower()
    scored = []
    for doc_id, chunks in _DOCS.items():
        for c in chunks:
            score = sum(1 for tok in ql.split() if tok in c["text"].lower())
            if score > 0:
                scored.append({
                    "doc_id": doc_id,
                    "chunk_id": c["chunk_id"],
                    "score": score,
                    "snippet": c["text"][:240],
                    "metadata": c["metadata"],
                })
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]

def list_documents() -> list[dict[str, Any]]:
    return [
        {"doc_id": doc_id, "chunks": len(chunks)}
        for doc_id, chunks in _DOCS.items()
    ]
