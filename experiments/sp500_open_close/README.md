# Open and close import test

Run from the repository root using Python 3.11 or newer. The importer validates
a user-provided CSV and inserts it twice into an in-memory SQLite database.
It checks exact round-trip values and idempotency. No network or credentials
are required, and no production database can be accessed.

```bash
python -m unittest discover -s experiments/sp500_open_close
python experiments/sp500_open_close/importer.py /path/to/sp500_recent_1w_open_close.csv
```

The CSV header must be `date,ticker,company,open,close`. Prices must be positive
finite decimals. The script checks unique date/ticker keys and consistent
company names. It prints the input checksum and counts by date. It does not
verify exchange prices, trading calendars, index membership or corporate
actions. This staging table is independent of the QS OHLCV schema. High,
low, volume and adjusted close cannot be inferred from the input.

The actual CSV is deliberately kept outside this public repository. Use the
local file supplied by the data owner. No deployment or production migration
is included.

## Coverage checks

Supply an independently prepared JSON reference with `sessions` and
`tickers` arrays to check every expected date/ticker pair. For example,
`{"sessions":["2026-12-18","2026-12-21"],"tickers":["AAA","BBB"]}`.
Use a dated exchange calendar and the QS universe snapshot. This assumes
a fixed universe over the requested period. Exclude holidays from sessions.
Weekends are rejected even without a reference. Without a reference,
coverage and exchange holidays remain unverified.

```bash
python experiments/sp500_open_close/importer.py /path/to/input.csv --reference /path/to/reference.json
```

GitHub Actions runs synthetic tests on PostgreSQL 16 and 18 using temporary
tables in disposable services. Set `QS_TEST_POSTGRES_DSN` to the documented
local CI database to run that integration test locally. Without it the
PostgreSQL test is skipped. The test does not exercise the production schema.

## Reference provenance

Record the QS roster revision and exchange calendar source alongside the
reference file before using coverage results. A matching reference establishes
coverage of that snapshot only. It does not establish official historical index
membership or verify the prices.
