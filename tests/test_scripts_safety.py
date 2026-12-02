"""Tests for scripts/assemble_results.py and scripts/download_all_ml_papers.py."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ScriptsSafetyTests(unittest.TestCase):
    def _setup_batch(self, root: Path, model: str = "test-model", complete: bool = True):
        stage = root / "stage"
        batches = stage / "iclr" / "2025" / "pdf-verify" / "batches"
        batches.mkdir(parents=True)
        task = {"task_id": "iclr:2025:1", "title": "Paper", "image": "img.png",
                "authors": ["A", "B"], "extracted": [["Uni A"], ["Uni B"]]}
        batch_file = batches / "batch-0001-abc.json"
        raw = json.dumps({"tasks": [task]}).encode("utf8")
        batch_file.write_bytes(raw)

        ai_temp = root / "ai_temp"
        attempt = ai_temp / "iclr-2025-b0001-abc-attempt1"
        attempt.mkdir(parents=True)
        (attempt / "run.json").write_text(json.dumps({
            "batch": str(batch_file),
            "batch_sha256": hashlib.sha256(raw).hexdigest(),
            "model": model,
        }), encoding="utf8")
        if complete:
            saved = {
                "batch": batch_file.name,
                "model": model,
                "task": task,
                "result": {
                    "task_id": "iclr:2025:1",
                    "image_ok": True,
                    "notes": "",
                    "authors": [
                        {"index": 0, "name": "A", "verdict": "correct", "page_affiliations": ["Uni A"]},
                        {"index": 1, "name": "B", "verdict": "correct", "page_affiliations": ["Uni B"]},
                    ],
                },
            }
            (attempt / "paper-0001.json").write_text(json.dumps(saved), encoding="utf8")
        return stage, ai_temp

    def test_assemble_results_validates_checkpoints_and_preserves_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage, ai_temp = self._setup_batch(Path(tmp), model="custom-vision-model", complete=True)
            res = subprocess.run(
                [sys.executable, str(ROOT / "scripts/assemble_results.py"), "iclr", "2025",
                 "--stage-root", str(stage), "--ai-temp-root", str(ai_temp), "--strict"],
                capture_output=True, text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            out = json.loads((stage / "iclr/2025/pdf-verify/results/batch-0001-abc.json").read_text())
            self.assertEqual(out["model"], "custom-vision-model")
            self.assertEqual(len(out["results"]), 1)

    def test_assemble_results_rejects_incomplete_or_missing_model_checkpoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage, ai_temp = self._setup_batch(Path(tmp), model="", complete=True)
            res = subprocess.run(
                [sys.executable, str(ROOT / "scripts/assemble_results.py"), "iclr", "2025",
                 "--stage-root", str(stage), "--ai-temp-root", str(ai_temp)],
                capture_output=True, text=True,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertFalse((stage / "iclr/2025/pdf-verify/results/batch-0001-abc.json").exists())

    def test_download_all_ml_papers_start_end_year_order(self):
        import scripts.download_all_ml_papers as dl
        selected = [
            (v, y) for (v, y) in dl.EDITIONS
            if v == "icml" and y >= 2023 and y <= 2024
        ]
        self.assertEqual(selected, [("icml", 2024), ("icml", 2023)])


if __name__ == "__main__":
    unittest.main()
