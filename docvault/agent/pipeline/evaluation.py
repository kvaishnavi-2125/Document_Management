from __future__ import annotations

from collections import defaultdict
from typing import Any

from .classifier import classify


SYNTHETIC_CASES = (
    {
        "name": "synthetic_aadhaar",
        "expected": "aadhaar",
        "text": "SYNTHETIC TEST FIXTURE Aadhaar UIDAI Unique Identification Government of India",
    },
    {
        "name": "synthetic_passport",
        "expected": "passport",
        "text": "SYNTHETIC TEST FIXTURE passport Republic of India nationality place of birth",
    },
    {
        "name": "synthetic_invoice",
        "expected": "invoice",
        "text": "SYNTHETIC TEST FIXTURE invoice tax invoice bill to total amount GST",
    },
    {
        "name": "synthetic_unknown",
        "expected": "other",
        "text": "SYNTHETIC TEST FIXTURE unclassified text with no identifying document keywords",
    },
)


def run_synthetic_evaluation() -> dict[str, Any]:
    per_class: dict[str, dict[str, int]] = defaultdict(
        lambda: {"support": 0, "correct": 0, "false_positive": 0}
    )
    confusion: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    predictions = []
    correct_total = 0
    for case in SYNTHETIC_CASES:
        result = classify(case["text"])
        expected = case["expected"]
        predicted = result.document_type
        correct = predicted == expected
        per_class[expected]["support"] += 1
        per_class[expected]["correct"] += int(correct)
        confusion[expected][predicted] += 1
        if not correct:
            per_class[predicted]["false_positive"] += 1
        correct_total += int(correct)
        predictions.append(
            {
                "case": case["name"],
                "expected": expected,
                "predicted": predicted,
                "confidence": result.confidence,
                "passed": correct,
            }
        )
    return {
        "dataset": "synthetic_builtin_v1",
        "sample_count": len(SYNTHETIC_CASES),
        "accuracy": correct_total / len(SYNTHETIC_CASES),
        "per_class": {
            label: {
                **metrics,
                "recall": metrics["correct"] / metrics["support"] if metrics["support"] else 0.0,
                "precision": (
                    metrics["correct"] / (metrics["correct"] + metrics["false_positive"])
                    if metrics["correct"] + metrics["false_positive"]
                    else 0.0
                ),
            }
            for label, metrics in sorted(per_class.items())
        },
        "confusion_matrix": {
            expected: {
                predicted: confusion[expected][predicted]
                for predicted in sorted(per_class)
            }
            for expected in sorted(per_class)
        },
        "predictions": predictions,
    }
