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
