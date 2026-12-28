"""Validate open/close CSV and exercise an isolated, temporary SQLite import."""
import argparse
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path


def read_rows(path):
    rows = []
    seen = set()
    names = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["date", "ticker", "company", "open", "close"]:
            raise ValueError("Expected date,ticker,company,open,close")
        for line, row in enumerate(reader, 2):
            try:
                if None in row or any(not v or v != v.strip() for v in row.values()):
                    raise ValueError("Missing or padded field")
                day = date.fromisoformat(row["date"]).isoformat()
                ticker = row["ticker"]
                if not ticker[0].isalpha() or not all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-" for c in ticker) or len(ticker) > 16:
                    raise ValueError("Invalid ticker")
                prices = [Decimal(row[k]) for k in ("open", "close")]
                if any(not p.is_finite() or p <= 0 for p in prices):
                    raise ValueError("Invalid price")
                key = (day, ticker)
                if key in seen or names.get(ticker, row["company"]) != row["company"]:
                    raise ValueError("Duplicate key or inconsistent company")
                seen.add(key)
                names[ticker] = row["company"]
                rows.append((day, ticker, row["company"], *(str(p) for p in prices)))
            except (ValueError, InvalidOperation, TypeError, IndexError) as exc:
                raise ValueError(f"Invalid row {line}: {exc}") from exc
    if not rows:
        raise ValueError("Empty file")
    return rows


def exercise(rows):
    # In-memory database only. Prices remain decimal strings for exact round trips.
    with sqlite3.connect(":memory:") as db:
        db.execute("""CREATE TABLE open_close_test (
            date TEXT NOT NULL, ticker TEXT NOT NULL, company TEXT NOT NULL,
            open TEXT NOT NULL, close TEXT NOT NULL, PRIMARY KEY (date,ticker))""")
        statement = """INSERT INTO open_close_test VALUES (?,?,?,?,?)
            ON CONFLICT(date,ticker) DO UPDATE SET company=excluded.company,
            open=excluded.open, close=excluded.close"""
        for _ in range(2):
            with db:
                db.executemany(statement, rows)
        stored = db.execute("SELECT * FROM open_close_test ORDER BY date,ticker").fetchall()
        if stored != sorted(rows):
            raise AssertionError("Round-trip mismatch")
        return len(stored)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path", type=Path)
    args = parser.parse_args()
    rows = read_rows(args.csv_path)
    print(json.dumps({
        "sha256": hashlib.sha256(args.csv_path.read_bytes()).hexdigest(),
        "rows": len(rows), "tickers": len({r[1] for r in rows}),
        "rows_by_date": dict(sorted(Counter(r[0] for r in rows).items())),
        "round_trip_rows_after_two_imports": exercise(rows),
        "external_price_and_membership_verified": False,
    }, indent=2))


if __name__ == "__main__":
    main()
