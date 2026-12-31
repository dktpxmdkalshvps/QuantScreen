"""Read-only Alpaca fetch and rollback-only PostgreSQL ingestion probe."""
import json
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

def main():
    key = os.environ["ALPACA_API_KEY"]
    secret = os.environ["ALPACA_SECRET_KEY"]
    dsn = os.environ["RENDER_DATABASE_URL"]
    end = datetime.now(timezone.utc) - timedelta(days=1)
    params = {"symbols": "AAPL,MSFT,NVDA", "timeframe": "1Day", "feed": "iex",
              "start": (end-timedelta(days=14)).isoformat(), "end": end.isoformat(),
              "limit": 10000}
    rows, tokens = [], set()
    expected = set(params["symbols"].split(","))
    while True:
        req = Request("https://data.alpaca.markets/v2/stocks/bars?"+urlencode(params),
                      headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret})
        try:
            with urlopen(req, timeout=30) as response:
                page = json.load(response)
                print("Rate limit remaining:", response.headers.get("X-RateLimit-Remaining", "unknown"))
        except HTTPError as exc:
            raise RuntimeError(f"Alpaca HTTP {exc.code}") from None
        except URLError:
            raise RuntimeError("Alpaca network error") from None
        for ticker, bars in (page.get("bars") or {}).items():
            if ticker not in expected:
                raise RuntimeError("Unexpected ticker")
            rows.extend((ticker, b["t"], b["o"], b["h"], b["l"], b["c"], b["v"]) for b in bars)
        token = page.get("next_page_token")
        if not token:
            break
        if token in tokens:
            raise RuntimeError("Repeated pagination token")
        tokens.add(token)
        params["page_token"] = token
    if {row[0] for row in rows} != expected:
        raise RuntimeError("Missing Alpaca symbols")
    print("Alpaca rows:", len(rows))
    import psycopg
    with psycopg.connect(dsn, sslmode="require", connect_timeout=15) as conn:
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database()")
                if cur.fetchone()[0] != "quantdb_g7xo":
                    raise RuntimeError("Unexpected database")
                cur.execute("CREATE TEMP TABLE qs_ingestion_probe (ticker text, ts timestamptz, o double precision, h double precision, l double precision, c double precision, v bigint, PRIMARY KEY(ticker, ts)) ON COMMIT DROP")
                cur.executemany("INSERT INTO qs_ingestion_probe VALUES (%s,%s,%s,%s,%s,%s,%s)", rows)
                cur.execute("SELECT ticker, count(*) FROM qs_ingestion_probe GROUP BY ticker ORDER BY ticker")
                counts = cur.fetchall()
                if sum(n for _, n in counts) != len(rows):
                    raise RuntimeError("Row count mismatch")
                print("Temporary ingestion verified:", counts)
        finally:
            conn.rollback()
    print("Rollback complete. No production tables changed.")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Avoid leaking connection strings or credentials from driver errors.
        print("Probe failed:", type(exc).__name__)
        raise SystemExit(1) from None
