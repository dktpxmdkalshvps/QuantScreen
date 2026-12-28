import tempfile
import unittest
from pathlib import Path
from importer import read_rows, exercise


class ImportTests(unittest.TestCase):
    def read(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.csv"
            path.write_text("date,ticker,company,open,close\n" + body, encoding="utf-8")
            return read_rows(path)

    def test_round_trip_and_repeat(self):
        rows = self.read("2026-12-18,AAA,Example,10.25,11.50\n2026-12-21,AAA,Example,11,12\n")
        self.assertEqual(exercise(rows), 2)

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
