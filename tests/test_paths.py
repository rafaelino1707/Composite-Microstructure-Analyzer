"""Regression tests for the v1.2 source-directory layout."""
import csv
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

import app
import calibration


class TestProjectPaths(unittest.TestCase):
    def test_project_assets_resolve_from_source(self):
        self.assertEqual(app.ROOT, ROOT)
        self.assertEqual(len(list((app.ROOT / "Micrografia").glob("*.webp"))), 11)
        self.assertTrue(Path(calibration.__file__).with_name("scale_templates.npz").is_file())
        self.assertTrue((ROOT / "start_windows.bat").is_file())

    def test_batch_default_input_from_other_working_directory(self):
        # Actual CLI invocation with no --input, from an unrelated directory.
        # Write the results only to the temporary test directory.
        with tempfile.TemporaryDirectory() as work:
            output = Path(work) / "results"
            p = subprocess.run(
                [sys.executable, str(SRC / "batch.py"), "--output", str(output)],
                cwd=work, capture_output=True, text=True, timeout=120
            )
            self.assertEqual(p.returncode, 0, p.stdout + "\n" + p.stderr)
            with (output / "image_summary.csv").open(newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 11)
            self.assertEqual({row["image"] for row in rows},
                             {p.name for p in (ROOT / "Micrografia").glob("*.webp")})
