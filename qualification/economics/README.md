# Independent economics qualification

These are offline research checks. The scripts do not install plugins or
grant an approval. Keep the workbook, provider archives and forecast paths
outside the repository. No endpoint is contacted by the checks.

## Scope of verification

[Protocol v1](PROTOCOL.md) was recorded before inspecting experimental
outcomes. Its SHA-256 is
`3c73b01caecf3aa28300952a0e9812bfe4a911d7f4823d362254112453a72eb6`.
The [EA21 amendment](EA21.md) preceded fitting and the [RTD exercise](RTD.md)
uses a separate geography. See the [forecast](../../plugins/economics/src/galadril_plugins/economics/forecasts/README.md)
and [French edition](../../plugins/economics/src/galadril_plugins/economics/vintages/README.md)
protocols for the information sets. All scores concern quarterly real GDP
growth in percent. All sample sizes count forecasts for one model and
horizon. The stress regime covers targets in 2020–2021.

The plugin produces forecasts in `produce.py`. Independent scripts
reconstruct histories, release order, withdrawals, transforms, decision
dates, exclusions, first-release denominators, point benchmarks and
scores from the same raw archives. They call the same numerical estimators
for the candidate forecasts. QPM trend and growth transformations use
independent regression and log differences. Reproduction checks all
5,323 rows, including 543,500 BVAR growth draws. Matching requires the
exact design, labels, draw order and counts and numerical agreement
within the larger of 1e-9 absolute and 1e-8 relative. An altered sample
cannot silently substitute for a registered run. Estimator correctness
requires additional evidence.

See [rolling origins](https://otexts.com/fpp3/tscv.html)
and the [empirical CRPS definition](https://scoringrules.readthedocs.io/en/latest/generated/scoringrules.crps_ensemble.html).
A passing point cell beats persistence and AR(1) on aggregate RMSE.
A passing BVAR density cell beats deterministic persistence on mean
empirical CRPS and covers at least 80% with its central 90% interval.
Empty decisions mean comparator, inapplicable metric or regime breakdown.
Cells with no observations are absent. No multiplicity adjustment, causal
effect, decision recommendation or model selection follows.

## Recorded outcomes

| Cohort | Eligible dates | Rows | Point cells passing | Density cells passing |
|---|---:|---:|---:|---:|
| [Eurostat revised FR and EA21](eurostat.csv) | 44/44 per geography at h=0 | 3,056 | 40/40 | 16/16 |
| [ECB moving euro area](rtd.csv) | 10/44 | 380 | 5/20 | 5/8 |
| [OECD France, second month](oecd_second.csv) | 8/43 | 295 | 7/24 | 6/8 |
| [OECD France, third month](oecd_third.csv) | 43/43 | 1,580 | 16/24 | 8/8 |
| [OECD France, first production month](oecd_nowcast.csv) | 2/43 | 12 | 4/4 | — |

* On revised Eurostat data, only 8 of 40 point candidates beat both
  benchmarks outside the stress regime. None of the eight nowcast cells
  do. Stress coverage ranges from 25% to 62.5% despite aggregate coverage
  of 81.4% to 92.9%. Revised historical series do not support real-time
  skill claims.
* ECB admits 2017Q4, 2018Q2–Q4, 2021Q4, 2022Q4 and all of 2023.
  Other decisions lack full history or a current industrial signal.
  Bridge and DFM pass at h=0 with practically identical forecasts on
  one indicator. BVAR passes the point screen only at h=4, VAR only
  at h=5 and h=8. Both h=0 and h=1 predict the decision quarter with
  different information. This is a replay of archived release times.
* In the OECD third-month exercise, BVAR and QPM pass at all horizons
  while VAR fails at all horizons. With second-month data BVAR fails
  every point comparison. The samples differ, preventing attribution
  of the change to release timing. The separate one-month indicator
  backcast has only two targets, 2018Q2 and 2021Q4. It does not qualify
  a model for deployment. Monthly editions do not attest an exact
  publication time or historical acquisition by Galadril.

## Economically impossible growth

All five archived exercises retain the raw statistical results, including
failures. A quarterly growth rate of −100% or lower implies nonpositive
real GDP from a positive preceding level. **16 of 5,323 point predictions
and 11 of 543,500 BVAR growth draws violated this condition.** All arose
at the 2020Q2 origin. Counts below refer to individual horizon values,
so several violations may belong to one simulated trajectory.

| Cohort | Geography and model | Horizons | Violations | Minimum growth |
|---|---|---|---:|---:|
| Eurostat revised | FR AR(1) | 5–8 | 4 points | −379.157% |
| Eurostat revised | EA21 AR(1) | 6–8 | 3 points | −219.533% |
| OECD third month | FR AR(1) | 4–8 | 5 points | −1,622.114% |
| OECD third month | FR VAR | 5–8 | 4 points | −397.886% |
| OECD third month | FR BVAR | 5–8 | 1, 2, 3 and 5 draws respectively | −540.036% |

The ECB paired exercise and the two other OECD panels had no such values.
The retained errors enter every applicable score without clipping or
dropping rows. In particular, all eight OECD third-month BVAR density
screens passed despite the eleven impossible draws. Large benchmark
errors also affect relative RMSE. These comparisons cannot establish
economic admissibility. For inference, [selection.py](../../plugins/economics/src/galadril_plugins/economics/selection.py)
rejects nonfinite or out-of-support growth history and sampled BVAR
values in the univariate outlook, including rolling weight estimation.
That guard does not change the independent historical exercises or
establish support for other estimators.

## Reproduction

The five offline unit test targets are available as
`//qualification/economics:all` under the repository BuildBuddy configuration.
The archive replays below require the separately held captures.

The local run used CPython 3.13.15, NumPy 2.5.4, SciPy 1.18.1 and
Pydantic 2.14.1 on macOS. Run from the plugins repository with the
approved environment. Supply the archived Eurostat and ECB files in
`$data` with [receipts.csv](receipts.csv) and the two OECD files
in `$fr` (see French edition protocol). File names and SHA-256 pins
are checked in the independent replay. Live URLs can change. A missing
historical capture blocks exact reproduction. Supply a separate empty
output directory in `$out`.

```sh
export PYTHONPATH=plugins/economics/src
q=qualification/economics
uv run --no-sync python -m unittest discover -s "$q"
uv run --no-sync python "$q/produce.py" eurostat "$data" > "$out/eurostat.jsonl"
uv run --no-sync python "$q/replay.py" "$out/eurostat.jsonl" "$data" > "$out/eurostat.csv"
uv run --no-sync python "$q/produce.py" ecb "$data" > "$out/rtd.jsonl"
uv run --no-sync python "$q/vintages.py" "$out/rtd.jsonl" "$data" > "$out/rtd.csv"
for timing in SECOND THIRD NOWCAST
do
  uv run --no-sync python "$q/produce.py" "$timing" "$fr" > "$out/$timing.jsonl"
  uv run --no-sync python "$q/editions.py" "$out/$timing.jsonl" "$fr" "$timing" > "$out/$timing.csv"
done
uv run --no-sync python "$q/replication.py" "$workbook"
```

The independent replay prints excluded dates on stderr. These SHA-256
values identify the local JSONL files. Floating-point libraries may
affect the last digits and therefore the exact bytes.

| File | SHA-256 |
|---|---|
| eurostat.jsonl | b73fdf61899608c2eb62219eecd76fdcfc4533e334ce6b99aeaf9ce53c60b8c9 |
| rtd.jsonl | b07c7545fe9066f17b46e68118462f39674026ca770311a3416cc0b365dad8f1 |
| SECOND.jsonl | c05928f553cb806aafb3bb9c8e79baccdb7d8958235b38c8ef951b72bf240110 |
| THIRD.jsonl | dc7d835b6378fb3a5d64c241fa2cff185e5751be8c83470bded56f20ad3f1b4f |
| NOWCAST.jsonl | 4b70462f07d7fc595d76434babf0fe3319a4ef7c72b60cb36efc6431abae5d69 |

## Model checks

* [Smets–Wouters 2003](../../plugins/economics/src/galadril_plugins/economics/dsge/README.md)
  uses the pinned MMB `EA_SW03_rep_results.xls` workbook and its policy
  rule. The script reads only the known first sheet, including five
  compressed pairs of numeric cells. All 123 responses agree within
  the predeclared 0.000051 rounding bound. Maximum absolute differences
  are 0.000049030 for four-quarter inflation, 0.000046237 for the gap
  and 0.000049768 for the annualized rate. This checks one monetary
  experiment against rounded output. It does not establish parity
  between full precision solvers or replicate parameter estimation.
* Energy tests pass 18 parameter combinations over 24 quarters for a
  doubled import price, capital propagation and accounting at 1e-10.
  Monetary tests pass closed-form New Keynesian impulses and QPM
  three-equation residuals under two policy responses. Household checks
  pass resource and price restrictions across RANK, TANK and both HANK
  variants and a one-period constrained-share sensitivity calculation.
* French domestic demand propagation agrees with 100 production rounds
  at 1e-10. All 30 conditional annual debt ratios agree with the
  geometric solution at 1e-12. These checks use the plugin's aggregate
  table. They do not independently reconstruct its raw FIGARO cells.
* Institutional forecast matching, external solver parity, calibration
  identification and full systems performance remain outside this
  evidence. The [Julia workload](../julia/README.md) has its own protocol.
  Its [follow-up](../julia/README.md#follow-up-timing-protocol) met the
  five-process minimum with ten warm calls per process summarized separately.
  All 135 paired scalar evaluations agreed exactly. Actual transfer and
  storage charges remain unmeasured.

## Prospective snapshot

Run `uv run --no-sync python qualification/economics/prospective.py "$data"`
against the four hashes in [receipts.csv](receipts.csv). At 2026-12-30
22:46:07 UTC, the last complete GDP quarter was 2026Q3. The next-quarter
projections below use percent change from the previous quarter. Only one
common month was available for the monthly calculation.

| Area | Persistence | Bayesian AR (central 90%) | Bayesian weight | Combined Q4 | Combined 2028Q3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| France | -0.241 | 0.498 (−2.009, 2.953) | 0.518 | 0.142 | 0.358 |
| EA21 | 0.391 | 0.299 (−2.212, 2.735) | 0.793 | 0.318 | 0.359 |

| Area | DFM | MIDAS | Bridge | Mixed-frequency BVAR |
| --- | ---: | ---: | ---: | ---: |
| France | 0.247 | 0.848 | 0.693 | 0.612 |
| EA21 | 0.201 | 0.550 | 0.399 | 0.487 |

The interval applies only to the quarterly Bayesian model. Weights fit
16 historical targets per horizon within a single release. Future releases
are needed for scoring. Keep these outputs separate from the dated
[INSEE revisions](../insee/README.md) and [ALFRED pairs](../alfred/README.md).
