import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import main


class SensorSentryTests(unittest.TestCase):
    def write(self, text, encoding="utf-8"):
        f = tempfile.NamedTemporaryFile("w", encoding=encoding, newline="", delete=False)
        f.write(text)
        f.close()
        self.addCleanup(lambda: os.path.exists(f.name) and os.unlink(f.name))
        return f.name

    def test_clean_csv_and_aliases(self):
        p = self.write("time,channel,reading\n2026-01-01T00:00:00,s1,2\n2026-01-01T00:00:01,s1,3\n")
        r = main.analyze(p)
        self.assertEqual(r["summary"]["valid"], 2)
        self.assertEqual(r["sensors"], 1)
        self.assertEqual(r["issue_count"], 0)

    def test_bom_and_quoted_sensor(self):
        p = self.write('timestamp,sensor,value\n2026-01-01T00:00:00,"motor, left",1\n', "utf-8-sig")
        self.assertEqual(main.analyze(p)["sensors"], 1)

    def test_missing_and_invalid(self):
        p = self.write("timestamp,sensor,value\n, s,1\n2026-01-01T00:00:00,s,\n2026-01-01T00:00:01,s,nope\n")
        r = main.analyze(p)
        self.assertEqual(r["summary"]["missing"], 2)
        self.assertEqual(r["summary"]["invalid"], 1)

    def test_nonfinite(self):
        p = self.write("timestamp,value\n2026-01-01T00:00:00,NaN\n")
        self.assertEqual(main.analyze(p)["summary"]["invalid"], 1)

    def test_timezone_normalization(self):
        a = main.parse_time("2026-01-01T01:00:00+01:00")
        b = main.parse_time("2026-01-01T00:00:00Z")
        self.assertEqual(a, b)

    def test_duplicate_timestamp(self):
        p = self.write("timestamp,sensor,value\n2026-01-01T00:00:00,s,1\n2026-01-01T00:00:00,s,2\n")
        self.assertIn("duplicate_timestamp", [x["type"] for x in main.analyze(p)["issues"]])

    def test_gap_detection(self):
        p = self.write("timestamp,value\n2026-01-01T00:00:00,1\n2026-01-01T00:00:01,2\n2026-01-01T00:00:10,3\n")
        r = main.analyze(p, gap_threshold=2)
        self.assertIn("timestamp_gap", [x["type"] for x in r["issues"]])

    def test_spike_detection(self):
        vals = [1, 1.1, .9, 1.05, 1, 100]
        rows = "timestamp,value\n" + "".join(
            f"2026-01-01T00:00:{i:02d},{v}\n" for i, v in enumerate(vals))
        p = self.write(rows)
        self.assertIn("spike", [x["type"] for x in main.analyze(p)["issues"]])

    def test_flatline_detection(self):
        rows = "timestamp,value\n" + "".join(
            f"2026-01-01T00:00:{i:02d},7\n" for i in range(6))
        p = self.write(rows)
        self.assertIn("flatline", [x["type"] for x in main.analyze(p, flatline_window=5)["issues"]])

    def test_bad_header(self):
        p = self.write("foo,bar\nx,y\n")
        with self.assertRaises(ValueError):
            main.analyze(p)

    def test_empty_file(self):
        p = self.write("")
        with self.assertRaises(ValueError):
            main.analyze(p)

    def test_malformed_csv(self):
        p = self.write('timestamp,value\n2026-01-01T00:00:00,"unterminated\n')
        with self.assertRaisesRegex(ValueError, "malformed CSV"):
            main.analyze(p)

    def test_cli_json(self):
        p = self.write("timestamp,value\n2026-01-01T00:00:00,1\n")
        out = subprocess.check_output([sys.executable, str(Path(main.__file__)), p, "--json"], text=True)
        self.assertEqual(json.loads(out)["summary"]["valid"], 1)

    def test_cli_missing_file_exit_two(self):
        proc = subprocess.run([sys.executable, str(Path(main.__file__)), "/no/such/sensors.csv"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
