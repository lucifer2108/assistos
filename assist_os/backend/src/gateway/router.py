"""
ASSIST OS — 20+ API Integration Gateway (v4.0)
All third-party API keys sourced from settings — never exposed to frontend.
"""
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from src.core.config import settings

router = APIRouter(prefix="/gateway", tags=["API Gateway"])

async def _get(url, headers={}, params={}):
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.get(url, headers=headers, params=params)
        r.raise_for_status(); return r.json()

async def _post(url, headers={}, json={}):
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(url, headers=headers, json=json)
        r.raise_for_status(); return r.json()

@router.get("/serp/search")
async def serp_search(q: str, location: str = "United States"):
    if not settings.SERPAPI_KEY: raise HTTPException(400, "SERPAPI_KEY not configured")
    return await _get("https://serpapi.com/search", params={"q": q, "location": location, "api_key": settings.SERPAPI_KEY})

@router.get("/crypto/price")
async def crypto_price(ids: str = "bitcoin,ethereum", vs_currencies: str = "usd"):
    if settings.COINGECKO_PRO_KEY:
        return await _get("https://pro-api.coingecko.com/api/v3/simple/price", headers={"x-cg-pro-api-key": settings.COINGECKO_PRO_KEY}, params={"ids": ids, "vs_currencies": vs_currencies})
    return await _get("https://api.coingecko.com/api/v3/simple/price", headers={"x-cg-demo-api-key": settings.COINGECKO_DEMO_KEY}, params={"ids": ids, "vs_currencies": vs_currencies})

@router.get("/forex/latest")
async def forex_latest():
    if not settings.OPEN_EXCHANGE_APP_ID: raise HTTPException(400, "OPEN_EXCHANGE_APP_ID not configured")
    return await _get("https://openexchangerates.org/api/latest.json", params={"app_id": settings.OPEN_EXCHANGE_APP_ID})

@router.get("/validate/email")
async def validate_email(email: str):
    if not settings.ABSTRACT_EMAIL_KEY: raise HTTPException(400, "ABSTRACT_EMAIL_KEY not configured")
    return await _get("https://emailvalidation.abstractapi.com/v1/", params={"api_key": settings.ABSTRACT_EMAIL_KEY, "email": email})

@router.get("/validate/phone")
async def validate_phone(phone: str):
    if not settings.ABSTRACT_PHONE_KEY: raise HTTPException(400, "ABSTRACT_PHONE_KEY not configured")
    return await _get("https://phonevalidation.abstractapi.com/v1/", params={"api_key": settings.ABSTRACT_PHONE_KEY, "phone": phone})

@router.get("/validate/ip")
async def geolocate_ip(ip_address: str = ""):
    if not settings.ABSTRACT_IP_KEY: raise HTTPException(400, "ABSTRACT_IP_KEY not configured")
    params = {"api_key": settings.ABSTRACT_IP_KEY}
    if ip_address: params["ip_address"] = ip_address
    return await _get("https://ipgeolocation.abstractapi.com/v1/", params=params)

class TranscribeRequest(BaseModel):
    audio_url: str; sentiment_analysis: bool = False; summarization: bool = False

@router.post("/audio/transcribe")
async def transcribe_audio(req: TranscribeRequest):
    if not settings.ASSEMBLYAI_API_KEY: raise HTTPException(400, "ASSEMBLYAI_API_KEY not configured")
    payload = {"audio_url": req.audio_url, "sentiment_analysis": req.sentiment_analysis}
    if req.summarization: payload.update({"summarization": True, "summary_model": "informative", "summary_type": "bullets"})
    return await _post("https://api.assemblyai.com/v2/transcript", headers={"authorization": settings.ASSEMBLYAI_API_KEY}, json=payload)

@router.get("/images/search")
async def search_images(query: str, per_page: int = 10):
    if not settings.UNSPLASH_ACCESS_KEY: raise HTTPException(400, "UNSPLASH_ACCESS_KEY not configured")
    return await _get("https://api.unsplash.com/search/photos", headers={"Authorization": f"Client-ID {settings.UNSPLASH_ACCESS_KEY}"}, params={"query": query, "per_page": per_page})

class SlackMessage(BaseModel):
    channel: str; text: str

@router.post("/notify/slack")
async def slack_notify(msg: SlackMessage):
    if not settings.SLACK_BOT_TOKEN: raise HTTPException(400, "SLACK_BOT_TOKEN not configured")
    return await _post("https://slack.com/api/chat.postMessage", headers={"Authorization": f"Bearer {settings.SLACK_BOT_TOKEN}"}, json={"channel": msg.channel, "text": msg.text})

@router.get("/discovery/apis")
async def list_all_apis():
    return await _get("https://api.apis.guru/v2/list.json")

@router.get("/status")
async def gateway_status():
    keys = {
        "serpapi": bool(settings.SERPAPI_KEY), "coingecko": bool(settings.COINGECKO_DEMO_KEY or settings.COINGECKO_PRO_KEY),
        "open_exchange": bool(settings.OPEN_EXCHANGE_APP_ID), "assemblyai": bool(settings.ASSEMBLYAI_API_KEY),
        "unsplash": bool(settings.UNSPLASH_ACCESS_KEY), "abstract_email": bool(settings.ABSTRACT_EMAIL_KEY),
        "abstract_phone": bool(settings.ABSTRACT_PHONE_KEY), "abstract_ip": bool(settings.ABSTRACT_IP_KEY),
        "slack": bool(settings.SLACK_BOT_TOKEN), "mailchimp": bool(settings.MAILCHIMP_API_KEY),
    }
    configured = sum(keys.values())
    return {"configured_apis": configured, "total_apis": len(keys), "status": keys}
