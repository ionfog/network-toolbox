import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
import toolbox as t


class Measurement(unittest.TestCase):
    def test_missing_interval_never_bridges_jitter(self):
        self.assertEqual(t.metrics([10, 12, None, 100])["jitter_ms"], 2)
        self.assertIsNone(t.metrics([10, None, 20])["jitter_ms"])

    def test_loss_and_percentile(self):
        m = t.metrics([2, 5, None, 3])
        self.assertEqual((m["loss_pct"], m["p95_ms"]), (25, 5))

    def test_full_loss_and_no_samples(self):
        self.assertEqual(t.metrics([None])["loss_pct"], 100)
        self.assertIsNone(t.metrics([])["loss_pct"])
        self.assertIsNone(t.metrics([None])["mean_ms"])

    def test_controlled_comparison(self):
        delta = t.difference(t.demo("normal"), t.demo("congestion"))
        self.assertEqual(delta["loss_pct"], 20)
        self.assertEqual(delta["signal_pct"], -42)
        self.assertIsNone(t.difference(t.demo("dns"), t.demo("normal"))["mean_ms"])

    def test_all_scenarios_offline(self):
        with patch.object(t, "live", side_effect=AssertionError), tempfile.TemporaryDirectory() as tmp:
            for case in t.CASES:
                with redirect_stdout(io.StringIO()):
                    t.main(["--demo", case, "--compare", "normal", "--out", tmp])
                with (Path(tmp) / "report.csv").open(encoding="utf-8-sig") as fh:
                    self.assertEqual(len(list(csv.DictReader(fh))), 2)
                self.assertEqual(json.loads((Path(tmp) / "report.json").read_text())["phases"][0]["scenario"], case)
                self.assertIn("synthetic", (Path(tmp) / "report.md").read_text(encoding="utf-8"))

    def test_no_active_calls_by_default(self):
        with patch.object(t, "snapshot", return_value={}), patch.object(t, "resolve") as r:
            t.live(None, None, 5)
            r.assert_not_called()

    def test_unavailable_and_redaction(self):
        with patch.object(t.subprocess, "check_output", side_effect=PermissionError):
            m = t.live("fixture.invalid", 80, 1)
            self.assertNotIn("fixture", str(m))
            self.assertIsNone(m["up"])
            self.assertEqual(m["resolution"], "failed")

    def test_service_denied(self):
        with patch.object(t, "snapshot", return_value={}), patch.object(t, "resolve", return_value="127.0.0.1"), \
             patch.object(t.socket, "create_connection", side_effect=PermissionError), patch.object(t, "probe", return_value=[3]):
            self.assertEqual(t.live("localhost", 80, 1)["tcp"], "failed")

    def test_bounds(self):
        for args in [["--count", "11"], ["--port", "0"], ["--target", "a,b"], ["--ab"], ["--target", "localhost"]]:
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                t.main(args)
