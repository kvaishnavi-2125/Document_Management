"""
DocVault Synthetic Dataset Import & Demo Utility
Easily imports generated synthetic documents into DocVault for testing, demonstrations,
and Capstone viva evaluation.

Usage:
    python scripts/import_synthetic_dataset.py --list
    python scripts/import_synthetic_dataset.py --persona "Vikram Joshi"
    python scripts/import_synthetic_dataset.py --group professionals
    python scripts/import_synthetic_dataset.py --all
    python scripts/import_synthetic_dataset.py --all --process
"""

from __future__ import annotations

import argparse
import csv
import shutil
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from docvault.agent.pipeline.processor import process_document
DATASET_DIR = ROOT_DIR / "data" / "synthetic_dataset"
MANIFEST_FILE = DATASET_DIR / "dataset_manifest.csv"
INBOX_DIR = ROOT_DIR / "data" / "inbox"


def load_manifest() -> list[dict[str, str]]:
    if not MANIFEST_FILE.exists():
        print(f"Error: Manifest not found at {MANIFEST_FILE}.")
        print("Run `python scripts/generate_synthetic_dataset.py` first.")
        return []
    with open(MANIFEST_FILE, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def list_dataset(rows: list[dict[str, str]]) -> None:
    print(f"\n{'='*70}")
    print(f" DocVault Synthetic Dataset ({len(rows)} Documents across 8 Personas)")
    print(f"{'='*70}")

    groups: dict[str, list[dict[str, str]]] = {}
    for r in rows:
        groups.setdefault(r["group"], []).append(r)

    for group_name, items in groups.items():
        print(f"\n[Category: {group_name}] ({len(items)} docs)")
        personas: dict[str, list[dict[str, str]]] = {}
        for item in items:
            personas.setdefault(item["persona"], []).append(item)
        for p_name, p_docs in personas.items():
            age = p_docs[0].get("age", "")
            print(f"  * {p_name} (Age {age}):")
            for doc in p_docs:
                exp = f" [EXP: {doc['expiry']} - {doc['tier']}]" if doc.get("expiry") else ""
                print(f"      - {doc['file']} ({doc['size_class']}){exp}")
    print(f"\n{'='*70}\n")


def import_files(matched_rows: list[dict[str, str]], direct_process: bool = False, clean: bool = False) -> None:
    INBOX_DIR.mkdir(parents=True, exist_ok=True)

    if clean:
        for f in INBOX_DIR.glob("*"):
            if f.is_file():
                f.unlink()
        print("Cleared data/inbox/ directory.")

    print(f"Preparing to copy {len(matched_rows)} document(s) to {INBOX_DIR}...")
    copied_paths: list[Path] = []

    for r in matched_rows:
        src = Path(r["path"])
        if not src.exists():
            # Fallback relative search
            potential = DATASET_DIR.rglob(r["file"])
            src_list = list(potential)
            if src_list:
                src = src_list[0]
            else:
                print(f"  Warning: File {r['file']} not found. Skipping.")
                continue

        dest = INBOX_DIR / src.name
        shutil.copy2(src, dest)
        copied_paths.append(dest)
        print(f"  -> Copied: {src.name}")

    print(f"\nSuccessfully queued {len(copied_paths)} file(s) into data/inbox/.")

    if direct_process:
        print("\nDirect processing enabled: Ingesting into DocVault vault now...")
        processed_count = 0
        for p in copied_paths:
            try:
                doc_id = process_document(p)
                print(f"  [OK] Processed {p.name} -> Document ID: {doc_id}")
                processed_count += 1
            except Exception as e:
                print(f"  [ERR] Failed to process {p.name}: {e}")
        print(f"Ingestion complete: {processed_count}/{len(copied_paths)} documents ingested.")


def main() -> None:
    parser = argparse.ArgumentParser(description="DocVault Synthetic Dataset Importer")
    parser.add_argument("--list", action="store_true", help="List all personas and documents")
    parser.add_argument("--persona", type=str, help="Import documents for a specific persona (e.g. 'Vikram Joshi')")
    parser.add_argument("--group", type=str, help="Import documents by age group: minor, college, professional, senior")
    parser.add_argument("--all", action="store_true", help="Import all synthetic documents")
    parser.add_argument("--process", action="store_true", help="Process and classify documents immediately into vault")
    parser.add_argument("--clean", action="store_true", help="Clean inbox before copying")

    args = parser.parse_args()
    rows = load_manifest()
    if not rows:
        return

    if args.list or (not args.persona and not args.group and not args.all):
        list_dataset(rows)
        if not args.persona and not args.group and not args.all:
            print("Tip: Run with `--persona 'Vikram Joshi'` or `--all` to import documents.")
        return

    matched: list[dict[str, str]] = []
    if args.persona:
        q = args.persona.strip().lower()
        matched = [r for r in rows if q in r["persona"].lower()]
    elif args.group:
        q = args.group.strip().lower()
        matched = [r for r in rows if q in r["group"].lower()]
    elif args.all:
        matched = rows

    if not matched:
        print("No documents matched the specified filter criteria.")
        return

    import_files(matched, direct_process=args.process, clean=args.clean)


if __name__ == "__main__":
    main()
