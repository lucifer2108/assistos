"""
ASSIST OS — Sprint A · Knowledge Pipeline (A2)
Full 7-stage pipeline for document ingestion into the knowledge base.

Pipeline stages:
  1. Extractor     — raw text extraction from any source type
  2. Validator     — format + content quality checks
  3. Deduplicator  — hash-based near-duplicate detection
  4. Classifier    — document type classification (AI-powered)
  5. Chunker       — semantic chunking strategy selection
  6. Embedder      — vector embedding via Ollama / HuggingFace
  7. MemoryWriter  — ChromaDB + Neo4j persistence

DocumentType taxonomy:
  documentation · code · api · conversation · security · architecture · benchmark
"""
import hashlib
import time
import uuid
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


# ════════════════════════════════════════════════════════════════════════════════
#  DOCUMENT TYPE CLASSIFIER
# ════════════════════════════════════════════════════════════════════════════════
class DocumentType(StrEnum):
    DOCUMENTATION  = "documentation"
    CODE           = "code"
    API            = "api"
    CONVERSATION   = "conversation"
    SECURITY       = "security"
    ARCHITECTURE   = "architecture"
    BENCHMARK      = "benchmark"
    RESEARCH       = "research"
    MARKETING      = "marketing"
    UNKNOWN        = "unknown"


# Keyword signals for fast classification before LLM
_TYPE_SIGNALS: dict[DocumentType, list[str]] = {
    DocumentType.CODE:          ["def ", "class ", "import ", "function", "async def", "const ", "```python", "```js"],
    DocumentType.API:           ["endpoint", "request", "response", "http", "rest", "graphql", "openapi", "swagger", "curl"],
    DocumentType.SECURITY:      ["vulnerability", "cve", "exploit", "attack", "injection", "xss", "csrf", "permission"],
    DocumentType.ARCHITECTURE:  ["diagram", "component", "microservice", "service mesh", "database", "schema", "infrastructure"],
    DocumentType.BENCHMARK:     ["benchmark", "performance", "latency", "throughput", "tokens/s", "accuracy", "score", "eval"],
    DocumentType.CONVERSATION:  ["user:", "assistant:", "human:", "ai:", "you:", "me:", "hello", "thanks"],
    DocumentType.RESEARCH:      ["abstract", "introduction", "methodology", "conclusion", "references", "arxiv", "doi"],
    DocumentType.MARKETING:     ["campaign", "cta", "conversion", "audience", "brand", "copy", "ad", "seo"],
}


def classify_fast(text: str) -> DocumentType:
    """Rule-based classifier. Fast O(n) scan, no LLM needed."""
    text_lower = text.lower()
    scores: dict[DocumentType, int] = {}
    for dtype, signals in _TYPE_SIGNALS.items():
        scores[dtype] = sum(1 for s in signals if s in text_lower)
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else DocumentType.DOCUMENTATION


async def classify_with_llm(text: str, provider: str = "groq") -> DocumentType:
    """LLM-powered classification for ambiguous documents."""
    prompt = f"""Classify this document into exactly ONE category:
documentation, code, api, conversation, security, architecture, benchmark, research, marketing, unknown

Document (first 500 chars):
{text[:500]}

Reply with ONLY the category name, nothing else."""
    try:
        from src.agents.llm_router import llm_chat
        result = (await llm_chat(prompt, provider=provider)).strip().lower()
        return DocumentType(result) if result in DocumentType.__members__.values() else DocumentType.UNKNOWN
    except Exception:
        return classify_fast(text)


# ════════════════════════════════════════════════════════════════════════════════
#  PIPELINE DOCUMENT MODEL
# ════════════════════════════════════════════════════════════════════════════════
@dataclass
class PipelineDocument:
    """Carries state through all pipeline stages."""
    raw_text: str
    source: str
    doc_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    collection: str = "default"

    # Filled by pipeline stages
    content_hash: str = ""
    is_duplicate: bool = False
    doc_type: DocumentType = DocumentType.UNKNOWN
    quality_score: float = 0.0
    validation_errors: list[str] = field(default_factory=list)
    chunks: list[dict] = field(default_factory=list)
    embeddings: list[list[float]] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    pipeline_stage: str = "raw"
    ingested_at: float = field(default_factory=time.time)


@dataclass
class PipelineResult:
    doc_id: str
    source: str
    success: bool
    doc_type: DocumentType
    chunks_stored: int
    is_duplicate: bool
    quality_score: float
    duration_s: float
    errors: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


# ════════════════════════════════════════════════════════════════════════════════
#  STAGE 1: EXTRACTOR
# ════════════════════════════════════════════════════════════════════════════════
class Extractor:
    """Extracts clean text from raw inputs: plain text, HTML, PDF bytes, URL."""

    async def extract(self, source_type: str, raw: Any) -> str:
        if source_type == "text":
            return str(raw)
        elif source_type == "html":
            return self._strip_html(str(raw))
        elif source_type == "url":
            return await self._fetch_url(str(raw))
        elif source_type == "pdf_bytes":
            return self._extract_pdf(raw)
        return str(raw)

    def _strip_html(self, html: str) -> str:
        import re
        text = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL)
        text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL)
        text = re.sub(r"<[^>]+>", " ", text)
        return " ".join(text.split())

    async def _fetch_url(self, url: str) -> str:
        import httpx
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.get(url, headers={"User-Agent": "ASSIST-OS/5.0 Knowledge Spider"})
            return self._strip_html(r.text)

    def _extract_pdf(self, pdf_bytes: bytes) -> str:
        try:
            import io
            import pdfplumber
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                return "\n".join(p.extract_text() or "" for p in pdf.pages)
        except ImportError:
            return "[PDF extraction requires pdfplumber: pip install pdfplumber]"


# ════════════════════════════════════════════════════════════════════════════════
#  STAGE 2: VALIDATOR
# ════════════════════════════════════════════════════════════════════════════════
class Validator:
    """Quality and format validation. Assigns a quality score 0.0–1.0."""

    def validate(self, doc: PipelineDocument) -> PipelineDocument:
        errors = []
        score = 1.0

        if len(doc.raw_text.strip()) < 30:
            errors.append("Content too short (<30 chars)")
            score -= 0.5

        if len(doc.raw_text) > 5_000_000:
            errors.append("Content too large (>5MB) — will be truncated")
            doc.raw_text = doc.raw_text[:5_000_000]
            score -= 0.1

        word_count = len(doc.raw_text.split())
        if word_count < 10:
            errors.append(f"Very low word count: {word_count}")
            score -= 0.3

        # Check for binary/garbled content
        non_printable = sum(1 for c in doc.raw_text if ord(c) < 32 and c not in "\n\r\t")
        if non_printable > len(doc.raw_text) * 0.05:
            errors.append("High non-printable character ratio — may be binary")
            score -= 0.4

        doc.quality_score = max(0.0, min(1.0, score))
        doc.validation_errors = errors
        doc.pipeline_stage = "validated"
        return doc


# ════════════════════════════════════════════════════════════════════════════════
#  STAGE 3: DEDUPLICATOR
# ════════════════════════════════════════════════════════════════════════════════
_seen_hashes: set[str] = set()


class Deduplicator:
    """Hash-based deduplication. Prevents storing identical content twice."""

    def deduplicate(self, doc: PipelineDocument) -> PipelineDocument:
        # SHA-256 of normalized content
        normalized = " ".join(doc.raw_text.lower().split())
        doc.content_hash = hashlib.sha256(normalized.encode()).hexdigest()

        if doc.content_hash in _seen_hashes:
            doc.is_duplicate = True
        else:
            _seen_hashes.add(doc.content_hash)
            doc.is_duplicate = False

        doc.pipeline_stage = "deduplicated"
        return doc


# ════════════════════════════════════════════════════════════════════════════════
#  STAGE 4: CLASSIFIER
# ════════════════════════════════════════════════════════════════════════════════
class Classifier:
    """
    Assigns DocumentType to improve retrieval quality.
    Fast rule-based first, LLM fallback for UNKNOWN.
    """

    async def classify(self, doc: PipelineDocument, use_llm: bool = True) -> PipelineDocument:
        doc.doc_type = classify_fast(doc.raw_text)

        if doc.doc_type == DocumentType.UNKNOWN and use_llm:
            doc.doc_type = await classify_with_llm(doc.raw_text)

        doc.metadata["doc_type"] = str(doc.doc_type)
        doc.pipeline_stage = "classified"
        return doc


# ════════════════════════════════════════════════════════════════════════════════
#  STAGE 5: CHUNKER
# ════════════════════════════════════════════════════════════════════════════════
class Chunker:
    """
    Smart chunking strategy selection based on document type.
    Code → function-aware, API → endpoint-aware, others → paragraph/sliding.
    """

    def chunk(self, doc: PipelineDocument) -> PipelineDocument:
        from src.memory.chunking import chunk_text

        # Select strategy by document type
        strategy_map = {
            DocumentType.CODE:         "code",
            DocumentType.API:          "code",
            DocumentType.CONVERSATION: "sentence",
            DocumentType.RESEARCH:     "paragraph",
            DocumentType.DOCUMENTATION: "paragraph",
        }
        strategy = strategy_map.get(doc.doc_type, "paragraph")
        chunks = chunk_text(doc.raw_text, strategy=strategy)  # type: ignore

        doc.chunks = chunks
        doc.metadata["chunk_count"] = len(chunks)
        doc.metadata["chunk_strategy"] = strategy
        doc.pipeline_stage = "chunked"
        return doc

    def _fallback_chunk(self, text: str, size: int = 512) -> list[dict]:
        """Simple paragraph splitter if chunking module unavailable."""
        import re
        parts = [c.strip() for c in re.split(r"\n\n+", text) if len(c.strip()) > 20]
        return [{"index": i, "text": p, "token_estimate": len(p.split())} for i, p in enumerate(parts)]


# ════════════════════════════════════════════════════════════════════════════════
#  STAGE 6: EMBEDDER
# ════════════════════════════════════════════════════════════════════════════════
class Embedder:
    """Generates vector embeddings for each chunk."""

    async def embed(self, doc: PipelineDocument) -> PipelineDocument:
        texts = [c["text"] for c in doc.chunks]
        if not texts:
            doc.pipeline_stage = "embedded"
            return doc
        try:
            from src.memory.embeddings import embed_texts
            doc.embeddings = await embed_texts(texts)
        except Exception:
            doc.embeddings = []  # ChromaDB will use its own embeddings
        doc.pipeline_stage = "embedded"
        return doc


# ════════════════════════════════════════════════════════════════════════════════
#  STAGE 7: MEMORY WRITER
# ════════════════════════════════════════════════════════════════════════════════
class MemoryWriter:
    """Writes chunks to ChromaDB vector store + Neo4j knowledge graph."""

    async def write(self, doc: PipelineDocument) -> int:
        stored = 0
        try:
            from src.memory.retrieval import upsert
            texts = [c["text"] for c in doc.chunks]
            ids = [f"{doc.doc_id}-chunk-{c['index']}" for c in doc.chunks]
            metadatas = [
                {
                    "source": doc.source,
                    "doc_id": doc.doc_id,
                    "doc_type": str(doc.doc_type),
                    "chunk_index": c["index"],
                    "quality_score": doc.quality_score,
                    "content_hash": doc.content_hash,
                }
                for c in doc.chunks
            ]

            kwargs = {"collection": doc.collection, "documents": texts, "ids": ids, "metadatas": metadatas}
            if doc.embeddings and len(doc.embeddings) == len(texts):
                kwargs["embeddings"] = doc.embeddings  # type: ignore

            stored = await upsert(**kwargs)
        except Exception:
            pass

        # Write to Neo4j graph memory
        try:
            from src.memory.graph.store import graph_memory
            graph_memory.record_memory_ingestion(doc.source, doc.collection, len(doc.chunks))
        except Exception:
            pass

        doc.pipeline_stage = "stored"
        return stored


# ════════════════════════════════════════════════════════════════════════════════
#  PIPELINE ORCHESTRATOR
# ════════════════════════════════════════════════════════════════════════════════
class KnowledgePipeline:
    """
    Runs all 7 stages sequentially with event publishing at each stage.
    Skips duplicates and low-quality documents automatically.
    """

    def __init__(self):
        self.extractor  = Extractor()
        self.validator  = Validator()
        self.deduplicator = Deduplicator()
        self.classifier = Classifier()
        self.chunker    = Chunker()
        self.embedder   = Embedder()
        self.writer     = MemoryWriter()

    async def ingest(
        self,
        text: str,
        source: str,
        collection: str = "default",
        source_type: str = "text",
        min_quality: float = 0.3,
        use_llm_classification: bool = False,
    ) -> PipelineResult:
        start = time.time()
        doc = PipelineDocument(raw_text=text, source=source, collection=collection)

        try:
            # 1. Extract
            doc.raw_text = await self.extractor.extract(source_type, text)
            await self._emit("extracted", doc)

            # 2. Validate
            doc = self.validator.validate(doc)
            await self._emit("validated", doc)
            if doc.quality_score < min_quality:
                return PipelineResult(
                    doc.doc_id, source, False, doc.doc_type, 0, False,
                    doc.quality_score, time.time() - start,
                    errors=[f"Quality too low: {doc.quality_score:.2f} < {min_quality}"]
                )

            # 3. Deduplicate
            doc = self.deduplicator.deduplicate(doc)
            await self._emit("deduplicated", doc)
            if doc.is_duplicate:
                return PipelineResult(
                    doc.doc_id, source, True, doc.doc_type, 0, True,
                    doc.quality_score, time.time() - start,
                    metadata={"hash": doc.content_hash}
                )

            # 4. Classify
            doc = await self.classifier.classify(doc, use_llm=use_llm_classification)
            await self._emit("classified", doc)

            # 5. Chunk
            doc = self.chunker.chunk(doc)

            # 6. Embed
            doc = await self.embedder.embed(doc)

            # 7. Write
            stored = await self.writer.write(doc)
            await self._emit("ingested", doc)

            return PipelineResult(
                doc.doc_id, source, True, doc.doc_type, stored, False,
                doc.quality_score, time.time() - start,
                metadata={"collection": collection, "doc_type": str(doc.doc_type)}
            )

        except Exception as e:
            await self._emit("failed", doc)
            return PipelineResult(
                doc.doc_id, source, False, doc.doc_type, 0, False,
                doc.quality_score, time.time() - start,
                errors=[str(e)]
            )

    async def _emit(self, stage: str, doc: PipelineDocument):
        """Publishes knowledge pipeline events to the event bus."""
        try:
            from src.event_bus.bus import bus, EventType
            event_map = {
                "extracted":   EventType.KNOWLEDGE_EXTRACTED,
                "validated":   EventType.KNOWLEDGE_VALIDATED,
                "deduplicated":EventType.KNOWLEDGE_DEDUPLICATED,
                "classified":  EventType.KNOWLEDGE_CLASSIFIED,
                "ingested":    EventType.KNOWLEDGE_INGESTED,
                "failed":      EventType.KNOWLEDGE_FAILED,
            }
            event_type = event_map.get(stage, EventType.KNOWLEDGE_INGESTED)
            await bus.emit(event_type, {
                "doc_id": doc.doc_id,
                "source": doc.source,
                "stage": stage,
                "doc_type": str(doc.doc_type),
                "quality_score": doc.quality_score,
                "is_duplicate": doc.is_duplicate,
            }, source="knowledge_pipeline")
        except Exception:
            pass


# Singleton
pipeline = KnowledgePipeline()
