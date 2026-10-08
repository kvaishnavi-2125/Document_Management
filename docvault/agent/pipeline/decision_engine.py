from __future__ import annotations

from docvault.agent.core.config import get_thresholds


def decide(confidence: float) -> dict[str, str | float]:
    thresholds = get_thresholds()
    green = float(thresholds.get("green", 0.9))
    yellow = float(thresholds.get("yellow", 0.6))
    if confidence >= green:
        return {"confidence": confidence, "decision": "GREEN", "reason": "Strong document type and field validation"}
    if confidence >= yellow:
        return {"confidence": confidence, "decision": "YELLOW", "reason": "Usable evidence but review is recommended"}
    return {"confidence": confidence, "decision": "RED", "reason": "Low confidence or missing required evidence"}
