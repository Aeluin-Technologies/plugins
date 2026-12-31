# Forecasts

## Pre-experiment protocol

Forecast the quarter-on-quarter percentage change in seasonally and calendar adjusted real GDP. The pure numerical boundary accepts a contiguous aligned information set. Never infer publication time from reference period. Release filtering, revisions, geography, seasonal adjustment and schedule checks belong upstream. Keep the two evaluations separate.

* Eurostat FR and fixed EA21, snapshot from SDMX receipts. Start 2001Q1. Expanding origins 2015Q1–2025Q4, targets no later than 2025Q4. Recompute all parameters per origin. Include industrial production percentage change m/m, HICP percentage change y/y and unemployment rate. Use two common monthly observations at h=0 and quarterly means through the origin at h=1–8. This deliberately simulates missing data on **revised** series, and cannot measure historical availability or vintage performance. Hold 2026 for a latest case study through 2026Q3 with one common Q4 month.
* ECB [Real-Time Database](https://www.ecb.europa.eu/press/pr/date/2010/html/pr100119.en.html), moving euro area. Replay GDP and working-day and seasonally adjusted industrial production as of each quarter end at UTC, same origins. Respect Replace and Delete timestamps. Use the longest common contiguous current prefix up to three months, require all history from 2001Q1, score against first available RTD GDP growth (including denominator at the same vintage). Skip and count inadmissible cases. For h=1–8 use the latest complete quarter preceding the current nowcast quarter as origin. This measures RTD availability, which may lag a national release.
* Compare each of DFM, MIDAS, bridge and stacked MF-BVAR at h=0 and VAR and BVAR at h=1–8 against last growth and OLS AR(1) with intercept. For BVAR use 500 draws, seed 0, arithmetic mean point. Require lower RMSE than **both** baselines by geography and horizon, also report bias and MAE. Compare empirical CRPS against deterministic persistence and require 80–100% coverage of central 90% interval. Inspect 2020Q1–2021Q4 stress targets separately. Retain all failures. These are exploratory criteria without significance or multiplicity claims. No institutional benchmark implied.

## Supplemental protocol (after primary replay, before extension fits)

On the same revised FR and EA21 snapshots, fit the quarterly systems through 2026Q3. Check VAR(1) eight-step forecasts and Cholesky impulse responses against statsmodels VAR at absolute tolerance 1e-8. Estimate an exploratory 5% one-quarter Growth-at-Risk regression on lagged unemployment and compare the minimized pinball loss against a SciPy HiGHS linear program at tolerance 1e-8. This allows nonunique coefficients. Use one-quarter GDP paths for panel BVAR, TVP-VAR, threshold VAR (threshold zero on lagged growth) and FAVAR (GDP plus the first principal component of all three aggregates). Locate a single GDP mean shift trimming eight observations at each end. Require finite paths and an interior split as execution checks only. These supplementary estimates have no model-selection role.

## Scope and estimators

All fits use float64. One lag means one quarter except within a monthly
state equation. Rows are chronological. All monthly columns must share a
contiguous prefix of one to three months. A missing earlier month prevents
use of a later release. The common-prefix design discards some news when
different indicators arrive out of sequence. Singular unregularized
designs fail. In-sample standardization uses population standard deviations
and excludes new monthly observations. None of the forecasts identifies
a causal effect.

* Bridge. Forecast the monthly tail with separate centered AR(1) fits,
  then regress GDP on quarterly averages and an intercept.
* DFM. Use the leading standardized monthly principal component to estimate
  loadings, AR(1) factor dynamics and diagonal observation variances
  (floor 1e-8). Run the scalar Kalman filter forward, project missing
  months, then regress GDP on the quarterly mean filtered factor. This is
  a two-stage factor bridge. A single observed indicator nearly collapses
  to the ordinary bridge. See [DynamicFactorMQ](https://www.statsmodels.org/stable/generated/statsmodels.tsa.statespace.dynamic_factor_mq.DynamicFactorMQ.html)
  for an alternative with joint EM and explicit flow aggregation.
* MIDAS. Fit four normalized monthly lag weights proportional to
  exp(theta × lag), lag zero at the last available month. Choose a common
  theta on {-1, -0.5, 0, 0.5, 1} by training residual sum of squares. Each
  quarterly regression row ends at the same within-quarter month. The
  initial incomplete window is omitted.
* VAR. Include a constant. Estimate recursive SVAR impacts by lower
  Cholesky decomposition of degrees-of-freedom corrected residual
  covariance. Variable order encodes contemporaneous exclusion assumptions.
  Responses are conditional on that assumption. No sign restrictions,
  causal validation, stationarity constraint or unstable-root clipping.
* BVAR. Standardize variables and use a zero-mean matrix-normal prior with
  row precision 1 for intercepts and 4 for lag coefficients. Innovation
  covariance has an inverse-Wishart prior with identity scale and k + 2
  degrees of freedom for k variables. Direct independent posterior draws
  via Bartlett decomposition propagate parameter and innovation uncertainty.
  The panel stacks within-country transitions and uses separate intercepts,
  common slopes and covariance, and independent innovations given parameters.
  France is part of EA21, so their independence is implausible. The pooled
  example below is a computational exercise.
* Mixed-frequency BVAR. Stack all three monthly blocks and GDP in one
  quarterly vector. Condition its one-step multivariate Student prediction
  on the available monthly prefix using the conditional mean formula.
  There is no latent monthly GDP series. Compare the [state-space approach
  of Schorfheide and Song](https://www.minneapolisfed.org/research/working-papers/realtime-forecasting-with-a-mixedfrequency-var).
* FAVAR adds one standardized-panel principal component to the VAR.
  TVP-VAR uses discounted recursive least squares after eight initialization
  observations, with default discount 0.97 and a random-walk projection.
  Threshold VAR fits two separate lagged regimes and propagates a
  zero-innovation path. The break scan minimizes split residual sum of
  squares without a significance test. Growth-at-Risk minimizes asymmetric
  absolute loss at the vertices of a single-predictor quantile regression,
  bounded at 256 training pairs. The earliest minimizer in enumeration
  order resolves ties.

## Release semantics

Call `forecasts.releases.refresh(country, observations, cutoff, previous)`
within the authorized worker with complete approved FR or EA21 observation
history. The previous bulletin is optional trusted in-process state bound
to the same execution, caller, model versions and data scope. Never
deserialize it from an untrusted request. Recheck authorization before
every call and discard state at revocation. No scheduler, credential
management, publication or cross-tenant storage lives here.

The SDMX selector enforces acquisition and available publication clocks.
The update aligns all four approved profiles from 2001Q1 through the latest
complete GDP quarter. Missing history fails closed. It computes a **GDP-only**
eight-step path via `selection.outlook` when growth changes, and refreshes
the four nowcasts when aligned history or available monthly data change.
An empty prefix clears nowcasts, and a duplicate event preserves the
estimates. Each return records current evidence digests, cutoff, last GDP
quarter and the models actually recomputed. The multivariate BVAR in the
evaluation below uses additional quarterly indicator means and produces
different results from the GDP-only worker path.

## Results and limitations

See [qualification and exact reproduction](../../../../../../qualification/economics/README.md),
the [snapshot pins](../../../../../../qualification/economics/receipts.csv),
[Eurostat scores](../../../../../../qualification/economics/eurostat.csv) and
[ECB scores](../../../../../../qualification/economics/rtd.csv). Both CLI
outputs matched the recorded forecasts after adding the exclusion for
targets first published before the decision, even if subsequently withdrawn.
The independent check reconstructs the sample and metrics but calls the
same candidate estimators.

The two revised panels produced 3,056 paired rows and 316,000 growth
draws. All 40 point and 16 density comparisons passed in aggregate.
Only eight point comparisons and no nowcasts beat both baselines outside
2020–2021. Stress coverage ranged from 25% to 62.5%. The unrestricted AR
benchmark can be explosive after a break. At h=8 its French RMSE was
63.35 percentage points, versus 4.75 for persistence and 3.44 for BVAR.
These aggregate scores do not establish deployment readiness.

The ECB RTD replay retained ten of 44 decisions, yielding 380 rows and
40,000 draws. Only five of 20 point and five of eight density cells passed.
With one monthly predictor, bridge and DFM RMSE both rounded to 0.262
percentage points versus 0.289 for AR and 0.620 for persistence. At h=1,
BVAR RMSE was 0.730. The 34 omissions, shared h=0 and h=1 target quarter
and moving geography prevent a direct comparison with the revised exercise.

### 2026Q4 statistical case study

Eurostat public snapshots acquired by 2026-12-30 22:46:07 UTC, including
estimated observations, GDP through 2026Q3 and one common month (October).
Units are percent q/q. BVAR uses 500 draws and a central 90% empirical
interval. The point nowcasts have no interval. Duplicate refreshes produced
no new fit. These are exploratory plugin estimates, without endorsement
by the source institutions.

| Geography | DFM | MIDAS | Bridge | MF-BVAR | Quarterly BVAR | 90% interval |
|---|---:|---:|---:|---:|---:|---|
| FR | 0.247 | 0.848 | 0.693 | 0.612 | −0.391 | [−2.348, 1.481] |
| EA21 | 0.201 | 0.550 | 0.399 | 0.487 | 0.009 | [−2.110, 2.054] |

In the supplementary run, maximum absolute VAR forecast and recursive
response discrepancies versus statsmodels 0.15.0 were 1.78e-15 and
1.39e-16. The largest Growth-at-Risk objective discrepancy versus SciPy
1.18.1 HiGHS was 3.56e-15. Both mean-shift scans selected 2020Q3.
The following figures are computational checks with no held-out ranking.

| Geography | TVP-VAR | Threshold | FAVAR | Panel posterior mean | Growth-at-Risk 5% |
|---|---:|---:|---:|---:|---:|
| FR | −0.704 | −0.383 | 0.272 | −0.353 | −1.006 |
| EA21 | −0.008 | 0.409 | −0.203 | 0.103 | −2.042 |

To repeat, use `evaluation.quarterly(snapshot.history(2026 * 4 + 3))`
for each geography in table order. Compare `var(panel).forecast(8)` and
`.responses(8)` to `VAR(panel_array).fit(1)` methods
`forecast(panel_array[-1:], 8)` and `orth_ma_rep(8)`. For the LP, pair
each quarterly mean unemployment rate with **next** quarter growth.
Minimize 0.05 sum(u) + 0.95 sum(v) subject to
growth = intercept + slope × unemployment + u − v with nonnegative
u and v and free coefficients. Evaluate the fitted line at zero and one
to recover the plugin objective and use the final unemployment rate for
the reported tail. The reference solvers are local research comparators
outside the runtime dependency graph.

## Worker proposal

`galadril_plugins.economics.nowcast.nowcast(data, {})` runs the four
current-quarter estimators without fitting the separate quarterly outlook.
Supply `area` (FR or EA21), `as_of` (ISO timestamp with offset) and four
named captures. Every capture contains `snapshot` (original UTF-8 SDMX-CSV
text, preserving line endings), `sha256` (lowercase hexadecimal digest of
the original bytes) and `acquired_at` (ISO timestamp with offset).
The host must authorize the captures. Matching a caller-supplied digest
alone does not authenticate a source.

| Field | Eurostat profile | Input |
|---|---|---|
| gdp | NAMQ_10_GDP | Quarterly SCA chained volume in 2020 million euros |
| industry | STS_INPR_M | Monthly SCA industrial production index, B–D |
| prices | PRC_HICP_MINR | Monthly total HICP index |
| unemployment | UNE_RT_M | Monthly seasonally adjusted percent of active population |

The cutoff determines the target quarter in UTC. The latest GDP quarter
must be the previous quarter. Require continuous training data from
2001Q1, with earlier levels for differences. Incomplete reference periods
and captures dated after the cutoff are rejected. Compare the unzoned
dataset update stamp as UTC against acquisition as a conservative check.
Keep one or two consecutive completed common months, starting at the first
month of the current quarter. Abstain if none is available or a model
produces nonfinite growth or implies nonpositive GDP. A proposal returns
all four point estimates, common coverage, origin, target, unit, cutoff
and per-flow receipts without raw rows. Running this handler on the four
pinned captures reproduced every 2026Q4 nowcast in the case study.
