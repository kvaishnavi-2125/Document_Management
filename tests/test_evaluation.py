from __future__ import annotations

import pytest

from docvault.agent.pipeline.evaluation import run_labeled_evaluation


def test_labeled_evaluation_reports_ablation_and_auto_file_errors():
    report = run_labeled_evaluation(
        [
            {
                "id": "invoice-as-passport",
                "expected": "passport",
                "text": (
                    "Tax Invoice Vendor: Sample Stationers Invoice No: INV-1 "
                    "Date: 01/01/2025 Total Amount: Rs. 1450 GST bill to"
                ),
            }
        ],
        dataset_name="private-labeled-set",
    )

    assert report["dataset"] == "private-labeled-set"
    assert report["sample_count"] == 1
    assert set(report["ablation"]) == {"rules_only", "rules_plus_size", "all_features"}
    all_features = report["ablation"]["all_features"]
    assert all_features["predictions"][0]["predicted"] == "invoice"
    assert all_features["auto_filed_count"] == 1
    assert all_features["auto_filed_error_rate"] == 1.0


def test_labeled_evaluation_measures_the_size_ablation():
    report = run_labeled_evaluation(
        [
            {
                "expected": "ssc_marksheet",
                "text": "SSC Secondary School Certificate Marksheet",
                "size_class": "A4",
            }
        ]
    )

    assert (
        report["ablation"]["rules_plus_size"]["predictions"][0]["confidence"]
        > report["ablation"]["rules_only"]["predictions"][0]["confidence"]
    )


def test_labeled_evaluation_rejects_empty_or_unlabeled_datasets():
    with pytest.raises(ValueError, match="at least one record"):
        run_labeled_evaluation([])
    with pytest.raises(ValueError, match="expected category"):
        run_labeled_evaluation([{"text": "sample"}])
