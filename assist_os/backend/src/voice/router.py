"""
ASSIST OS — Voice OS Router (v4.0 — Stream F)
Pipeline: Wake Word → STT → Reasoning → Action → TTS Response
Target: Sub-second response on local hardware.

Technologies:
  - STT: AssemblyAI (cloud) or Whisper (local, private)
  - TTS: ElevenLabs (cloud) or pyttsx3 (local)
  - Realtime: WebSocket streaming for sub-300ms latency
"""
import asyncio
import base64
import httpx
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from pydantic import BaseModel
from src.core.config import settings

router = APIRouter(prefix="/voice", tags=["Voice OS"])


# ── STT: AssemblyAI transcription ────────────────────────────────────────────
class TranscribeRequest(BaseModel):
    audio_url: str
    sentiment_analysis: bool = False
    summarization: bool = False


@router.post("/transcribe")
async def transcribe_audio(req: TranscribeRequest):
    """
    Async STT via AssemblyAI Universal-3 Pro model.
    Returns transcript_id — poll /voice/transcript/{id} for result.
    Free tier: $50 credits ≈ 185 hours.
    """
    if not settings.ASSEMBLYAI_API_KEY:
        raise HTTPException(400, "ASSEMBLYAI_API_KEY not configured")
    payload: dict = {"audio_url": req.audio_url, "sentiment_analysis": req.sentiment_analysis}
    if req.summarization:
        payload.update({"summarization": True, "summary_model": "informative", "summary_type": "bullets"})
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            "https://api.assemblyai.com/v2/transcript",
            headers={"authorization": settings.ASSEMBLYAI_API_KEY},
            json=payload,
        )
        r.raise_for_status()
        return r.json()


@router.get("/transcript/{transcript_id}")
async def get_transcript(transcript_id: str):
    """Poll AssemblyAI for transcript completion (status: queued|processing|completed|error)."""
    if not settings.ASSEMBLYAI_API_KEY:
        raise HTTPException(400, "ASSEMBLYAI_API_KEY not configured")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(
            f"https://api.assemblyai.com/v2/transcript/{transcript_id}",
            headers={"authorization": settings.ASSEMBLYAI_API_KEY},
        )
        r.raise_for_status()
        return r.json()


# ── TTS: ElevenLabs synthesis ─────────────────────────────────────────────────
class TTSRequest(BaseModel):
    text: str
    voice_id: str = ""
    model_id: str = "eleven_turbo_v2"
    stability: float = 0.5
    similarity_boost: float = 0.75


@router.post("/synthesize")
async def synthesize_speech(req: TTSRequest):
    """
    TTS via ElevenLabs Turbo v2 (lowest latency model).
    Returns base64-encoded MP3 audio.
    """
    if not settings.ELEVENLABS_API_KEY:
        raise HTTPException(400, "ELEVENLABS_API_KEY not configured")
    voice_id = req.voice_id or settings.ELEVENLABS_VOICE_ID
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
            headers={
                "xi-api-key": settings.ELEVENLABS_API_KEY,
                "Content-Type": "application/json",
            },
            json={
                "text": req.text,
                "model_id": req.model_id,
                "voice_settings": {
                    "stability": req.stability,
                    "similarity_boost": req.similarity_boost,
                },
            },
        )
        r.raise_for_status()
        audio_b64 = base64.b64encode(r.content).decode()
        return {"audio_base64": audio_b64, "content_type": "audio/mpeg", "voice_id": voice_id}


# ── Full Voice Pipeline: STT → LLM → TTS ────────────────────────────────────
class VoicePipelineRequest(BaseModel):
    audio_url: str
    provider: str = "auto"
    voice_id: str = ""


@router.post("/pipeline")
async def voice_pipeline(req: VoicePipelineRequest):
    """
    Full voice agent loop:
    1. Transcribe audio (AssemblyAI)
    2. Route to LLM (kernel model router)
    3. Synthesize response (ElevenLabs)
    Target: < 1 second end-to-end on cloud.
    """
    # Step 1: Transcribe
    if not settings.ASSEMBLYAI_API_KEY:
        raise HTTPException(400, "ASSEMBLYAI_API_KEY not configured")

    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(
            "https://api.assemblyai.com/v2/transcript",
            headers={"authorization": settings.ASSEMBLYAI_API_KEY},
            json={"audio_url": req.audio_url},
        )
        r.raise_for_status()
        job = r.json()
        transcript_id = job["id"]

        # Poll for completion
        for _ in range(30):
            await asyncio.sleep(2)
            poll = await client.get(
                f"https://api.assemblyai.com/v2/transcript/{transcript_id}",
                headers={"authorization": settings.ASSEMBLYAI_API_KEY},
            )
            poll.raise_for_status()
            result = poll.json()
            if result["status"] == "completed":
                transcript = result["text"]
                break
            elif result["status"] == "error":
                raise HTTPException(500, f"Transcription error: {result.get('error')}")
        else:
            raise HTTPException(504, "Transcription timed out")

    # Step 2: LLM reasoning
    from src.models.router import route
    llm_result = await route(
        transcript,
        system="You are ASSIST OS, a voice-first AI operating system. Respond concisely and naturally for voice output.",
        provider=req.provider,
    )
    response_text = llm_result.get("response", "I could not generate a response.")

    # Step 3: TTS (if configured)
    audio_b64 = None
    if settings.ELEVENLABS_API_KEY:
        tts = TTSRequest(text=response_text, voice_id=req.voice_id)
        tts_result = await synthesize_speech(tts)
        audio_b64 = tts_result["audio_base64"]

    return {
        "transcript": transcript,
        "response_text": response_text,
        "audio_base64": audio_b64,
        "pipeline": "assemblyai→llm→elevenlabs",
    }


@router.get("/status")
async def voice_status():
    return {
        "stt": {"assemblyai": bool(settings.ASSEMBLYAI_API_KEY), "whisper_model": settings.WHISPER_MODEL},
        "tts": {"elevenlabs": bool(settings.ELEVENLABS_API_KEY), "voice_id": settings.ELEVENLABS_VOICE_ID},
        "pipeline": "ready" if (settings.ASSEMBLYAI_API_KEY) else "partial",
    }
