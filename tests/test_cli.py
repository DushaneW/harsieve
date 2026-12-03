import contextlib
import gzip
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fixtures import capture

from harsieve.cli import main, parser
from harsieve.core import HarError
from harsieve.io import load, write_bundle


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source.har"
        self.source.write_text(json.dumps(capture()), encoding="utf-8")

    def run_cli(self, args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(args)
        return code, out.getvalue(), err.getvalue()

    def test_clean_bundle(self):
        original = self.source.read_bytes()
        output = self.root / "bundle"
        code, out, err = self.run_cli(["clean", str(self.source), "-o", str(output)])
        self.assertEqual(code, 0, err)
        self.assertEqual(original, self.source.read_bytes())
        self.assertEqual(
            {p.name for p in output.iterdir()}, {"capture.har", "audit.json", "report.html"}
        )
        for p in output.iterdir():
            self.assertNotIn("FIXTURE_SECRET", p.read_text(encoding="utf-8"))
        self.assertNotIn(str(self.source), out + err)

    def test_usage_names_the_command(self):
        self.assertTrue(parser().format_usage().startswith("usage: harsieve "))

    def test_summary_json(self):
        code, out, err = self.run_cli(["summary", str(self.source)])
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["requests"], 6)

    def test_summary_text(self):
        code, out, err = self.run_cli(["summary", str(self.source), "--format", "text"])
        self.assertEqual(code, 0, err)
        lines = out.splitlines()
        self.assertEqual(lines[0].split(), ["requests", "6"])
        self.assertIn("status classes          2xx 3, 5xx 2, none 1", lines)

    def test_summary_from_stdin(self):
        stdin = io.TextIOWrapper(io.BytesIO(gzip.compress(self.source.read_bytes())))
        with patch("sys.stdin", stdin):
            code, out, err = self.run_cli(["summary", "-"])
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["requests"], 6)

    def test_unsupported_scheme_error_names_the_flag(self):
        raw = capture()
        raw["log"]["entries"][0]["request"]["url"] = "blob:https://SECRET.example/1"
        self.source.write_text(json.dumps(raw))
        code, out, err = self.run_cli(["summary", str(self.source)])
        self.assertEqual(code, 2)
        self.assertIn("--skip-unsupported-urls", err)
        self.assertNotIn("SECRET", out + err)
        code, out, err = self.run_cli(["summary", str(self.source), "--skip-unsupported-urls"])
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["requests"], 5)
        self.assertEqual(json.loads(out)["skipped_entries"], 1)
        args = ["summary", str(self.source), "--skip-unsupported-urls", "--format", "text"]
        code, out, err = self.run_cli(args)
        self.assertEqual(code, 0, err)
        self.assertIn("skipped entries         1", out.splitlines())

    def test_fail_on_http_errors_writes_bundle(self):
        output = self.root / "bundle"
        code, _, _ = self.run_cli(
            ["clean", str(self.source), "-o", str(output), "--fail-on-http-errors"]
        )
        self.assertEqual(code, 1)
        self.assertTrue((output / "report.html").exists())

    def test_status_zero_does_not_trip_http_error_gate(self):
        raw = capture()
        raw["log"]["entries"] = [e for e in raw["log"]["entries"] if e["response"]["status"] < 400]
        self.source.write_text(json.dumps(raw))
        code, _, err = self.run_cli(
            ["clean", str(self.source), "-o", str(self.root / "bundle"), "--fail-on-http-errors"]
        )
        self.assertEqual(code, 0, err)

    def test_existing_directory_never_overwritten(self):
        output = self.root / "existing"
        output.mkdir()
        sentinel = output / "capture.har"
        sentinel.write_text("KEEP", encoding="utf-8")
        code, _, _ = self.run_cli(["clean", str(self.source), "-o", str(output)])
        self.assertEqual(code, 2)
        self.assertEqual(sentinel.read_text(), "KEEP")

    def test_input_cannot_be_output(self):
        original = self.source.read_bytes()
        code, _, _ = self.run_cli(["clean", str(self.source), "-o", str(self.source)])
        self.assertEqual(code, 2)
        self.assertEqual(self.source.read_bytes(), original)

    def test_invalid_input_creates_no_destination(self):
        self.source.write_text('{"SECRET":', encoding="utf-8")
        output = self.root / "bad"
        code, out, err = self.run_cli(["clean", str(self.source), "-o", str(output)])
        self.assertEqual(code, 2)
        self.assertFalse(output.exists())
        self.assertNotIn("SECRET", out + err)

    def test_missing_file_does_not_echo_path(self):
        code, out, err = self.run_cli(["summary", str(self.root / "SECRET_FILENAME")])
        self.assertEqual(code, 2)
        self.assertNotIn("SECRET_FILENAME", out + err)

    def test_duplicate_keys_rejected(self):
        self.source.write_text('{"log": {}, "log": {"SECRET": 1}}')
        with self.assertRaises(HarError):
            load(self.source)

    def test_nonfinite_and_deep_json_rejected(self):
        for text in ('{"value":NaN}', '{"value":Infinity}', "[" * 2000 + "]" * 2000):
            self.source.write_text(text)
            with self.subTest(text=text[:30]), self.assertRaises(HarError):
                load(self.source)

    def test_utf8_bom_accepted(self):
        self.source.write_bytes(b"\xef\xbb\xbf" + json.dumps(capture()).encode())
        self.assertEqual(len(load(self.source)["log"]["entries"]), 6)

    def test_gzip_input(self):
        compressed = self.root / "source.har.gz"
        compressed.write_bytes(gzip.compress(self.source.read_bytes()))
        self.assertEqual(load(compressed), load(self.source))

    def test_truncated_gzip_rejected(self):
        self.source.write_bytes(gzip.compress(self.source.read_bytes())[:-20])
        with self.assertRaises(HarError):
            load(self.source)

    def test_gzip_size_limit_applies_to_decompressed_data(self):
        self.source.write_bytes(gzip.compress(b" " * 1000))
        with patch("harsieve.io.MAX_BYTES", 100), self.assertRaises(HarError) as caught:
            load(self.source)
        self.assertIn("limit", str(caught.exception))

    def test_invalid_utf8_rejected(self):
        self.source.write_bytes(b"\xff")
        with self.assertRaises(HarError):
            load(self.source)

    def test_file_limit_enforced(self):
        with patch("harsieve.io.MAX_BYTES", 10), self.assertRaises(HarError):
            load(self.source)

    def test_write_failure_removes_partial_bundle(self):
        output = self.root / "failure"
        with patch("os.fsync", side_effect=OSError("disk full")), self.assertRaises(HarError):
            write_bundle(output, {"capture.har": "{}"})
        self.assertFalse(output.exists())

    def test_new_directory_permissions_posix(self):
        if os.name == "nt":
            self.skipTest("POSIX permission bits")
        output = self.root / "mode"
        write_bundle(output, {"capture.har": "{}"})
        self.assertEqual(output.stat().st_mode & 0o777, 0o700)

    def test_bundle_rejects_path_traversal(self):
        output = self.root / "bundle"
        with self.assertRaises(HarError):
            write_bundle(output, {"../escape": "no"})
        self.assertFalse(output.exists())

    def test_parse_error_never_quotes_invalid_values(self):
        raw = capture()
        raw["log"]["entries"][0]["request"]["url"] = "SECRET_INVALID_URL"
        self.source.write_text(json.dumps(raw))
        code, out, err = self.run_cli(["summary", str(self.source)])
        self.assertEqual(code, 2)
        self.assertNotIn("SECRET_INVALID_URL", out + err)
