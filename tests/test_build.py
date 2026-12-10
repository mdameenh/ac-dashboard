"""Tests for scripts/build_index.py. Run: python -m unittest discover -s tests -v"""

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_index  # noqa: E402


class BuildIndexTests(unittest.TestCase):
    def setUp(self):
        """Work on a copy of the real data and schemas so tests can break files freely."""
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        shutil.copytree(ROOT / "data", self.tmp / "data")
        shutil.copytree(ROOT / "schema", self.tmp / "schema")
        patcher = mock.patch.multiple(
            build_index, ROOT=self.tmp, DATA=self.tmp / "data", SCHEMA=self.tmp / "schema", INDEX=self.tmp / "index.json")
        patcher.start()
        self.addCleanup(patcher.stop)

    def laps(self):
        return sorted(self.tmp.glob("data/practice/**/lap_*.json"))

    def edit(self, path, change):
        doc = json.loads(path.read_text(encoding="utf-8"))
        change(doc)
        path.write_text(json.dumps(doc), encoding="utf-8")

    def test_sample_data_builds(self):
        index = build_index.build()
        self.assertEqual(len(index["sessions"]), 1)
        self.assertEqual(len(index["laps"]), 3)
        self.assertEqual(index["sessions"][0]["track"], "spa")
        self.assertEqual(min(x["lap_time_ms"] for x in index["laps"]), 123942)
        self.assertTrue(all(x["top_speed_kmh"] > 200 for x in index["laps"]))
        self.assertTrue(all(x["file"].startswith("data/practice/") for x in index["laps"]))

    def test_main_writes_index_json(self):
        self.assertEqual(build_index.main(), 0)
        written = json.loads((self.tmp / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(len(written["laps"]), 3)

    def test_sample_count_mismatch_fails(self):
        self.edit(self.laps()[0], lambda d: d["lap"].update(sample_count=d["lap"]["sample_count"] + 1))
        with self.assertRaisesRegex(build_index.BuildError, "sample_count"):
            build_index.build()

    def test_wrong_row_width_fails(self):
        self.edit(self.laps()[0], lambda d: d["samples"][5].pop())
        with self.assertRaises(build_index.BuildError):
            build_index.build()

    def test_unsupported_schema_version_fails(self):
        self.edit(self.laps()[0], lambda d: d.update(schema_version=2))
        with self.assertRaisesRegex(build_index.BuildError, "schema_version"):
            build_index.build()

    def test_missing_required_channel_fails(self):
        def drop(doc):
            i = doc["columns"].index("speed_kmh")
            doc["columns"].pop(i)
            for row in doc["samples"]:
                row.pop(i)
        self.edit(self.laps()[0], drop)
        with self.assertRaises(build_index.BuildError):
            build_index.build()

    def test_duplicate_session_id_fails(self):
        session_dir = self.laps()[0].parent
        shutil.copytree(session_dir, session_dir.parent / "session_copy")
        with self.assertRaisesRegex(build_index.BuildError, "duplicate"):
            build_index.build()

    def test_invalid_json_fails(self):
        self.laps()[0].write_text("{not json", encoding="utf-8")
        with self.assertRaisesRegex(build_index.BuildError, "invalid JSON"):
            build_index.build()

    def test_non_standard_json_constants_fail(self):
        path = self.laps()[0]
        path.write_text(path.read_text(encoding="utf-8").replace('"samples"', '"x": NaN, "samples"', 1), encoding="utf-8")
        with self.assertRaises(build_index.BuildError):
            build_index.build()


if __name__ == "__main__":
    unittest.main()
