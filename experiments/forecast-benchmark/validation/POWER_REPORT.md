# Power-first evaluation design

## What was calculated
This is a planning sensitivity experiment, not an estimate of actual QS power.
The current 20 legacy AAPL path windows do not identify current multi-asset loss
variance, market dependence or regime behavior. No real-data power claim follows.

Positive paired loss difference means baseline error minus candidate error.
The simulation unit is one DATE after averaging eligible securities' absolute
log-return losses. The marginal SD of that date-level difference is assumed to be
15% or 30% of the baseline's mean loss. This is not price volatility. One unit of
baseline mean error is used solely for interpretation.

For horizon h, simulate Gaussian MA(h-1) daily loss differences with unit marginal
variance and triangular correlation rho(k)=1-k/h for k<h. This models mechanical
overlap only; actual errors can depend for longer than h or be nonstationary.
No independent security count enters the sample size. Three and five years mean
756 and 1,260 OUT-OF-SAMPLE dates, excluding all warm-up, training, purge and
holdout-reservation time. Five years of raw prices does not supply five years of
out-of-sample evaluation. These are stylized date counts, not actual calendars.

Analytical checks use known Gaussian variance: N_eff=N/[1+2*sum((1-k/N)*rho(k))].
This N_eff only describes mean variance under this assumed process; it is not a
universal market effective-sample estimate. The reference test is one-sided 5%
mean improvement over zero, and the planning target is 80% power.
Power to reject zero improvement is NOT the probability of satisfying the old
promotion rule (estimated mean improvement >=5% AND lower CI >0). At a true 5%
effect, the estimate-exceeds-5% component alone need not approach 80% power.
A final minimum-useful-effect and promotion policy must be frozen separately.

## Interpretation after review
The assumed 15%/30% relative SD has NO empirical calibration for a daily QS pilot.
Heavy tails, volatility clustering and regime shifts can invalidate both the
Gaussian reference and bootstrap behavior. These numbers are optimistic planning
references only, not formal universal upper bounds and not evidence for choosing
a horizon. The old reference tables are quarantined in Appendix A and must not
appear as estimated power in handoff summaries. The useful result so far is null
size distortion, not a claim that five-day forecasts have adequate power.

A new daily-origin, date-aggregated pilot is required before selecting the primary
horizon or replacing these assumptions. That pilot has not been acquired.

## Monte Carlo null calibration comes BEFORE power ranking
1,000 replicates per date-count/horizon and 499 circular-bootstrap draws per
replicate, fixed SeedSequence. Each null realization is shifted to simulate the
predeclared effect sizes; this location-equivariance trick reduces simulation
noise. Wilson intervals in the JSON quantify MONTE CARLO uncertainty, not the
uncertainty of a real model's performance. Bootstrap tests use a one-sided basic
95% lower bound. Oracle tests use known DGP variance and are reference checks.

Five-year, horizon-20 scenario, date-level relative SD=30%:

| Method | Null rejection (target 5%) | Monte Carlo 95% interval | Rejection at true 5% improvement | Monte Carlo 95% interval |
|---|---:|---|---:|---|
| nonoverlap_oracle | 5.0% | [3.8%, 6.5%] | 36.7% | [33.8%, 39.7%] |
| daily_oracle | 4.9% | [3.7%, 6.4%] | 36.7% | [33.8%, 39.7%] |
| daily_block_1h | 9.4% | [7.7%, 11.4%] | 49.8% | [46.7%, 52.9%] |
| daily_block_2h | 7.6% | [6.1%, 9.4%] | 44.7% | [41.6%, 47.8%] |
| daily_block_4h | 7.0% | [5.6%, 8.8%] | 42.9% | [39.9%, 46.0%] |

Do not select block=h just because it appears more powerful: it is oversized in
this scenario. Block=2h and 4h also show residual size distortion. None is declared
calibrated for deployment. This finite simulation is not sufficient to fix a
universal optimal block length. Larger block length reduces the number of blocks;
regime dependence can dominate overlap length. A bootstrap does not manufacture
independent observations, and increasing security count does not repair the issue.

## Revised protocol: two experiments, separate outputs

1. **Operational performance estimation** uses the latest training origins whose
   labels have ACTUALLY been obtained at the prediction cutoff. Per-horizon label
   end/availability controls the boundary. Do not discard 19 extra recent rows
   from the one-day model just to match a 20-day model.
2. **Controlled-history comparison** additionally fixes the feature-row origin
   cutoff at prediction_cutoff-20 across horizons. This answers a different
   experimental question. Its results cannot be used as operational performance
   estimates and are never pooled into the same summary table.

For both, use expanding-window outer evaluation and training-only time-ordered
inner tuning. Purge any training example whose target end OR actual availability
is after the cutoff. At a cutoff that already includes finalized session t,
labels ending at t can be observable; a date-only strict-inequality rule would
unnecessarily discard them. A decision before that publication cannot use them.
The splitter must represent actual availability, not just close dates. Future
training samples are never in the same fold, so a post-validation embargo is not
silently simulated by discarding recent valid past labels. If future-training CV
is ever added, purge/embargo rules need an explicit new protocol.

## Evaluation method: conditional, not yet frozen as a production test
- Retire the unconditional statement that nonoverlap is the main evaluation.
- Daily-origin evaluation with DATE-block inference is the operational candidate;
  nonoverlap remains a fixed-phase sensitivity check. Do not choose its phase
  after seeing performance. Five sessions is a POST-HOC candidate, proposed after viewing existing results.
  There is no registered primary horizon for the new experiment. No performance
  or synthetic power result can retroactively make the choice predeclared.
- First obtain an independent pilot/development loss panel. Estimate date-level
  paired loss SD, autocorrelation and regime sensitivity from it, not the final
  holdout. Run null-calibration/power stress tests against that dependence.
- Candidate lengths must be >=h; h, 2h, 4h are a starting sensitivity grid, not a
  universal selection rule. Freeze the selection rule on development data based
  on long-run variance/autocorrelation coverage, null rejection and block count.
  Do not maximize a favorable model's significance. If none calibrates, report
  insufficient inferential support instead of choosing the best-looking result.
- Extend out-of-sample time, simplify the claim, or report inconclusive if power
  is insufficient. Never turn model failure to beat a baseline into proof of
  equivalence. Publish intervals/effect sizes and the power assumptions.

## Cross-sectional dependence and baseline/source comparisons
- Use absolute errors of log-return targets so expensive stocks do not dominate
  through USD error scale. Freeze equal weights over the eligible PIT universe
  per date; record eligibility and coverage. Missing eligible losses fail the
  comparison rather than silently selecting a favorable intersection.
- Compute candidate and baseline cross-sectional means FIRST for each date,
  preserving the full paired vector. Bootstrap consecutive DATE blocks jointly
  for every model, baseline and source condition. Never resample tickers as
  independent observations. Same-date common shocks remain in the series.
- Freeze Naive (zero return), Drift (training-only mean log-return), and Ridge
  (training-only scaling, fixed features, nested/prefixed tuning) before testing.
  These are the intended baselines; the earlier ARIMA/LightGBM replay remains a
  legacy implementation exercise, not this new protocol's completed evaluation.
- Keep primary-horizon/model selection separate from secondary horizon claims;
  predeclare multiplicity handling for baseline/model comparisons (e.g. joint
  date-block simultaneous inference or Holm on calibrated p-values). The power
  sensitivity here covers ONE contrast only and is optimistic for a family test.
- For provider replacement, audit/normalize corporate actions first, then freeze
  common dates, PIT universe, origin cutoffs, models and an independently checked
  evaluation reference. Vary the training source while scoring against the same
  reference. Using each provider as its own truth confounds the comparison.
  Pair every source/model loss by date; confidence intervals cannot by themselves
  prove the causal source of a discrepancy. Keep model-vs-baseline and provider
  contrasts in distinct result panels; use the same date resampling schedule.

## Counterfactual tests and current implementation scope
`design.py` adds tested primitives, not a completed operational walk-forward
runner. Tests inject excluded labels and future features, and verify the Ridge
prediction is invariant; an included-label perturbation must change this same
nondegenerate fit. Positive and negative controls belong together. Tests also
verify publication delay, operational-vs-controlled boundaries, missing-panel
failure, joint-date resampling, and that duplicating one ticker 100 times does
not create 100 times as many dates. No live dataset, model promotion or provider
selection was performed. The existing replay has not been relabeled as compliant
with this new protocol. Nested tuning, a pilot panel and calibrated final
inference still need to be connected before performance claims.

Reproduce from repository root:

```bash
OPENBLAS_NUM_THREADS=1 python experiments/forecast-benchmark/validation/power.py --output research_outputs/power_sensitivity.json
python -m unittest discover -s experiments/forecast-benchmark/validation -p 'test_*.py' -v
```

Local validation: 38 tests passed (19 pipeline, 4 cached-result checks, 8 Phase 2 checks, 7 power/design checks). The horizon-20 Monte Carlo scenario was reproduced exactly. Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0. No production or live-data changes.

## Viewed data and panel-selection record

The 2015–2017 AAPL sample, Phase 2's 2018–2025 four-asset results, risk results,
and new terminal replay have all been viewed. None is an untouched final holdout
for the revised protocol. The four-asset historical panel has only 44 shared
origins per horizon, not 176 independent dates; three assets are correlated ETFs.
The proposed QQQ/AAPL/MSFT/NVDA panel concentrates surviving large growth winners.
It is an engineering convenience sample, not an index-wide research population.
Beating baselines there does not establish generalization; failing to beat them
without adequate power also does not prove equivalence or universal failure.

The -3.09/+2.40/+1.63/+3.52% ARIMA figures belong to the legacy 10-origin terminal
replay, not Phase 2's 44-origin experiment. Both were viewed, so neither supports
retroactive horizon preregistration. Freeze the choice at a future commit before
opening a genuinely new evaluation set. Record selection rationale, primary
contrast, holdout dates and dataset hashes; currently these remain unset.

## Existing-ledger diagnostic (not the requested new pilot)

`legacy_loss_diagnostics.json` computes date-first log-loss differences from saved
Phase 2 prediction ledgers. It checks identical dates/targets/actual values and
uses one cross-sectional mean per origin. Its ACF lag is **40 trading sessions**,
not one day. It cannot estimate daily overlapping-loss dependence or current
NASDAQ-100 pilot SD, and must not replace the planning tables with purported live
power. It is evidence of model/target-specific variation only.

| Legacy horizon | Model | Date-level SD / mean Naive log loss | ACF at one origin step (40 sessions) |
|---|---|---:|---:|
| 1 | arima_css | 0.081 | 0.017 |
| 1 | lgb_lags | 0.182 | -0.187 |
| 1 | lgb_technical | 0.204 | -0.464 |
| 5 | arima_css | 0.033 | -0.277 |
| 5 | lgb_lags | 0.250 | 0.030 |
| 5 | lgb_technical | 0.355 | 0.258 |
| 7 | arima_css | 0.031 | -0.328 |
| 7 | lgb_lags | 0.217 | -0.143 |
| 7 | lgb_technical | 0.291 | -0.132 |
| 20 | arima_css | 0.023 | -0.134 |
| 20 | lgb_lags | 0.227 | -0.167 |
| 20 | lgb_technical | 0.319 | -0.316 |

No significance or power calculation is reported from these 44 sparse dates.

## Appendix A — deferred, uncalibrated Gaussian reference

Retained for reproducibility only. Not actual pilot power, not a decision rule,
and not a guaranteed upper bound under unknown market losses.

## Five-year sensitivity, hypothetical 5% mean improvement

Known-variance analytical reference; not a deployable real-market test.

| Horizon | Daily origins | Nonoverlap origins | N_eff under assumed overlap | Power if relative SD=15% | Power if relative SD=30% |
|---|---:|---:|---:|---:|---:|
| 1 | 1260 | 1260 | 1260.00 | 100.0% | 100.0% |
| 5 | 1260 | 252 | 252.32 | 100.0% | 84.2% |
| 7 | 1260 | 180 | 180.33 | 99.8% | 72.3% |
| 20 | 1260 | 63 | 63.33 | 84.3% | 37.5% |

The key result is sensitivity: a 20-session endpoint can have adequate planning
power in the lower-variance assumption, yet fail badly under the higher-variance
assumption. Daily overlapping dates provide little additional information over
the disjoint dates in this particular DGP. Overlap is not a cure for low power.

## Required effective dates, analytical 80% power

| Date-level relative SD | True mean improvement | Required effective dates | Approximate out-of-sample years at horizon 20 |
|---|---|---:|---:|
| 15% | 3% | 154.6 | 12.3 |
| 15% | 5% | 55.6 | 4.4 |
| 30% | 3% | 618.3 | 49.1 |
| 30% | 5% | 222.6 | 17.7 |

## Review gate — legacy diagnostics cannot select a horizon

The 40-session ledger diagnostic is descriptive only. Its SD is imprecise at
44 dates and its ACF does not estimate daily overlap or short-lag dependence.
Neither may be used as daily-power inputs or reused to justify the post-hoc
five-session candidate. Daily pilot baseline contrasts estimate their own
variance only; future candidate-model contrasts need their own paired ledger.
Provider-return similarity alone does not establish loss-variance equivalence.
