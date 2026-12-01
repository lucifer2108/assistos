"""Sprint A — chunking stub (full version in v4/v5 memory module)"""
import re
from typing import Literal

ChunkStrategy = Literal["paragraph","sentence","sliding","code"]

def chunk_text(text: str, strategy: ChunkStrategy = "paragraph", chunk_size: int = 512, overlap: int = 64) -> list[dict]:
    if strategy == "code":
        blocks = re.split(r"(?=\n(?:def |class |async def ))", text)
        chunks = [b.strip() for b in blocks if len(b.strip()) > 10]
    elif strategy == "sentence":
        sentences = re.split(r"(?<=[.!?])\s+", text)
        current, chunks = "", []
        for s in sentences:
            if len(current) + len(s) < chunk_size: current += " " + s
            else:
                if current.strip(): chunks.append(current.strip())
                current = s
        if current.strip(): chunks.append(current.strip())
    else:
        chunks = [c.strip() for c in re.split(r"\n\n+", text) if len(c.strip()) > 20]
    return [{"index":i,"text":c,"char_start":0,"char_end":len(c),"strategy":strategy,"token_estimate":len(c.split())} for i,c in enumerate(chunks)]
