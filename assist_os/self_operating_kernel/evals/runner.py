import json
from typing import Any
from app.agents import runtime
from evals.judges import structural_judge, semantic_judge

def run_eval_suite(dataset_path: str = "evals/datasets/goals.jsonl", degrade_prompt: bool = False) -> dict[str, Any]:
    cases: list[dict[str, Any]] = []
    with open(dataset_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                cases.append(json.loads(line))

    results: list[dict[str, Any]] = []
    structural_passes = 0
    semantic_scores: list[float] = []

    for c in cases:
        state = runtime.start(c["goal"])
        plan = state.get("plan", [])
        artifacts = state.get("artifacts", {})
        summary = artifacts.get("synthesis", {}).get("summary", "")
        if degrade_prompt:
            summary = "degraded empty output"
            plan = ["only_one_step"]

        s_res = structural_judge(
            plan=plan,
            artifacts=artifacts,
            min_steps=c.get("min_steps", 3),
            must_use_ryaag=c.get("must_use_ryaag", True),
        )
        if s_res["passed"]:
            structural_passes += 1
        sem = semantic_judge(c["goal"], summary)
        semantic_scores.append(sem)
        results.append({
            "id": c["id"],
            "structural": s_res,
            "semantic_score": sem,
        })

    total = max(len(cases), 1)
    return {
        "total_cases": len(cases),
        "structural_pass_rate": structural_passes / total,
        "semantic_mean_score": sum(semantic_scores) / total,
        "results": results,
    }
