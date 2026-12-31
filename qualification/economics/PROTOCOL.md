# Independent economics protocol v1

Freeze before inspecting outcomes. Report every evaluated cell, exceptions and
missing comparisons. Thresholds are prospective engineering and descriptive
screening decisions, with no claim of statistical significance or authority
to publish. A changed data window, estimator, tolerance or criterion needs a
new named run. Keep the original result. No tuning on evaluation observations.

## Quarterly forecast panel

Primary exercise uses FR and EA20 quarterly real GDP growth in percent
(100 times the change relative to the preceding quarter). Train on available
history starting 2001Q1. Expand by one quarter from 2015Q1 through 2025Q4,
retaining only targets through 2025Q4. At h=0 observe the first two months
of the current quarter and GDP through the previous quarter. At h=1…8
use quarters through origin inclusive. Evaluate persistence and OLS AR(1)
on the same information set. Include DFM, MIDAS, bridge and mixed-frequency
BVAR for nowcasts, BVAR for projections. Never substitute a later release for
an unavailable value. On final revised data these are pseudo-out-of-sample
experiments only. Require source hashes, release timestamps no later than
decision, as-of alignment including transforms and a separately identified
truth release for any real-time claim. Exclude institutional comparisons
without matching forecast vintage, territory, horizon, unit and truth.

Require exactly matched origins, finite observations, one truth per target
and no duplicate predictions. Stratify by country, variable, horizon and
target quarter regime (2020Q1–2021Q4 stress, otherwise regular). Report
sample size, MAE, RMSE and signed mean error (forecast minus observed).
Point screen per aggregate country-variable-horizon passes only for RMSE
strictly below both baselines. Regime cells diagnose instability. For BVAR
use seed 0, 500 paths. Compute empirical CRPS as mean absolute distance
to truth minus half mean pairwise distance with replacement. Report
closed central 90% interval coverage with linear empirical quantiles.
Density screen requires coverage in [0.8,1] and mean CRPS strictly below
the point mass persistence CRPS. Density and point decisions are separate.
Overlapping horizons, regime sample size and multiple comparisons preclude
a general ranking. Do not select weights from this holdout.

## Dynamical systems and replication

* Verify zero and nonzero impulses separately, normalized units and sign,
  finite results, steady-state feasibility and original equation residuals
  (absolute maximum 1e-10 on normalized deterministic cases). Require
  independent accounting checks, including energy costs and capital timing.
  In the energy model require invariance to doubled price at zero energy
  share and impact log-output elasticity -eta/(1-eta) within 1e-10.
* For linear systems compare independent direct solutions or analytic
  responses at 1e-9 absolute plus 1e-8 relative. Check singular and unstable
  cases fail where the equations require uniqueness or stability. For
  input-output tables check normalized material balances and the scalar
  multiplier 1/(1-a). For QPM check steady baseline and superposition when
  constraints do not bind. Preserve deviations. Do not infer identification,
  determinacy, parameter stability or empirical validity from residuals.
* For replication require source/version, parameter mapping, initialization,
  units, exact shocks and reference series fixed in advance. Compare every
  period with the linear-system bounds above for equivalent deterministic
  double-precision solvers. Stochastic comparisons require paired input
  streams or a separately frozen Monte Carlo uncertainty protocol. Missing
  source, incompatible equations, absent reference or unresolved rights
  mean unverified. Never pass a paper replication using synthetic inputs.
* For Python–Julia compare equivalent workloads only after numerical
  agreement. Record CPU, OS, threads, versions, input digests, precision,
  method and stopping conditions. Separate cold process, precompilation,
  first call, warm repeats and recompilation after one coefficient change.
  Report median and range over at least five independent processes with ten
  warm calls each, CPU seconds, wall time, peak RSS and packaging, transfer
  and storage bytes separately. Missing measurements stay missing.
