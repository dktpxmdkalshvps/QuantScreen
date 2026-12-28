"""Optional integration test against the disposable CI PostgreSQL service."""
import os
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from importer import read_rows


@unittest.skipUnless(os.environ.get("QS_TEST_POSTGRES_DSN"), "No disposable PostgreSQL configured")
class PostgresImportTests(unittest.TestCase):
    def test_repeat_import(self):
        import psycopg
        from psycopg.conninfo import conninfo_to_dict

        dsn = os.environ["QS_TEST_POSTGRES_DSN"]
        params = conninfo_to_dict(dsn)
        if (params.get("host") != "127.0.0.1" or params.get("dbname") != "qs_ci_source"
                or params.get("user") != "qs_ci" or params.get("hostaddr")
                or params.get("service")):
            raise ValueError("Only the disposable local CI database is permitted")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.csv"
            path.write_text("date,ticker,company,open,close\\n"
                            "2026-12-18,AAA,Example,10.25,11.50\\n", encoding="utf-8")
            rows = read_rows(path)
        with psycopg.connect(dsn) as db:
            db.execute("""CREATE TEMP TABLE open_close_test (
                date date NOT NULL, ticker text NOT NULL, company text NOT NULL,
                open numeric NOT NULL, close numeric NOT NULL, PRIMARY KEY(date,ticker)
            ) ON COMMIT DROP""")
            with db.cursor() as cur:
                for _ in range(2):
                    cur.executemany("""INSERT INTO open_close_test VALUES (%s,%s,%s,%s,%s)
                        ON CONFLICT(date,ticker) DO UPDATE SET company=EXCLUDED.company,
                        open=EXCLUDED.open, close=EXCLUDED.close""", rows)
            stored = db.execute("SELECT date::text,ticker,company,open,close FROM open_close_test").fetchall()
            self.assertEqual(stored, [(rows[0][0], "AAA", "Example", Decimal("10.25"), Decimal("11.50"))])
