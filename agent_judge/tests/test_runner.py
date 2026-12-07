"""End-to-end smoke test for the frozen agent-judge pipeline (mock backend)."""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_video(path: Path) -> None:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 24, (320, 240))
    assert writer.isOpened()
    for index in range(48):
        frame = np.zeros((240, 320, 3), np.uint8)
        x = 20 + index * 5
        cv2.rectangle(frame, (x, 100), (x + 40, 140), (0, 0, 255), -1)
        writer.write(frame)
    writer.release()


class RunnerTest(unittest.TestCase):
    def test_mock_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            case = base / "case"
            (case / "outputs").mkdir(parents=True)
            source = case / "source.mp4"
            make_video(source)
            shutil.copyfile(source, case / "outputs" / "agent61.mp4")
            contract = {
                "schema_version": "0.1",
                "case_id": "C001",
                "source_sha256": sha(source),
                "original_annotation_sha256": sha(source),
                "source_group": "unit-test",
                "criteria": [{
                    "criterion_id": "I1",
                    "domain": "visible_physics",
                    "source_validity": "confirmed_observable",
                    "target": "The red square moves across the frame.",
                    "source_evidence_ids": ["C001_source_overview"],
                    "native_required": True,
                    "allowed_alternatives": "Any continuous motion.",
                    "anchors": {
                        "resolved": "Defect removed in inspected scope.",
                        "materially_improved": "Clearly reduced residual.",
                        "no_meaningful_change": "Comparable defect.",
                        "worse": "Larger or prolonged defect.",
                        "unassessable": "Evidence insufficient.",
                    },
                }],
                "required_event": "The red square remains visible.",
                "exposure_notes": "Unit test fixture.",
            }
            (case / "source_contract.json").write_text(json.dumps(contract, indent=2))

            job = base / "job"
            subprocess.run([
                sys.executable, str(ROOT / "prepare_job.py"),
                "--case-dir", str(case), "--case-id", "C001",
                "--window", "0.5", "1.5", "--out", str(job),
            ], check=True)
            self.assertTrue((job / "job.json").is_file())
            self.assertTrue((job / "evidence_ledger.jsonl").is_file())

            out = base / "out"
            subprocess.run([
                sys.executable, str(ROOT / "run_review.py"),
                "--job", str(job / "job.json"),
                "--config", str(ROOT / "configs/mock.json"),
                "--out", str(out),
            ], check=True)
            reviews = [json.loads(line) for line in (out / "reviews.jsonl").read_text().splitlines()]
            self.assertEqual(len(reviews), 1)
            review = reviews[0]
            self.assertEqual(review["case_id"], "C001")
            self.assertEqual(review["criteria"][0]["degree"], "unassessable")
            self.assertEqual(review["positive_task_change"]["status"], "unknown")

            subprocess.run([
                sys.executable, str(ROOT / "freeze.py"),
                "--reviews", str(out / "reviews.jsonl"),
                "--out", str(out / "decisions_frozen.json"),
            ], check=True)
            subprocess.run([
                sys.executable, str(ROOT / "unmask.py"),
                "--job", str(job / "job.json"),
                "--reviews", str(out / "reviews.jsonl"),
                "--out", str(out / "unmasked_summary.json"),
            ], check=True)
            subprocess.run([
                sys.executable, str(ROOT / "aggregate.py"),
                "--reviews", str(out / "reviews.jsonl"),
                "--out", str(out / "summary.json"),
            ], check=True)
            self.assertTrue((out / "decisions_frozen.json").is_file())
            self.assertTrue((out / "unmasked_summary.json").is_file())
            self.assertTrue((out / "summary.json").is_file())


if __name__ == "__main__":
    unittest.main()
