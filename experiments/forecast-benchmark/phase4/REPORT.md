# CPU candidate experiment — 2026-12-04

Same Phase 1 cached AAPL.Close CSV, 506 observations, 20 non-overlapping expanding-window origins, seven-session path forecast. No evaluation tuning. Linux CPU, one thread. Baselines rerun in separate processes. This is an initial compatibility experiment, not a production or out-of-sample foundation-model claim.

| Model | MAE USD | RMSE USD | Wall seconds/origin | CPU seconds/origin | Peak RSS MiB |
|---|---:|---:|---:|---:|---:|
| naive | 1.994429 | 2.270144 | 0.000319 | 0.000000 | 55.73 |
| arima | 1.996052 | 2.287271 | 0.065507 | 0.066500 | 108.34 |
| lightgbm | 2.541023 | 2.845917 | 0.061185 | 0.062000 | 127.65 |
| dlinear | 3.749990 | 4.056019 | 0.237143 | 0.237000 | 330.62 |
| chronos_bolt | 2.093789 | 2.336608 | 0.414728 | 0.414500 | 436.67 |

Neither candidate beats Naive. Bolt MAE is approximately 4.98% worse; DLinear approximately 88.02% worse. Do not promote either on this evidence.

DLinear is a local DLinear-style implementation with moving-average decomposition and two linear heads, not an execution of the upstream repository. Fixed input 64, kernel 25, direct horizon 7, full-batch Adam lr .001, 100 epochs, origin-local standardization. No validation-based tuning. Its weights are newly fitted at each origin. This single configuration does not establish that the model family is ineffective.

Bolt uses amazon/chronos-bolt-tiny, local downloaded checkpoint, CPU float32 and median quantile. Model is cached after first origin. Timings include imports and first-load overhead; fit_or_load_s is not pure training time for Bolt. Peak RSS includes runtime and imports, sampled every 10ms. These are not Windows-host sizing numbers. Download time is excluded. Historical data may overlap foundation-model pretraining, so leakage-free superiority cannot be claimed.

Existing Phase 2 already covers four tickers and multiple horizons; its raw caches are not tracked. This experiment deliberately reproduces Phase 1 only. No trading rules or transaction-cost backtest was run.

Reproduce from repository root:

```bash
for model in naive arima lightgbm dlinear chronos_bolt; do
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/forecast-benchmark/phase4/run.py "$model"
done
```

Install CPU-only torch, lightgbm, chronos-forecasting; see environment.txt for measured package versions. Download amazon/chronos-bolt-tiny into phase4/checkpoint using huggingface_hub.snapshot_download before running Bolt. Checkpoint fingerprints are in checkpoint_hashes.json. Base repository revision is in base_commit.txt.

## Weekly candidate: Simons-25M (2026-12-04)

Executed official simons-forecasting 0.1.3.post3 on CPU, one thread, seed 20261112, default forecast options, no covariates and no fine-tuning. Same 20 origins and seven-session path as the preceding experiment. Official nine quantiles are 0.1 through 0.9; index 4 is the median. Model loaded once per process.

- MAE: 1.935073 USD; RMSE: 2.209201 USD.
- Paired aggregate MAE improvement over Naive: 2.98%.
- Average wall time/origin: 0.158143s; CPU: 0.157500s.
- Peak sampled whole-process RSS: 454.26 MiB. Imports and initial load included; download excluded.

The model does not reach the provisional 5% improvement threshold. No promotion to production. One old AAPL regime and possible pretraining overlap prevent generalization claims. This is price-path accuracy, not a transaction-cost-adjusted trading backtest. No independent multi-asset validation or pretraining cutoff verification was completed.

Reproduce: install simons-forecasting==0.1.3.post3, download abel-lab/Simons-25M to phase4/simons_checkpoint, then run `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python experiments/forecast-benchmark/phase4/run.py simons_25m`.

Official source: https://github.com/Abel-ai-lab/Simons ; weights: https://huggingface.co/abel-lab/Simons-25M . Code Apache-2.0; weights OpenMDW-1.1. Data retain separate licenses. Fingerprints are in simons_checkpoint_hashes.json. Study material: official examples/demo.ipynb and docs/MODEL.md in that repository.

## Consolidated assessment (2026-12-11)

Documentation update only; no new measurements were performed on this date. The existing JSON results remain the source of truth. Simons is the only tested candidate with lower aggregate MAE than Naive, but its 2.98% improvement does not meet the provisional 5% threshold. No model is recommended for production promotion.

### Dataset and scoring scope

The cached AAPL sample spans 2015-02-17 through 2017-02-16. Each origin scores the entire seven-session price path; aggregates average the 20 window-level errors. This differs from [Phase 2](../phase2/REPORT.md), which scores terminal closes at horizons 1, 5, 7 and 20 for SPY, QQQ, IWM and AAPL. Do not combine those error tables or interpret one as a replication of the other.

### Accuracy and resource comparison

| Candidate | MAE improvement over Naive | Decision | Evidence limitation |
|---|---:|---|---|
| ARIMA CSS approximation | -0.08% | Retain as a comparison baseline | Not statsmodels likelihood estimation |
| LightGBM | -27.41% | Retain as a comparison baseline | Fixed Phase 1 lag configuration |
| DLinear-style local implementation | -88.02% | Do not promote this configuration | Not an upstream implementation run; one fixed training setting |
| Chronos-Bolt Tiny | -4.98% | Do not promote | Pretraining overlap unresolved |
| Simons-25M | +2.98% | Validate further; do not promote | One old stock regime; pretraining overlap unresolved |

Improvement is `100 * (1 - candidate_MAE / naive_MAE)`. Negative values mean worse error. Values are calculated from the existing result aggregates, not a new experiment.

Whole-process sampled RSS and average call times above include runtime/import overhead; cached model loading is not training. Naive's zero recorded CPU time reflects clock resolution. Cold loading, warm prediction latency, concurrency and deployment-host memory have not been independently established. Checkpoint hashes and environment versions support replication but do not establish pretraining-data independence. No transaction-cost-adjusted trading claim is made.

### Next experiments and acceptance criteria

| Priority | Task | Why it is needed | Completion evidence |
|---|---|---|---|
| P0 | Freeze scoring contracts and audit pretraining boundaries | Price-path, terminal-close and return errors answer different questions; pretraining overlap can invalidate a zero-shot claim | Separate target definitions; shared hashed origin list and data; model training-cutoff/inclusion evidence, or explicit unknown status |
| P1 | Extend Simons and baselines to the existing four-asset protocol | A 2.98% gain on one stock may be noise; cross-asset evidence is more useful for adoption than adding many models | Same terminal-close origins/horizons as Phase 2; compare Naive, drift, ARIMA CSS, both LightGBM variants and Simons; paired errors and uncertainty by asset/horizon |
| P1 | Validate resource use and automated reproducibility | Approximately 454 MiB sampled RSS may leave insufficient memory for the application; averaged calls obscure cold-start cost | Separate download/load/fit/first/warm prediction measurements; deployment-host p50/p95 and concurrency RSS; pinned model revision and packages; tests for target availability, shape and failure handling |
| P2 | Evaluate Chronos-3 Tiny as a separate exploratory candidate | The weekly review identified a new CPU-oriented successor, but no matched financial result is available | Verify weight license and download first; isolated dependency environment; numeric-only median forecasts on the same 20 origins; expand only after compatibility checks |
| P3 | Test an execution-aware trading strategy | Lower price error does not establish profitable decisions | Signals based only on available information; next executable fill; fees, slippage, turnover and drawdown; compare with fixed simple strategies |

Adoption proposal: on a separate final evaluation interval, require at least 5% MAE reduction against the best existing baseline, no RMSE deterioration, and improvement that repeats across assets. Report uncertainty rather than declaring significance from a point estimate. Freeze settings before final evaluation. Histories must end at the forecast origin; horizon labels must be observable before entering training; preprocessing must fit only on past data. Pretraining-cutoff uncertainty must remain visible even when walk-forward code is correct.

Operational acceptance also requires the real application's memory and latency budget, with application overhead and concurrent requests included. That budget is not yet established here. Unknown weight rights, unresolved leakage, inconsistent cross-asset results or budget overruns mean hold rather than deploy. Five percent is a provisional research criterion, not a performance guarantee.

### Reproduction and learning references

- [Existing measured runs](simons_25m.json), [runner](run.py), [environment](environment.txt), [Simons checkpoint fingerprints](simons_checkpoint_hashes.json).
- [Phase 2 methodology and reference results](../phase2/REPORT.md): reuse the target definition before extending its comparison table.
- [Forecasting: Principles and Practice, forecasting toolbox](https://otexts.com/fpp3/toolbox.html): baselines, forecast accuracy and chronological validation.
- [Official Simons CPU notebook](https://github.com/Abel-ai-lab/Simons/blob/main/examples/demo.ipynb): input and quantile interpretation.
- [Chronos official repository](https://github.com/amazon-science/chronos-forecasting): weekly-review exploratory lead; no Chronos-3 result or verified weight license is recorded in this experiment.
- [Prophet diagnostics](https://meta.github.io/prophet/docs/diagnostics.html): cutoff-based historical forecast evaluation; educational reference, not a financial performance comparison.
