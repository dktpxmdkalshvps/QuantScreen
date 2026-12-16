# Forecast-first research work — 2026-12-15

## Decision
Prioritize trustworthy daily observations, corporate actions and reproducible
forecast evaluation. Keep intraday snapshots and public display licensing outside
this research change. Implement Tiingo as an alternative to Yahoo, without buying
a subscription, creating an account, copying credentials, enabling a schedule,
writing to an operational database, changing deployment repos or merging PRs.

The first research panel should be QQQ plus AAPL, MSFT and NVDA over at least five
years where available, then expand to other securities. This named panel is a
convenience/reproducibility panel, not evidence about all NASDAQ-100 securities.
Current constituent selection can cause survivorship bias. Historical membership
is required before making index-wide historical performance claims.

## Data and model contract
- Keep raw and vendor-adjusted OHLCV, dividends, splits, source, session-close and
  actual retrieval time. A historical session close is NOT the time we obtained
  that observation. Later revisions cannot silently overwrite an existing snapshot.
- Validate complete NASDAQ sessions, unique dates, raw/adjusted bars, numeric
  finiteness, adjustment ratios and positive split factors. Do not fill missing
  trading sessions or accept same-day provisional EOD bars.
- Snapshot each fetch after the previous NY date. Tiingo documents most equity
  prices at 17:30 EST and corrections through 20:00 EST. The conservative next-day
  gate avoids treating 16:20 ET as a finalized Tiingo daily observation.
- Vendor-adjusted historical prices are retrospective, not historical data
  vintages. They include split AND dividend adjustment. A stored snapshot and its
  hash do not prove point-in-time availability or eliminate later corrections.
- Model input is a forward split-neutral OHLC series, with base-share volume.
  Cumulate only split factors up to each row; ignore the initial row's split since
  there is no preceding row in this snapshot. Later events cannot restate old
  features through this transformation. Cash dividends are NOT reinvested. This
  is a price series, NOT a total-return index and NOT future raw-dollar prices.
  Returning a prediction to raw-dollar units requires the origin's share basis
  and explicit treatment of future corporate actions. No public price is emitted.
- Models receive only each origin's prefix. Labels end at or before that origin.
  Replay terminal closes at 1/5/7/20 trading sessions with the same origin schedule
  for all models within each horizon. No model tuning on evaluation targets.
- Naive, CSS ARIMA, lag-only and technical LightGBM remain fixed comparisons.
  Pretrained models are not downloaded/retrained or promoted in this change.

## Execute after configuring the key privately
`TIINGO_API_KEY` must be supplied by the execution environment or secret store.
Do not put it in command arguments, a GitHub issue, a committed file, or chat.
No key is configured in this task environment, so no live Tiingo fetch was run.
Start with the free account's permitted coverage/limits; do not buy a plan until
actual sample access, history length and data quality have been tested.

Install `pipeline/requirements.txt` and the Phase 2 requirements. From repo root:

```bash
python pipeline/tiingo_research.py --symbol AAPL --start 2020-01-01 --end 2026-12-14 --personal-research --output research_snapshots/AAPL-v1
python pipeline/forecast_replay.py --snapshot research_snapshots/AAPL-v1 --output research_outputs/AAPL-v1.json
python experiments/forecast-benchmark/phase4/validate_results.py --output research_outputs/phase4-validation.json
python pipeline/forecast_replay.py --legacy-aapl --output research_outputs/legacy-terminal-replay.json
```

The date range is an example ending at the last completed session as of this task.
Choose actual eligible dates at execution time. Repeat separately for QQQ, MSFT
and NVDA, spreading requests under the account limit. These CLI files only write
new local research snapshots/results. Original-response tokens and raw error
bodies are not logged. Redirects are rejected to protect authorization headers.
Downloaded data are private and gitignored; only implementation and aggregate
research results are committed.

## Existing evidence
`phase4/validation_2026-12-15.json` recalculates cached seven-session PATH losses
without rerunning any model. It uses paired moving blocks (lengths 1, 3, 5),
10,000 bootstrap draws, fixed seed 20261215. This is a small-sample post-hoc
sensitivity analysis, not proof of generalization or an untouched test set.

For Simons-25M, the 20-window mean MAE improvement is 2.9761%, window win rate
65%, block-length-3 95% interval [0.6700%, 4.7758%]. The established provisional
5% mean-improvement gate is not met. The other candidates have worse mean MAE
than Naive on this cached comparison. No candidate is promoted.

`phase4/terminal_replay_2026-12-15.json` is a newly executed implementation replay
using the already tracked 2015–2017 AAPL CSV, 10 origins per horizon. It evaluates
terminal closes, unlike the PATH-loss comparison above. It is previously used
legacy data, not a new Tiingo sample, not a new holdout, and not a NASDAQ-wide
experiment. The replay results must not be combined with the old PATH metrics.

## Validation and remaining work
Offline fixtures test gaps, duplicates, invalid OHLC/adjustments, corporate
changes, future-session rejection, immutable snapshots, credential boundaries,
prefix-only models and target alignment. Existing pipeline/forecast temporal
tests are rerun; CI repeats the tests without market credentials or network.

Outstanding: supply a research Tiingo API key, retrieve independent multi-year samples,
compare corporate actions and volume against an independent source, freeze the
research panel/data hashes and an untouched prospective holdout, rerun all fixed
models across assets, and evaluate costs/interval calibration if a trading rule
is introduced. Do not publish scores, forecasts or price claims from synthetic
fixtures or from the old single-stock evidence.

Official provider reference checked 2026-12-15:
https://www.tiingo.com/documentation/end-of-day

## Newly executed terminal-close replay

Positive improvement means lower MAE than Naive. These horizons score terminal
closes only and use 10 origins each, not the 20-window PATH experiment.

| Horizon (sessions) | Naive MAE | CSS ARIMA improvement | LightGBM lags improvement | LightGBM technical improvement |
|---|---:|---:|---:|---:|
| 1 | 0.8030 | -3.09% | -25.20% | -9.54% |
| 5 | 2.4690 | +2.40% | -16.57% | -40.53% |
| 7 | 3.6340 | +1.63% | -15.40% | -35.98% |
| 20 | 5.9070 | +3.52% | -11.25% | -46.02% |

None reaches the provisional 5% mean-improvement threshold in this replay.
No model deployment or return/profit claim follows from these old observations.

Local checks: 19 pipeline tests, 4 cached-result validation tests, and 8 existing
Phase 2 tests passed (31 total). GitHub CI status is reported separately.

Execution packages: numpy 2.3.5, pandas 2.2.3, scipy 1.17.0, lightgbm 4.6.0, psutil 7.2.2, pandas-market-calendars 5.1.1.

## Power-first protocol supersedes the preliminary replay design

See [POWER_REPORT.md](../../../experiments/forecast-benchmark/validation/POWER_REPORT.md) for executed planning power sensitivity, null-calibration results, date-level cross-sectional aggregation, distinct operational/controlled-history experiments, and leakage positive/negative controls. The earlier fixed nonoverlap replay is not the final evaluation protocol. No actual QS power has yet been estimated.

## Review correction: no preregistered primary horizon

The five-session choice is post-hoc/unregistered; all existing result periods have been viewed. See `validation/research_choices.json`. Assumed Gaussian power tables are deferred to the power report appendix and cannot choose the horizon. A daily Yahoo baseline pilot was acquired on 2026-12-16 (four symbols, 1,699 shared daily origins). See `validation/DAILY_PILOT_REPORT.md` and `daily_pilot_summary.json`; separate modes, date-first aggregation and model-specific variance limits apply. No final candidate-model power or provider equivalence has been established. Legacy ledger SD/40-session ACF diagnostics are separate descriptive checks and are not a pilot substitute. Operational write/startup/sync hazards take priority over new research acquisition.
