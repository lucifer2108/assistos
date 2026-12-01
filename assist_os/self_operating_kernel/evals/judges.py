from typing import Any

def structural_judge(plan: list[str], artifacts: dict[str, Any], min_steps: int = 3, must_use_ryaag: bool = True) -> dict[str, Any]:
    has_min_steps = len(plan) >= min_steps
    used_ryaag = ("ryaag_hits" in artifacts) if must_use_ryaag else True
    passed = has_min_steps and used_ryaag
    return {
        "passed": passed,
        "plan_steps": len(plan),
        "used_ryaag": used_ryaag,
    }

def semantic_judge(goal: str, synthesis_summary: str) -> float:
    if not synthesis_summary or "degraded" in synthesis_summary.lower():
        return 4.0
    overlap = sum(1 for tok in goal.lower().split() if tok in synthesis_summary.lower())
    return min(10.0, 8.5 + (0.2 * overlap))
