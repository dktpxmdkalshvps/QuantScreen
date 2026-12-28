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
