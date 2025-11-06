from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docvault.agent.pipeline.evaluation import run_labeled_evaluation


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate a local labeled CSV with classifier feature ablations."
    )
    parser.add_argument("dataset", type=Path, help="CSV with expected,text and optional id,size_class columns")
    parser.add_argument("--output", type=Path, help="Optional path for the JSON report")
    args = parser.parse_args()
    with args.dataset.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required_columns = {"expected", "text"}
        if not reader.fieldnames or not required_columns.issubset(reader.fieldnames):
            parser.error("The CSV must contain expected and text columns")
        report = run_labeled_evaluation(reader, dataset_name=args.dataset.name)
    output = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(output + "\n", encoding="utf-8")
    else:
        print(output)


if __name__ == "__main__":
    main()
