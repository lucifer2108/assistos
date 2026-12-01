import os
from typing import Any
import yaml
from app.core.config import settings

DEFAULT_MODEL_CONFIG: dict[str, Any] = {
    "tier": "M",
    "coding": {"primary": "qwen2.5-coder:7b", "fallback": "qwen2.5-coder:1.5b"},
    "chat": {"primary": "llama3.1:8b", "fallback": "gemma4:12b"},
    "reasoning": {"primary": "deepseek-r1:8b", "fallback": "qwen3.6:27b"},
    "embeddings": {"model": "nomic-embed-text"},
    "cloud_fallbacks": {
        "coding": "glm-4.7:cloud",
        "long_context": "kimi-k2.6:cloud",
        "reasoning": "deepseek-v4:cloud",
    },
}

def load_model_config(path: str | None = None) -> dict[str, Any]:
    cfg_path = path or settings.MODEL_CONFIG_PATH
    if os.path.exists(cfg_path):
        with open(cfg_path, "r") as f:
            loaded = yaml.safe_load(f) or {}
            return {**DEFAULT_MODEL_CONFIG, **loaded}
    return DEFAULT_MODEL_CONFIG

def select_model(task_type: str = "coding", use_fallback: bool = False, use_cloud: bool = False) -> str:
    cfg = load_model_config()
    if use_cloud:
        cloud = cfg.get("cloud_fallbacks", {})
        return cloud.get(task_type, cloud.get("coding", "glm-4.7:cloud"))
    if task_type == "embeddings":
        return cfg.get("embeddings", {}).get("model", "nomic-embed-text")
    section = cfg.get(task_type, cfg.get("coding", {}))
    key = "fallback" if use_fallback else "primary"
    return section.get(key, "qwen2.5-coder:7b")

def list_available_models() -> list[dict[str, Any]]:
    cfg = load_model_config()
    models = [
        {"id": "assist-kernel-default", "object": "model", "owned_by": "assist-os", "role": "router"},
        {"id": cfg["coding"]["primary"], "object": "model", "owned_by": "ollama", "role": "coding-primary"},
        {"id": cfg["coding"]["fallback"], "object": "model", "owned_by": "ollama", "role": "coding-autocomplete"},
        {"id": cfg["chat"]["primary"], "object": "model", "owned_by": "ollama", "role": "chat"},
        {"id": cfg["reasoning"]["primary"], "object": "model", "owned_by": "ollama", "role": "reasoning"},
        {"id": cfg["embeddings"]["model"], "object": "model", "owned_by": "ollama", "role": "embeddings"},
    ]
    return models
