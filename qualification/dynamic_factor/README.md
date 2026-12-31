# DynamicFactorMQ qualification

## Protocol before evaluation

Independent mixed-frequency estimator on the existing
[revised FR and EA21 panel](../economics/EA21.md). The reference uses the
same economic series and units as the existing plugin comparison, with
no vintage, historical release or real-time performance claim. Prior
plugin comparison results are already known. Do not select or optimize
a specification from this exercise.

* Verify the four Eurostat captures using the [receipts](../economics/receipts.csv).
  Include 2001Q1 through the preceding quarter and two monthly observations
  for each target quarter from 2015Q1 through 2025Q4 inclusive. Fit
  separately at all 88 origins. One row per month, columns industrial
  production growth m/m, HICP inflation y/y, unemployment rate and real GDP
  growth q/q. GDP observations occur only in quarter-end months.
  All changes are percentages. GDP bounds and scores use the same percentage
  changes as the existing panel. The flow aggregation in the state-space
  model is approximate for percentage changes.
* Estimate [Statsmodels DynamicFactorMQ](https://www.statsmodels.org/stable/generated/statsmodels.tsa.statespace.dynamic_factor_mq.DynamicFactorMQ.html)
  0.15.0 with one AR(1) factor, three monthly series, one quarterly series,
  standardized inputs and independent AR(1) idiosyncratic components.
  Use the [EM algorithm](https://www.statsmodels.org/stable/generated/statsmodels.tsa.statespace.dynamic_factor_mq.DynamicFactorMQ.fit.html)
  with tolerance 1e-5, maximum 300 iterations and revert on log likelihood
  decreases above 1e-4. Require the recorded convergence criterion before
  the final smoothing step, no material decrease, finite log likelihood,
  finite parameters and positive finite predictive standard deviation.
  Report warnings and failures separately. Do not impute failed dates.
* Use the one-step GDP mean and central Gaussian 90% interval in original
  units. Compare to persistence, OLS AR(1), two-stage plugin DFM and
  plugin MIDAS on identical dates. Require complete forecasts, lower RMSE
  than both persistence and AR(1), lower Gaussian CRPS than deterministic
  persistence and interval coverage of at least 80% by country. Report
  MAE, RMSE, bias (forecast minus observed), coverage and CRPS separately
  for stress (2020–21), regular and all targets. No significance,
  normality or production readiness claim. Treat a failed screen as evidence.
* The isolated manual test exercises the same fit on a deterministic
  synthetic monthly panel. Check time alignment, refusal of insufficient
  history and invalid numbers, reproducibility and positive scale
  equivariance under a GDP units change at absolute tolerance 1e-6.
  No synthetic result substitutes for the Eurostat study.

## Results

The model **failed both country screens**. Of 88 attempted fits, 12
reverted after a likelihood decrease and EA21 2023Q1 reached the iteration
limit. Seven additional fits produced estimation warnings but met the
numerical criteria. [Trace](trace.csv) retains every attempted date.
A blank iteration count means the forecast was withheld. Warnings on
withheld forecasts are attached to the failure code. The estimation
warnings make parameter stability an open concern.

| Revised panel | Valid | MQ RMSE | Persistence | AR(1) | Plugin DFM | MIDAS | MQ CRPS | Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| FR | 36 / 44 | 5.847 | 5.420 | 6.140 | 3.390 | 1.954 | 1.913 | 88.9% |
| EA21 | 39 / 44 | 5.086 | 4.300 | 4.837 | 2.691 | 1.632 | 1.603 | 89.7% |

The four comparator columns report RMSE in percentage points on matching
successful dates. Persistence CRPS equals its MAE (1.780 and 1.441).
The apparent aggregate interval coverage hides complete regular-period
coverage and stress coverage of only 1/5 in FR and 4/8 in EA21.
The [full scores](scores.csv) condition on fit success, hence exposure
to selection bias. In particular three French stress nowcasts failed.
The Gaussian intervals condition on estimated parameters and exclude
model and parameter uncertainty. No tuning or replacement followed.

## Reproduction

The initial synthetic gate exposed a missing-data issue. Passing an
ordinary NumPy matrix with default standardization caused an all-missing
standardized GDP column. The adapter now passes per-column means and
sample standard deviations computed only on observed rows, using the
documented pair of vectors. Scaling GDP by two doubled both the fitted
forecast and predictive standard deviation within the registered tolerance.

From the plugins repository, use the separately approved Python 3.13
environment containing the versions in [requirements.txt](requirements.txt).
Keep data outside the repository. Supply `receipts.csv` and the four
pinned Eurostat CSVs in `$data` and a new directory in `$out`.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH="$PWD/plugins/economics/src:$PWD"
uv run --no-project --python "$python" python qualification/dynamic_factor/reference.py
uv run --no-project --python "$python" python qualification/dynamic_factor/study.py "$data" "$out/trace.csv" > "$out/scores.csv"
```

Local CPython 3.13 on macOS, one numerical thread requested. The
protocol SHA-256 before the first score run was
`07c72e012b8b570e20725adaa65aa311b1ad9d4112895332d6d2ca5324de17d5`
(first 42 lines). The separate manual BuildBuddy target
`//qualification/dynamic_factor:reference` checks the synthetic gate
on Linux x86_64. The real-data run requires the external archives.

Regenerate the Linux wheel lock from this folder with
`uv pip compile --no-config --python-platform x86_64-manylinux_2_28 --python-version 3.13 --only-binary=:all: --generate-hashes --no-emit-index-url --no-header requirements.in -o requirements.txt`.
The statsmodels distribution declares BSD-3-Clause. The experiment
adds no production dependency or distribution permission. NumPy,
SciPy and other transitive wheels retain their own licenses, including
notices for bundled native libraries. Only aggregate scores and numerical
diagnostics are included. No model files or source observations are shipped.

[BuildBuddy synthetic gate](https://app.buildbuddy.io/invocation/4c13bfc6-948d-469e-ab4b-e4a5866f2d48)
passed in 3.5 seconds before the explicit block-network tag was added.
The [offline gate](https://app.buildbuddy.io/invocation/0edc130f-4607-43af-836d-cb984d6ef90d)
passed in 3.7 seconds after the tag was added. A separate Octave startup
test in that invocation failed before the subsequent native rebuild.
