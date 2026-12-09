from contextlib import redirect_stdout
import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import benchmark
import explorer


class EntryPointTests(unittest.TestCase):
    def test_scripted_explorer_finds_and_follows_real_transposition(self):
        output = io.StringIO()
        with redirect_stdout(output):
            status = explorer.main([
                "-c", "goto d4 d5 c4 c6",
                "-c", "find",
                "-c", "jump 2",
                "-c", "show",
            ])
        self.assertEqual(status, 0)
        self.assertIn("Loaded 800/800 games", output.getvalue())
        self.assertIn("2 move sequence(s) reach this position.", output.getvalue())
        self.assertIn("1. d4 c6 2. c4 d5  |  5 games", output.getvalue())
        self.assertIn("White to move  |  FEN ", output.getvalue())

    def test_scripted_explorer_reports_command_error(self):
        output = io.StringIO()
        with redirect_stdout(output):
            status = explorer.main(["--max-games", "1", "-c", "find invalid"])
        self.assertEqual(status, 2)
        self.assertIn("Error. Enter a four- or six-field FEN.", output.getvalue())

    def test_benchmark_writes_csv_and_png(self):
        with TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            self.assertEqual(benchmark.main([
                "--sizes", "1", "32", "--lookups", "8", "--repeats", "1", "--out-dir", directory,
            ]), 0)
            with (Path(directory) / "lookup_timings.csv").open(newline="") as source:
                rows = list(csv.DictReader(source))
            self.assertEqual([int(row["positions"]) for row in rows], [1, 32])
            self.assertEqual(rows[1]["balanced_height"], "5")
            self.assertEqual(rows[1]["degenerate_height"], "31")
            self.assertGreater(float(rows[1]["dict_ns"]), 0)
            self.assertEqual(
                (Path(directory) / "lookup_timings.png").read_bytes()[:8], b"\x89PNG\r\n\x1a\n"
            )

    def test_benchmark_collects_one_position(self):
        self.assertEqual(len(benchmark.collect_keys(benchmark.SAMPLE_PGN, 1)), 1)


if __name__ == "__main__":
    unittest.main()
