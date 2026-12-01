"""
ASSIST OS — Memory & RAG Router (v2.0)
Document ingestion, semantic search, and knowledge base management.
"""
import uuid
from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from pydantic import BaseModel
from src.memory.vector_store import (
    upsert_documents,
    query_documents,
    list_collections,
    delete_collection,
    collection_stats,
)

router = APIRouter(prefix="/memory", tags=["Memory & RAG"])


# ── Schemas ───────────────────────────────────────────────────────────────────
class IngestRequest(BaseModel):
    collection: str = "default"
    documents: list[str]
    ids: list[str] | None = None
    metadatas: list[dict] | None = None


class SearchRequest(BaseModel):
    collection: str = "default"
    query: str
    n_results: int = 5


class RAGChatRequest(BaseModel):
    collection: str = "default"
    question: str
    n_results: int = 3
    provider: str = "ollama"


# ── Endpoints ─────────────────────────────────────────────────────────────────
@router.get("/collections")
async def get_collections():
    """Lists all available knowledge base collections."""
    cols = list_collections()
    return {"collections": cols, "count": len(cols)}


@router.get("/collections/{name}/stats")
async def get_collection_stats(name: str):
    """Returns document count for a collection."""
    return collection_stats(name)


@router.delete("/collections/{name}")
async def remove_collection(name: str):
    """Deletes a collection and all its documents."""
    success = delete_collection(name)
    if not success:
        raise HTTPException(status_code=404, detail="Collection not found")
    return {"deleted": name}


@router.post("/ingest")
async def ingest_documents(req: IngestRequest):
    """
    Ingests text documents into a ChromaDB collection with Ollama embeddings.
    Auto-generates IDs if not provided.
    """
    ids = req.ids or [str(uuid.uuid4()) for _ in req.documents]
    if len(ids) != len(req.documents):
        raise HTTPException(status_code=400, detail="ids length must match documents length")

    result = await upsert_documents(
        collection_name=req.collection,
        documents=req.documents,
        ids=ids,
        metadatas=req.metadatas,
    )
    return result


@router.post("/ingest/file")
async def ingest_file(
    file: UploadFile = File(...),
    collection: str = Form(default="default"),
):
    """
    Uploads a .txt or .md file and ingests its content into the vector store.
    Chunks the file into paragraphs automatically.
    """
    if not file.filename.endswith((".txt", ".md")):
        raise HTTPException(status_code=400, detail="Only .txt and .md files are supported.")

    content = await file.read()
    text = content.decode("utf-8", errors="replace")

    # Split into chunks by double newline (paragraphs)
    chunks = [c.strip() for c in text.split("\n\n") if len(c.strip()) > 30]

    if not chunks:
        raise HTTPException(status_code=400, detail="No usable content found in file.")

    ids = [f"{file.filename}-chunk-{i}" for i in range(len(chunks))]
    metadatas = [{"source": file.filename, "chunk": i} for i in range(len(chunks))]

    result = await upsert_documents(
        collection_name=collection,
        documents=chunks,
        ids=ids,
        metadatas=metadatas,
    )
    return {**result, "filename": file.filename, "chunks": len(chunks)}


@router.post("/search")
async def search_documents(req: SearchRequest):
    """
    Performs semantic similarity search against a knowledge base collection.
    Returns top-N most relevant document chunks with relevance scores.
    """
    try:
        results = await query_documents(
            collection_name=req.collection,
            query=req.query,
            n_results=req.n_results,
        )
        return {"query": req.query, "results": results, "count": len(results)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search error: {str(e)}")


@router.post("/chat")
async def rag_chat(req: RAGChatRequest):
    """
    RAG-powered Q&A: retrieves relevant context from the vector store,
    then generates a grounded answer via the selected LLM provider.
    """
    from src.agents.llm_router import llm_chat

    # Step 1: Retrieve relevant context
    try:
        results = await query_documents(
            collection_name=req.collection,
            query=req.question,
            n_results=req.n_results,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Retrieval error: {str(e)}")

    if not results:
        return {
            "answer": "No relevant documents found in the knowledge base.",
            "sources": [],
            "context_used": 0,
        }

    # Step 2: Build context-augmented prompt
    context = "\n\n---\n\n".join(r["document"] for r in results)
    system = (
        "You are ASSIST OS, a helpful AI assistant. "
        "Answer the question using ONLY the provided context. "
        "If the answer is not in the context, say so clearly."
    )
    prompt = f"CONTEXT:\n{context}\n\nQUESTION: {req.question}\n\nANSWER:"

    # Step 3: Generate answer
    try:
        answer = await llm_chat(prompt, system=system, provider=req.provider)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"LLM error: {str(e)}")

    return {
        "answer": answer,
        "sources": [r["metadata"] for r in results],
        "context_used": len(results),
        "provider": req.provider,
    }
