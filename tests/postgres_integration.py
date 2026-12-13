"""CI-only integration checks; never use a production database."""
import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from alembic.config import Config
from alembic.script import ScriptDirectory

TABLES = ("stocks", "theme_snapshots", "market_calendar", "refresh_runs")
PRICE_TABLES = ("opening_bars", "daily_prices", "backfill_checkpoints")
STATE = Path(tempfile.gettempdir()) / "qs-ci-seed-state.json"
SOURCE = "qs_ci_source"
RESTORE = "qs_ci_restore"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def engine_for(variable, allowed):
    url = make_url(os.environ[variable])
    require(os.environ.get("APP_ENV") == "ci", "CI environment required")
    require(url.drivername in ("postgresql", "postgresql+psycopg")
            and url.host == "127.0.0.1" and url.port == 5432
            and url.username == "qs_ci" and url.database in allowed
            and not url.query, "Refusing non-CI database")
    engine = create_engine(url.set(drivername="postgresql+psycopg"))
    with engine.connect() as conn:
        require(conn.execute(text("select current_database()")).scalar_one() == url.database,
                "Database identity mismatch")
    return engine


def migration_head(conn):
    expected = ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()
    actual = conn.execute(text("select version_num from alembic_version")).scalars().all()
    require(actual == [expected], "Alembic revision mismatch")


def check_seed(engine, runs):
    with engine.connect() as conn:
        migration_head(conn)
        counts = {
            table: conn.execute(text(f"select count(*) from {table}")).scalar_one()
            for table in TABLES
        }
        require(counts["stocks"] == 15, "Expected 15 unique seeded stocks")
        require(counts["market_calendar"] == 8, "Expected eight seeded calendar rows")
        require(conn.execute(text("select count(*) from refresh_runs where job_name='portfolio_seed'")).scalar_one() == runs, "Expected one refresh run per seed invocation")
        themes = conn.execute(text(
            "select theme_key, count(*) from theme_snapshots group by theme_key"
        )).all()
        require(len(themes) == 9 and all(n > 0 for _, n in themes), "Expected nine populated themes")
        for table, keys in (("stocks", "ticker"), ("theme_snapshots", "theme_key, ticker"),
                            ("market_calendar", "market, date")):
            duplicates = conn.execute(text(
                f"select count(*) from (select {keys} from {table} "
                f"group by {keys} having count(*) > 1) d"
            )).scalar_one()
            require(duplicates == 0, f"Duplicate seed keys: {table}")
        require(conn.execute(text(
            "select count(*) from refresh_runs where job_name='portfolio_seed' and status='success'"
        )).scalar_one() == runs, "Seed refresh logs mismatch")
        return counts


def get_rows(conn, table):
    # Full typed rows serialized by PostgreSQL, ordered by stable primary key.
    key = "version_num" if table == "alembic_version" else "id"
    return conn.execute(text(
        f"select to_jsonb(t)::text from public.{table} t order by {key}"
    )).scalars().all()


def seed_snapshot(engine):
    with engine.connect() as conn:
        return {table: get_rows(conn, table) for table in ("theme_snapshots", "market_calendar")}


def compare(source, restore):
    with source.connect() as a, restore.connect() as b:
        migration_head(a)
        migration_head(b)
        expected_tables = set(TABLES + PRICE_TABLES) | {"alembic_version"}
        require(set(inspect(a).get_table_names(schema="public")) ==
                set(inspect(b).get_table_names(schema="public")) == expected_tables,
                "Restored table set differs")
        for table in sorted(expected_tables):
            require(get_rows(a, table) == get_rows(b, table), f"Restored rows differ: {table}")
            print(f"Full row comparison passed: {table}")
        # Verify restored sequence state and ownership for serial primary keys.
        for table in TABLES + PRICE_TABLES:
            seq_a = a.execute(text("select pg_get_serial_sequence(:table, 'id')"),
                              {"table": "public." + table}).scalar_one()
            seq_b = b.execute(text("select pg_get_serial_sequence(:table, 'id')"),
                              {"table": "public." + table}).scalar_one()
            require(seq_a == seq_b == f"public.{table}_id_seq", f"Sequence ownership mismatch: {table}")
            sql = text(f"select last_value, is_called from public.{table}_id_seq")
            require(a.execute(sql).one() == b.execute(sql).one(), f"Sequence state mismatch: {table}")
        # Compare columns, constraints, indexes (including unique/FK definitions).
        for sql in (
            "select table_name,column_name,ordinal_position,data_type,is_nullable,column_default "
            "from information_schema.columns where table_schema='public' order by 1,3",
            "select conrelid::regclass::text,conname,pg_get_constraintdef(oid) "
            "from pg_constraint where connamespace='public'::regnamespace order by 1,2",
            "select tablename,indexname,indexdef from pg_indexes where schemaname='public' order by 1,2",
        ):
            require(a.execute(text(sql)).all() == b.execute(text(sql)).all(), "Restored schema differs")
    print("Schema, full row contents, migration revision and sequence state match")


def api(engine):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.database import engine as app_engine

    require(app_engine.url == engine.url, "API not using verified database")
    check_seed(engine, 2)
    with TestClient(app) as client:
        def get(path):
            response = client.get(path)
            require(response.status_code == 200, f"Unexpected HTTP status: {path}")
            return response.json()

        def wrapped(path):
            body = get(path)
            require(body["status"] == "ok" and isinstance(body["cached"], bool), path)
            datetime.fromisoformat(body["timestamp"])
            return body["data"]

        health = get("/health")
        require(health["ok"] and health["database"] == "ok" and health["app_env"] == "ci", "Health failed")
        stocks = get("/api/stocks")
        require(len(stocks) == 15 and len({s["ticker"] for s in stocks}) == 15, "Stocks mismatch")
        require(get("/api/stocks?ticker=NVDA")[0]["name"] == "NVIDIA Corporation", "Stock query failed")
        require(len(get("/api/market-calendar")) == 8, "Calendar DB rows missing")
        require(len(get("/api/refresh-runs?job_name=portfolio_seed")) == 2, "Refresh logs missing")
        with engine.connect() as conn:
            keys = conn.execute(text("select distinct theme_key from theme_snapshots order by 1")).scalars().all()
        for key in keys:
            snapshots = get(f"/api/themes/{key}/snapshots/latest")
            theme = wrapped(f"/theme/{key}")
            require(bool(snapshots) and theme["theme"] == key, "Theme missing")
            require(theme["totalCount"] == theme["filteredCount"] == len(snapshots), "Theme count mismatch")
            require([s["ticker"] for s in theme["stocks"]] == [s["ticker"] for s in snapshots],
                    "Theme response does not match DB snapshots")
            require(all(s["source"] == "portfolio_seed" for s in theme["stocks"]), "Theme fallback detected")
        banner = wrapped("/market/banner")
        require(bool(banner["indices"]) and bool(banner["exchangeRates"]), "Banner missing")
        calendar = wrapped("/market/calendar?days=10")
        require(len(calendar) == 10 and all(e["type"] in {"earnings", "economic", "holiday", "fomc"}
                and e["importance"] in {"low", "medium", "high"} for e in calendar), "Calendar contract failed")
        detail = wrapped("/stocks/NVDA?period=1y")
        require(detail["ticker"] == "NVDA" and detail["name"] == "NVIDIA Corporation"
                and bool(detail["chartData"]), "Stock detail contract failed")
        technical = wrapped("/analysis/NVDA/technical?period=1y")
        require(technical["ticker"] == "NVDA" and bool(technical["data"]), "Technical contract failed")
        forecast = wrapped("/analysis/NVDA/forecast?model=both&days=7")
        for model in ("prophet", "arima"):
            require(len(forecast[model]["forecast"]) == 7, "Forecast sample shape mismatch")
        require(client.get("/analysis/NVDA/forecast?days=0").status_code == 422, "Invalid horizon accepted")
    print("FastAPI contract checks passed (sample forecast only)")


def main():
    mode = sys.argv[1]
    engine = engine_for("DATABASE_URL", {SOURCE, RESTORE} if mode == "api" else {SOURCE})
    try:
        if mode == "empty":
            require(not inspect(engine).get_table_names(schema="public"), "Database must be empty")
        elif mode == "migrated":
            with engine.connect() as conn:
                migration_head(conn)
                require(set(inspect(conn).get_table_names(schema="public")) == set(TABLES + PRICE_TABLES) | {"alembic_version"},
                        "Unexpected migration tables")
        elif mode == "snapshot":
            check_seed(engine, 1)
            STATE.write_text(json.dumps(seed_snapshot(engine)), encoding="utf-8")
        elif mode == "reseed":
            check_seed(engine, 2)
            require(seed_snapshot(engine) == json.loads(STATE.read_text(encoding="utf-8")), "Seed changed existing snapshots")
            STATE.unlink()
        elif mode == "api":
            api(engine)
        elif mode == "compare":
            restored = engine_for("QS_RESTORE_URL", {RESTORE})
            try:
                compare(engine, restored)
            finally:
                restored.dispose()
        else:
            raise ValueError("Unknown test mode")
        print(f"PASS: {mode}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
