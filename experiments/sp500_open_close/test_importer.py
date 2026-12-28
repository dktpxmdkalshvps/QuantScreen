import tempfile
import unittest
from pathlib import Path
from importer import read_rows, exercise, validate_coverage


class ImportTests(unittest.TestCase):
    def read(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.csv"
            path.write_text("date,ticker,company,open,close\n" + body, encoding="utf-8")
            return read_rows(path)

    def test_round_trip_and_repeat(self):
        rows = self.read("2026-12-18,AAA,Example,10.25,11.50\n2026-12-21,AAA,Example,11,12\n")
        self.assertEqual(exercise(rows), 2)

    def test_reference_coverage(self):
        rows = self.read("2026-12-18,AAA,Example,1,2\n2026-12-18,BBB,Other,2,3\n"
                         "2026-12-21,AAA,Example,1,2\n2026-12-21,BBB,Other,2,3\n")
        ref = {"sessions": ["2026-12-18", "2026-12-21"], "tickers": ["AAA", "BBB"]}
        self.assertTrue(validate_coverage(rows, ref))
        with self.assertRaises(ValueError):
            validate_coverage(rows[:-1], ref)
        with self.assertRaises(ValueError):
            validate_coverage(rows[:2], ref)
        with self.assertRaises(ValueError):
            validate_coverage(rows, {**ref, "tickers": ["AAA"]})
        with self.assertRaises(ValueError):
            validate_coverage(rows, {**ref, "sessions": ["2026-12-18", "2026-12-24"]})
        with self.assertRaises(ValueError):
            validate_coverage(rows, {**ref, "tickers": ["AAA", "AAA"]})

    def test_weekend_rejected(self):
        with self.assertRaises(ValueError):
            self.read("2026-12-19,AAA,Example,1,2\n")

    def test_invalid_rows(self):
        for body in [
            "2026-12-18,AAA,Example,0,2\n",
            "2026-12-18,AAA,Example,NaN,2\n",
            "2026-12-18,AAA,Example,Infinity,2\n",
            "2026-02-30,AAA,Example,1,2\n",
            "2026-12-18,AAA,Example,1,2\n2026-12-18,AAA,Example,1,2\n",
            "2026-12-18,AAA,Example,1,2\n2026-12-21,AAA,Other,1,2\n",
            "2026-12-18,AAA,Example,,2\n",
            "2026-12-18,aaa,Example,1,2\n",
            "",
        ]:
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.read(body)


if __name__ == "__main__":
    unittest.main()
