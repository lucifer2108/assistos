from enum import Enum
from typing import Any

class Stage(str, Enum):
    CLARITY = "clarity"
    INTENT = "intent"
    PREVIEW = "preview"
    CONFIRMATION = "confirmation"

ORDER = [Stage.CLARITY, Stage.INTENT, Stage.PREVIEW, Stage.CONFIRMATION]

def next_stage(current: Stage | None) -> Stage:
    if current is None:
        return Stage.CLARITY
    idx = ORDER.index(current)
    if idx + 1 >= len(ORDER):
        raise ValueError("pipeline already complete")
    return ORDER[idx + 1]

def validate_transition(current: Stage | None, requested: Stage) -> None:
    expected = next_stage(current)
    if requested != expected:
        raise ValueError(f"out-of-order transition: expected {expected}, got {requested}")

def summarize(stage: Stage, payload: dict[str, Any]) -> dict[str, Any]:
    return {"stage": stage.value, "ok": True, "payload": payload}
