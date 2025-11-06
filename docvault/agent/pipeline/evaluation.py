from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable

from docvault.agent.core.config import get_doc_types, get_thresholds

from .classifier import classify
from .decision_engine import decide
from .extractor import extract_fields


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


def run_labeled_evaluation(
    records: Iterable[dict[str, Any]],
    dataset_name: str = "user_labeled_dataset",
) -> dict[str, Any]:
    rows = list(records)
    if not rows:
        raise ValueError("The labeled dataset must contain at least one record")

    modes = {
        "rules_only": {"include_fields": False, "include_size": False},
        "rules_plus_size": {"include_fields": False, "include_size": True},
        "all_features": {"include_fields": True, "include_size": True},
    }
    metrics: dict[str, dict[str, Any]] = {
        mode: {
            "correct": 0,
            "auto_filed_count": 0,
            "auto_filed_error_count": 0,
            "predictions": [],
        }
        for mode in modes
    }
    for index, record in enumerate(rows, start=1):
        text = str(record.get("text") or "")
        expected = str(record.get("expected") or "").strip()
        if not expected:
            raise ValueError(f"Record {index} is missing its expected category")
        size_class = str(record.get("size_class") or "").strip()
        size_info = {"size_class": size_class} if size_class else None

        for mode, features in modes.items():
            fields = None
            if features["include_fields"]:
                initial_fields = extract_fields("other", text)
                first_pass = classify(
                    text,
                    initial_fields,
                    size_info,
                    include_fields=True,
                    include_size=features["include_size"],
                )
                rules = get_doc_types().get(first_pass.document_type, {})
                fields = extract_fields(
                    first_pass.document_type,
                    text,
                    rules.get("expected_fields", []),
                )
            result = classify(
                text,
                fields,
                size_info,
                include_fields=features["include_fields"],
                include_size=features["include_size"],
            )
            correct = result.document_type == expected
            status = decide(result.confidence)["decision"]
            auto_filed = status == "GREEN" or (
                status == "YELLOW" and not bool(get_thresholds().get("review_yellow", True))
            )
            mode_metrics = metrics[mode]
            mode_metrics["correct"] += int(correct)
            if auto_filed:
                mode_metrics["auto_filed_count"] += 1
                mode_metrics["auto_filed_error_count"] += int(not correct)
            mode_metrics["predictions"].append(
                {
                    "record": record.get("id", index),
                    "expected": expected,
                    "predicted": result.document_type,
                    "confidence": result.confidence,
                    "decision": status,
                    "auto_filed": auto_filed,
                    "correct": correct,
                }
            )

    results = {}
    for mode, mode_metrics in metrics.items():
        auto_filed_count = mode_metrics["auto_filed_count"]
        results[mode] = {
            "accuracy": mode_metrics["correct"] / len(rows),
            "auto_filed_count": auto_filed_count,
            "auto_filed_error_count": mode_metrics["auto_filed_error_count"],
            "auto_filed_error_rate": (
                mode_metrics["auto_filed_error_count"] / auto_filed_count
                if auto_filed_count
                else None
            ),
            "predictions": mode_metrics["predictions"],
        }
    return {
        "dataset": dataset_name,
        "sample_count": len(rows),
        "ablation": results,
    }
