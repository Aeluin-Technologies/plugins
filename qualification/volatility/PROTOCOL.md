# Volatility and Growth-at-Risk protocol v1

Freeze before running any volatility model or tail scores. Earlier aggregate
BVAR evaluation results are known. This is a separate exploratory evaluation
without parameter or distribution selection on the test data.

## Information sets

Quarterly seasonally adjusted real GDP growth in percent, one step after
the last GDP observation. Train from 2001Q1 through each expanding origin
from 2015Q1 to 2025Q3. Score 2015Q2 to 2025Q4 inclusive. Require 43
decisions per cohort and keep cohorts separate.

* Eurostat FR and fixed EA21 [four revised captures](../economics/receipts.csv).
  Use the qualified GDP, production, HICP and unemployment series through
  each origin. This pseudo-out-of-sample exercise uses later revisions.
* France [OECD third-month protocol](../../plugins/economics/src/galadril_plugins/economics/vintages/README.md).
  Reuse the monthly editions, releases, first captured truths and coverage
  checks. Evaluate against GDP growth as first observed in these archives.
  This is a backcast of an ended quarter, not evidence of contemporaneous
  operation, an INSEE flash estimate or a three-month lead.

## Forecasts

* Fit AR(1) with intercept and Gaussian GARCH(1,1) by Arch 9.0.0 maximum
  likelihood. Use unscaled percentage data, deterministic starting
  procedure from the package, tolerance 1e-8 and at most 500 iterations.
  Forecast the conditional mean and variance analytically. Exclude optimizer
  failures, nonfinite results, nonpositive variance/intercept, negative ARCH
  or GARCH weights and persistence at or above 1 minus 1e-8. Treat estimates
  on the persistence boundary as failed stationary fits. Check mean and
  variance against the one-step recursion within absolute tolerance 1e-7.
  Record convergence, warning categories and excluded dates.
* Existing plugin Growth-at-Risk quantile regressions at 5% and 95%.
  Predictor is lagged quarterly average percentage growth of monthly
  industrial production, pairing each quarter's predictor with the next
  quarter's GDP growth. Use only fully observed training pairs. The
  prediction uses the last available predictor. Retain crossed quantiles
  as failed forecasts, with no sorting or clipping.
* Existing plugin BVAR with the same quarterly vectors as the corresponding
  one-step qualification, 500 paths and seed 0. Take the linear empirical
  5% and 95% quantiles. The simple baseline is the pair of equally defined
  empirical quantiles of historical GDP growth. The models differ in
  covariates, so these are operational comparisons, not a pure test of the
  volatility equation.

## Decision criteria

Score all four forecasts on the intersection of valid dates per cohort.
Report 5% lower-tail pinball loss and breach count (strictly below the
quantile), upper-tail breaches, central 90% coverage including boundaries,
mean width and mean interval score (width plus 20 times distance outside).
Also report the longest consecutive lower-tail breach run, resetting across
excluded dates. Separate all, 2020–21 stress and regular target quarters.
Require for each candidate all 43 valid forecasts, lower mean pinball and
interval score than the historical baseline on paired dates, at least
80% paired coverage and 1 to 4 paired lower-tail breaches. Retain incomplete
and failed results. These screens are descriptive. Two expected tail events
per cohort provide little power to diagnose calibration or dependence.
No monetary policy or investment recommendation follows.
