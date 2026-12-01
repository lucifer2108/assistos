import json
from typing import Any

def check_regression(current_report: dict[str, Any], baseline_path: str = "evals/baselines/main.json") -> dict[str, Any]:
    with open(baseline_path, "r", encoding="utf-8") as f:
        baseline = json.load(f)

    struct_ok = current_report["structural_pass_rate"] >= baseline["structural_pass_rate"]
    sem_delta = baseline["semantic_mean_score"] - current_report["semantic_mean_score"]
    sem_ok = sem_delta <= 0.5
    passed = struct_ok and sem_ok
    return {
        "passed": passed,
        "structural_ok": struct_ok,
        "semantic_ok": sem_ok,
        "semantic_drop": round(sem_delta, 3),
        "baseline": baseline,
        "current": {
            "structural_pass_rate": current_report["structural_pass_rate"],
            "semantic_mean_score": current_report["semantic_mean_score"],
        },
    }
