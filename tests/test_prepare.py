"""Small generated fixtures in this file are test-only, never project data."""
import csv
import gzip
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("prepare_data", ROOT / "scripts/prepare_data.py")
prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prep)


def export(rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
    writer.writerow(prep.FIELDS)
    writer.writerows(rows)
    stream.seek(0)
    return stream


class PreparationTests(unittest.TestCase):
    def test_validation_and_zero(self):
        def row(protein, calories):
            return dict(zip(prep.FIELDS, ["001", "Food", "", protein, calories]))
        record, reason = prep.clean_row(row("0", "10"))
        self.assertIsNone(reason)
        self.assertEqual(record[:3], ["001", "Food", "Unknown brand"])
        for protein, calories in [("", "10"), ("1", ""), ("nan", "10"), ("1e999", "10"),
                                  ("-1", "10"), ("1", "0"), ("101", "500"), ("1", "1001"),
                                  ("20", "10"), ("1_0", "100"), ("abc", "100")]:
            with self.subTest(protein=protein, calories=calories):
                self.assertIsNotNone(prep.clean_row(row(protein, calories))[1])

    def test_quoted_export_dedup_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "foods.tsv"
            name = 'Chicken, "special"\tfillet\nsecond line\\end'
            rows = [["001", name, "Brand\tA", "20", "100"],
                    ["001", "duplicate", "B", "5", "100"],
                    ["", "missing ID", "B", "1", "100"],
                    ["2", "missing protein", "B", "", "100"],
                    ["3", "zero protein", "", "0", "10"]]
            metadata = prep.prepare(export(rows), output, 2, {})
            self.assertEqual(metadata["stats"]["source_rows_inspected"], 5)
            self.assertEqual(metadata["stats"]["duplicate_valid_code"], 1)
            self.assertEqual(metadata["stats"]["rejected_count"], 2)
            self.assertEqual(len(output.read_text().splitlines()), 3)
            result = subprocess.run([ROOT / "build/proteinpick", output], input="1\nCHICKEN\n3\n", text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('Chicken, "special" fillet second line\\end', result.stdout)
            self.assertIn("Top 1 matching", result.stdout)

    def test_short_source_preserves_previous_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "foods.tsv"
            output.write_text("original")
            with self.assertRaises(ValueError):
                prep.prepare(export([["1", "Food", "B", "1", "10"]]), output, 2, {})
            self.assertEqual(output.read_text(), "original")
            self.assertFalse(output.with_suffix(".tsv.tmp").exists())

    def test_missing_columns(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                prep.prepare(io.StringIO("code,product_name\n1,Food\n"), Path(directory) / "out.tsv", 1, {})

    def test_local_gzip_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "source.gz"
            with gzip.open(archive, "wt", encoding="utf-8", newline="") as target:
                target.write(export([["0001", "Food", "", "0", "10"]]).getvalue())
            output = Path(directory) / "foods.tsv"
            result = subprocess.run(["python3", ROOT / "scripts/prepare_data.py", "--input", archive,
                                     "--limit", "1", "--output", output, "--retrieved-on", "2026-12-01"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["stats"]["accepted_count"], 1)
            self.assertIn("0001", output.read_text())


class TerminalTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "fixture.tsv"
        self.path.write_text("\t".join(prep.FIELDS) + "\n001\tChicken breast\tBrand\t20\t100\n002\tRice\tBrand\t0\t100\n")

    def run_app(self, input_text, *arguments):
        return subprocess.run([ROOT / "build/proteinpick", *arguments], input=input_text, text=True, capture_output=True)

    def test_menu_searches_and_exit(self):
        result = self.run_app("abc\n2x\n\n1\n\n1\nCHICKEN\n1\nzzzznotfound\n2\n3\n", self.path)
        self.assertEqual(result.returncode, 0, result.stderr)
        for expected in ["Invalid choice", "Top 2 matching", "Top 1 matching", "No matching products",
                         "need", "Goodbye"]:
            # The small fixture is deliberately insufficient for a full benchmark.
            if expected == "need":
                self.assertIn("Benchmark incomplete", result.stdout)
            else:
                self.assertIn(expected, result.stdout)

    def test_eof_at_menu_and_keyword(self):
        for input_text in ["", "1\n"]:
            result = self.run_app(input_text, self.path)
            self.assertEqual(result.returncode, 0)
            self.assertIn("Goodbye", result.stdout)

    def test_missing_and_malformed_paths(self):
        result = self.run_app("", str(self.path) + ".missing")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot open", result.stderr)
        self.path.write_text("bad header\n")
        result = self.run_app("", self.path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("wrong header", result.stderr)


if __name__ == "__main__":
    unittest.main()
