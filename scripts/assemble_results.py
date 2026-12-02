#!/usr/bin/env python3
"""Assemble validated PDF-verification checkpoints into pipeline result files."""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER_PATH = ROOT / ".agents/skills/verify-pdf-affiliations/scripts/check_checkpoints.py"


def _load_checker():
    spec = importlib.util.spec_from_file_location("pdf_checkpoint_checker", CHECKER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def assemble_edition(
    venue: str,
    year: int,
    stage_root: str | Path = ".tmp/ml-harvest-600",
    attempt: str = "attempt1",
    ai_temp_root: str | Path = "ai_temp/pdf-affiliation-verification",
) -> tuple[int, int, int]:
    checker = _load_checker()
    stage_path = Path(stage_root)
    results_dir = stage_path / venue / str(year) / "pdf-verify" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    batches_dir = stage_path / venue / str(year) / "pdf-verify" / "batches"
    batch_files = sorted(batches_dir.glob("batch-*.json"))
    temp_root = Path(ai_temp_root)

    assembled_count = 0
    invalid_count = 0
    for bf in batch_files:
        parts = bf.name.split("-")
        if len(parts) < 2:
            print(f"Skipping malformed batch filename: {bf.name}", file=sys.stderr)
            invalid_count += 1
            continue
        batch_num_str = parts[1]
        attempt_dirs = sorted(temp_root.glob(f"{venue}-{year}-b{batch_num_str}-*-{attempt}"))
        if not attempt_dirs:
            continue
        if len(attempt_dirs) > 1:
            print(
                f"Ambiguous attempt dirs for {bf.name}: {[str(d) for d in attempt_dirs]}",
                file=sys.stderr,
            )
            invalid_count += 1
            continue
        attempt_dir = attempt_dirs[0]

        try:
            summary = checker.check_checkpoints(attempt_dir)
            run_meta = json.loads((attempt_dir / "run.json").read_text(encoding="utf8"))
        except (OSError, ValueError, KeyError) as exc:
            print(f"Invalid checkpoints for {bf.name} in {attempt_dir}: {exc}", file=sys.stderr)
            invalid_count += 1
            continue

        if summary["state"] != "done":
            print(
                f"Skipping {bf.name}: {summary['papers_saved']}/{summary['papers_expected']} valid checkpoints",
                file=sys.stderr,
            )
            invalid_count += 1
            continue

        model_name = run_meta.get("model")
        if not isinstance(model_name, str) or not model_name.strip():
            print(f"Skipping {bf.name}: run.json missing model", file=sys.stderr)
            invalid_count += 1
            continue

        results = []
        for position in range(1, summary["papers_expected"] + 1):
            pdata = json.loads((attempt_dir / f"paper-{position:04d}.json").read_text(encoding="utf8"))
            results.append(pdata["result"])

        out_file = results_dir / bf.name
        out_data = {
            "batch": bf.name,
            "model": model_name,
            "via": "subagent:pdf-affiliation-verifier",
            "results": results,
        }
        out_file.write_text(json.dumps(out_data, indent=2) + "\n", encoding="utf8")
        assembled_count += 1
        print(f"Assembled {bf.name} ({len(results)} papers, model={model_name})")

    print(
        f"Finished assembling {venue} {year}: {assembled_count}/{len(batch_files)} batches ready"
        f" ({invalid_count} invalid/incomplete)"
    )
    return assembled_count, len(batch_files), invalid_count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("venue", help="ML venue key (e.g. iclr, icml, neurips)")
    parser.add_argument("year", type=int, help="Edition year")
    parser.add_argument("--stage-root", default=".tmp/ml-harvest-600", help="Staging root directory")
    parser.add_argument("--attempt", default="attempt1", help="Attempt suffix to assemble")
    parser.add_argument(
        "--ai-temp-root",
        default="ai_temp/pdf-affiliation-verification",
        help="Root directory holding draft run directories",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero unless all batches in the edition are assembled cleanly",
    )
    args = parser.parse_args()

    assembled, total, invalid = assemble_edition(
        args.venue,
        args.year,
        stage_root=args.stage_root,
        attempt=args.attempt,
        ai_temp_root=args.ai_temp_root,
    )
    if invalid > 0 or (args.strict and assembled < total):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
