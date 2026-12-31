# Nested point combination check

**All 16 country-horizon comparisons were inconclusive.** Only 336 of
632 planned predictions could be paired with both components. The
[registered protocol](PROTOCOL.md) requires at least 80% availability
per aggregate comparison. Availability ranged from 48.8% to 58.3%.
The [complete scores](results.csv) retain failures and sparse counts.
Neither the exercise nor its measurements qualify a production selector.

## What failed

The single-series BVAR fitted through 2020Q2 produced quarterly GDP
growth values at or below −100%. Across 500 paths, the counts of
invalid values at horizons 5, 6, 7 and 8 were 35, 77, 130 and 197 in
France and 8, 39, 68 and 98 in EA21. Earlier steps had none.
The [selection guard](../../plugins/economics/src/galadril_plugins/economics/selection.py)
withheld the full eight-step forecast. It also checked the complete
eight-step simulation for each inner fit. That same invalid history
remained in the rolling calculation through the last evaluated origin.
This is a different specification from the multivariate BVAR in the
[forecast exercise](../economics/README.md).

Each geography had one invalid fit and 22 withheld origins from
2020Q2 through 2025Q3 inclusive. Each lost 148 of 316 planned cells,
including 21 of 64 stress targets and 127 of 252 regular targets.
No additional combination was lost to insufficient history or
indistinguishable components. Sampling failure explains the exclusions.
The same solver, data and seed were used in the independent check.
The accepted points, intervals and estimated weights all agreed with
independent aggregation and a constrained minimum found by bisection
to 1e-9 absolute tolerance.

On the 21 available origins per horizon, only France at h=6 and EA21
at h=7 beat both components by aggregate RMSE. The one-quarter RMSE
in France was 1.911 percentage points for the combination, 1.881 for
persistence and 2.534 for the BVAR. EA21 values were 1.901, 1.891
and 2.180 respectively. Availability depends on model outcomes, so
these matched errors do not estimate performance on omitted dates.
No alternative window or seed was fitted after observing the result.

## Reproduction

The protocol SHA-256 before fitting was
`21a6fd3d4fa77ab09238494ef8b2780d64985523cd6e0148e91e90b445d7236f`.
The local run used CPython 3.13.15 and NumPy 2.5.4. Supply the archived
Eurostat GDP file identified in the protocol, outside the checkout.
From the plugins repository in the approved environment, run

```sh
export PYTHONPATH=plugins/economics/src
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
uv run --no-sync python qualification/selection/nested.py "$gdp" > "$out/selection.csv"
```

The replay writes invalid histories and excluded origins to stderr.
In the CSV, counts and mean BVAR weight repeat across component rows.
Only the combination receives a comparison decision. MAE, RMSE and
forecast-minus-observed bias use percentage points. The bounded tests
are available as `//qualification/selection:test_nested` in BuildBuddy.
