"""ASSIST OS — Sprint A · Knowledge Pipeline API Router"""
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pydantic import BaseModel
from src.knowledge.pipeline import pipeline, DocumentType, _seen_hashes

router = APIRouter(prefix="/knowledge", tags=["Knowledge Engine — Sprint A·A2"])


class IngestTextRequest(BaseModel):
    text: str
    source: str = "manual"
    collection: str = "default"
    min_quality: float = 0.3
    use_llm_classification: bool = False


class IngestUrlRequest(BaseModel):
    url: str
    collection: str = "default"
    min_quality: float = 0.3


@router.post("/ingest/text")
async def ingest_text(req: IngestTextRequest):
    """Runs text through the full 7-stage knowledge pipeline."""
    result = await pipeline.ingest(
        text=req.text,
        source=req.source,
        collection=req.collection,
        source_type="text",
        min_quality=req.min_quality,
        use_llm_classification=req.use_llm_classification,
    )
    return {
        "doc_id": result.doc_id,
        "source": result.source,
        "success": result.success,
        "doc_type": str(result.doc_type),
        "chunks_stored": result.chunks_stored,
        "is_duplicate": result.is_duplicate,
        "quality_score": result.quality_score,
        "duration_s": round(result.duration_s, 3),
        "errors": result.errors,
        "metadata": result.metadata,
    }


@router.post("/ingest/url")
async def ingest_url(req: IngestUrlRequest):
    """Fetches a URL, extracts content, runs through knowledge pipeline."""
    result = await pipeline.ingest(
        text=req.url,
        source=req.url,
        collection=req.collection,
        source_type="url",
        min_quality=req.min_quality,
    )
    return {
        "doc_id": result.doc_id,
        "url": req.url,
        "success": result.success,
        "doc_type": str(result.doc_type),
        "chunks_stored": result.chunks_stored,
        "is_duplicate": result.is_duplicate,
        "quality_score": result.quality_score,
        "duration_s": round(result.duration_s, 3),
        "errors": result.errors,
    }


@router.post("/ingest/file")
async def ingest_file(
    file: UploadFile = File(...),
    collection: str = Form(default="default"),
    min_quality: float = Form(default=0.3),
):
    """Uploads and ingests a .txt, .md, or .pdf file through the knowledge pipeline."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    content = await file.read()
    is_pdf = file.filename.endswith(".pdf")

    result = await pipeline.ingest(
        text=content if is_pdf else content.decode("utf-8", errors="replace"),  # type: ignore
        source=file.filename,
        collection=collection,
        source_type="pdf_bytes" if is_pdf else "text",
        min_quality=min_quality,
    )
    return {
        "filename": file.filename,
        "doc_id": result.doc_id,
        "success": result.success,
        "doc_type": str(result.doc_type),
        "chunks_stored": result.chunks_stored,
        "is_duplicate": result.is_duplicate,
        "quality_score": result.quality_score,
        "errors": result.errors,
    }


@router.get("/document-types")
async def list_document_types():
    return {
        "types": [str(t) for t in DocumentType],
        "description": "Classification taxonomy used by the knowledge pipeline",
    }


@router.get("/pipeline/status")
async def pipeline_status():
    """Returns knowledge pipeline configuration and stats."""
    return {
        "stages": [
            "extractor", "validator", "deduplicator",
            "classifier", "chunker", "embedder", "memory_writer"
        ],
        "document_types": [str(t) for t in DocumentType],
        "dedup_hashes_tracked": len(_seen_hashes),
        "status": "operational",
    }
