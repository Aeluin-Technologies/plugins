# BeforeIT qualification protocol

Each replication uses a freshly initialized population, one seed and one country. The qualification harness reuses a single isolated Julia process.
Run the two native 2010Q1 starting states (AT and IT) first. Reproduce the AT
path under the same seed. Next calibrate FR and IT separately at 2019Q4
(last calendar year before the pandemic) from the two fixed Zenodo bundles.
Run four quarters with seed 1729, serial matching, Float64, one BLAS thread.
For each country compare 1:10,000 and 1:1,000. At each scale compare default
decisions with an adaptive investment response capped at 2,500 bp and with
a one-quarter 25 bp rise in the quarterly policy rate. Hold initial seed,
quarter and bundle constant in a comparison. The rule must alter desired
investment and subsequent real GDP beyond 1e-10 relative. Zero strength
must reproduce the native path. These are engineering checks, insufficient
for a claim of forecast skill, neutral thinning or a causal policy effect.

At initialization compare aggregate firm loans, cash, employment and
household deposits to initial conditions. At *each* observation require
positive finite GDP, valid concentration and insolvency statistics, and
absolute discrepancies at most 1e-7 in native model units for production
versus income, nominal and real expenditures, central and commercial bank
balance sheets. Reject any violating quarter, including offsetting errors.
Report concentration of employment and of sector input requirements,
insolvency incidence, rationing, changed decisions, GDP and shock response.
Compare growth from the initial level to the same bundle's later real GDP,
a retrospective diagnostic only. This vintage is revised and includes
future observations. Never treat this exercise as real-time validation.

Independently run ABCredit's original 1,000 worker, 100 consumption-firm,
20 capital-firm example with seed 1729. Require deterministic replay and
finite, positive aggregate output after burn-in. Keep distinct units,
timelines, financial conventions and authorization profiles.

## Native execution and evidence boundaries

Use the repository's isolated BuildBuddy target
`//qualification/julia:beforeit` following [the profile
instructions](../../../../../../qualification/julia/README.md). Project.toml
records direct dependencies. Require the matching offline source and native
artifact lock for this experiment. Keep the executable, LOAD_PATH,
depot, project preferences, and the two ABM_FR and ABM_IT files out of user
control. Preferences are especially sensitive because BeforeIT evaluates
configured numeric types. The process must have no network access or tenant
secrets. Digest checks assume immutable, pre-admitted files. JLD2 is
deserialization of reviewed Julia objects, unsafe for arbitrary uploads.

`simulate.jl` takes exactly the six decimal or country arguments returned by
`Simulation.arguments()`. For example, FR 10000 1729 4 2500 25 specifies a
French trajectory with a 25% maximum deferral and a +25 bp quarterly rate
shock. The first stdout line echoes the job after the engine version. The
remaining TSV records are ordered as quarter then the fields of
`Observation` in declaration order. `read_path` checks the echo, period
count, sign, finiteness, population, shares and per-period ledger residuals.
Diagnostics and the input audit go to stderr. Keep the full population in
the engine. No agent identifier, state or transaction is an ESKG fact.
Workers simulate synthetic populations with no correspondence to individual
firms or people.

`economics.algorithm.beforeit_rule` proposes `AdaptiveRule` from integer
`response_bps` in 1…5000. The optional `contribution` projection for
`economics.algorithm.beforeit_scenario` accepts this closed proposal alongside
country, denominator, seed, quarters and rate_shock_bps. No projection
means native behavior. The result is a `SimulationRun` request with decimal
GOL integers. `ScenarioProposal.simulation()` converts that request to the
native domain. These handlers neither run Julia nor authorize it. The host
must independently bind the contributor, installation, scoped inputs,
release, revision, review, resource budget and current grants. Reject a
revoked rule before execution and before releasing any result. An unchanged
schema or a matching echo cannot establish those checks.

`ensemble` expands a bounded, reproducible factorial experiment. Each
scenario is an independent job, with a distinct admission and cancellation
lifetime. Preserve the seed axis for paired comparisons. Population sizes
change the number of random draws, so matching seeds does not imply matching
individual shocks. The 1:10,000 and 1:1,000 workloads are development and
exploration respectively. Reserve 1:100 for routine ensembles after
qualification, 1:10 for detailed studies, and 1:1 only for justified research
with a separately reviewed resource budget. The public SDK does not yet
route this native workload through a sealed Ray worker. There is no direct
plugin-side scheduler or subprocess fallback.

## Behavioral hypothesis and measurements

Only the model subtype `Adaptive` specializes the native firm planning
method. The standard plan is computed first. After refinancing, leverage
pressure equals nonnegative debt divided by debt plus nonnegative deposits
(with a floating-point floor). Average this pressure with a binary indicator
of unmet prior credit demand. Update each firm's stress halfway toward the
new signal from an initial zero. Firms with at most ten simulated employees
or previously unmet demand reduce desired replacement investment by

```
(response_bps / 10000) × stress × (1 + exposure) / 2
```

Exposure is the clipped sum of the sector's D35 intermediate input share
(row 24 of the 62-sector concordance) and its share of total export demand.
They are sector proxies, not individual energy use or export propensities.
All other firms retain their original plan. Realized orders, matching,
employment, credit, inventories, income and taxes follow the native engine.
The stress process is a hypothesis, with no identified behavioral coefficient.
A fixed simulated-employment threshold is intentionally scale-sensitive.

Employment HHI sums squared firm employment shares. Intermediate HHI sums
squared supplier-sector shares of implied intermediate needs, computed from
sector production, intermediate productivity and the fixed input coefficient
matrix. It captures changes in sector demand concentration, not observed
bilateral links. Insolvency is the fraction with both negative deposits and
negative equity immediately before native refinancing at the next step.
Rationing is the fraction of all firms receiving less than requested.
Deflator is nominal over real GDP. Income, nominal and real residuals use the
same accounting definitions as the [upstream
tests](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/test/accounting_identities.jl)
but never sum errors over time. Initial agent populations are separately
reconciled to calibrated national stocks and sector employment.

## Provenance and limits

Use [BeforeIT v0.6.0](https://github.com/bancaditalia/BeforeIT.jl/tree/f1fea1d4e6ab02f9240074895557207392f2a470)
(registered tree `89883031d74b3e89c3a462ba6dca4fc83e7ca4bd`).
The reference states are distributed in its data directory.
FR and IT inputs come from Oliver Reiter, Steven Hoekstra, Adriano Meligrana
and Aldo Glielmo, [EuroStat Tables for BeforeIT Calibration](https://doi.org/10.5281/zenodo.18698434),
19 February 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
The source files are unmodified. National calibrations and simulations are
derivatives for research. Verify underlying Eurostat conditions separately.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| FR_calibration_object.jld2 | 953830 | a70364feddddc3e0e1e242657f89d6e4ca1668581e518c7aa85225e1a4dd4e9b |
| IT_calibration_object.jld2 | 960134 | ad637ada0095d9e3a20106818e39806b8a13dac963ff557761302671fbb4d37b |

Both files matched the repository MD5 metadata on acquisition. The 27
national objects in this record are independent inputs. This profile admits
only FR and IT. The [calibration
source](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/tree/66a442a01763d4b1a860d85441df26e1270ff972)
is a separate audit pin. The published bundles do not attest production by
this commit. See [restricted reconstruction](../../../../../../qualification/abm/README.md)
for raw-table limitations, imputations and ABCredit. BeforeIT's own license
is Apache-2.0. WeightVectors 0.1.1 declares GPL-3.0-or-later. These facts
do not establish permission to redistribute the combined code, data,
reference states, Julia runtime or native artifacts.

[Poledna et al.](https://doi.org/10.1016/j.euroecorev.2022.104306)
motivates the open-economy accounting benchmark. [BeforeIT](https://arxiv.org/abs/2502.13267)
provides the actual numerical model, matching and extension mechanism.
[CANVAS](https://www.bankofcanada.ca/2022/12/staff-working-paper-2022-51/)
motivates joint analysis of heterogeneity and production networks. This
exercise does not reproduce Canadian microdata. The [Hommes–Poledna
euro-area study](https://www.econstor.eu/handle/10419/273824) is a distinct
modeling target. A coupled implementation must first reconcile bilateral
FIGARO flows, eliminate intra-area exports and imports on consolidation,
align financial counterparts, and share a single monetary rule. Separate
country engines with exogenous area aggregates cannot establish those
properties or be summed into such a model.

## First execution

[BuildBuddy 71b09d08](https://app.buildbuddy.io/invocation/71b09d08-59cf-4607-ad52-ee19e7fcf4ee)
passed the native and proposal differential in 90.4 seconds and the separate
ABCredit control in 35.3 seconds. These are test durations. The reference
2010Q1 states contained 624 AT firms and 2,332 IT firms. Four-quarter real
GDP moved from 72,422 to 74,336.78 and from 396,922.20 to 401,940.92
respectively. The AT replay agreed exactly. Across the printed reference,
native, adaptive and shock paths the largest absolute discrepancy in the
five accounting tests was 4.046e-8 or less.

[Aggregate trajectories](paths.csv) retain the 60 national observations
from these twelve paths. Each arm's own 2019Q4 level is indexed to 100,
rounded to eight decimal places. Insolvency shares have ten decimal places.
The French 1:10,000 scenario generated through both SDK proposal handlers
matched the directly specialized native path. In its final quarter 441 of
470 synthetic firms changed their investment decision. Zero-strength
specialization matched the native baseline in every country-scale pair.

| Country | Scale | Firms | GDP growth % | Absolute error pp | Employment HHI | Supplier HHI | Insolvent % | Rationed % | Rate effect % | Rule effect % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| FR | 1:10,000 | 470 | −0.360 | 3.599 | .01596 | .03271 | .213 | 17.074 | +.665 | +.428 |
| FR | 1:1,000 | 4,569 | +0.045 | 4.004 | .00394 | .03270 | .224 | 16.278 | −.008 | −.887 |
| IT | 1:10,000 | 467 | +0.238 | 5.753 | .01077 | .02817 | 0 | .107 | −.755 | −.989 |
| IT | 1:1,000 | 4,537 | −0.232 | 5.283 | .00601 | .02816 | 0 | .033 | +.148 | −.922 |

Growth is cumulative to 2020Q4. Last-quarter treatment effects divide
treated GDP by native GDP and subtract one. Concentration, insolvency and
rationing are means over the four simulated quarters. Revised same-bundle
growth was −3.959% in France and −5.515% in Italy. All simulations missed
the pandemic contraction substantially. The zero-growth comparator had
smaller absolute error than the French 1:1,000 and Italian 1:10,000 runs.
The rate effect reversed sign in both countries and the rule effect reversed
in France across scales for this seed. This precludes declaring fidelity
neutrality. These are single-seed comparisons.

Both input audits found quarterly interest and deficit records, sector
wages and assets, both census counts, no clipped negative intermediate
inputs and **no corporate debt consolidation ratio**. The resulting credit
diagnostics may include intragroup lending.

## Follow-up protocol

After observing sign changes, add independent seeds 1730 and 1731 to the
same two scales and both countries. Report means, minima and maxima over
all three seeds for growth and the paired terminal rate and rule effects.
A range spanning zero fails directional robustness. Include one separately
reported 1:100 sensitivity run per country with seed 1729 because the size
threshold is scale-sensitive. Limit that workload to one live population,
four quarters and three arms per country. Keep the same accounting tolerance.
Report an accounting or resource failure without extrapolating from smaller
populations. The fine run is a sensitivity probe, not a regular forecast.

### Three-seed results and failed fine-scale qualification

[BuildBuddy 56d0093e](https://app.buildbuddy.io/invocation/56d0093e-645c-4d0b-b6cb-70f29ca81089)
completed 36 trajectories at 1:10,000 and 1:1,000, then **failed** on the
French native arm at 1:100. Estimates below give means [minimum, maximum]
in percent for seeds 1729–1731 over four simulated quarters. These ranges
are descriptive, with no nominal coverage.

| Country | Scale | Growth | Rate effect | Rule effect |
| --- | ---: | ---: | ---: | ---: |
| FR | 1:10,000 | +0.448 [−0.360, +1.660] | +0.133 [−0.672, +0.665] | −0.673 [−2.034, +0.428] |
| IT | 1:10,000 | +0.496 [−0.329, +1.579] | −1.017 [−1.685, −0.612] | +0.161 [−0.989, +1.358] |
| FR | 1:1,000 | +0.367 [+0.045, +0.748] | +0.799 [−0.008, +1.328] | −0.784 [−1.455, −0.010] |
| IT | 1:1,000 | +0.185 [−0.480, +1.268] | −0.213 [−0.658, +0.148] | −0.421 [−1.148, +0.807] |

Both intervention effects fail the directional criterion in three out of
four country-scale groups. At 1:100, nominal and real residuals reached
1.2569944e-7 and 1.2456439e-7, and central bank imbalance 1.0011718e-7.
The nominal discrepancy is about 2.06e-13 of initial French GDP, small
relative to turnover but still above the absolute gate. A small ratio does
not prove a rounding cause. Do not promote 1:100.

To prevent a failed high-resolution case from obscuring other measurements,
`//qualification/julia:multiseed` now owns the three-seed cohort, and
`//qualification/julia:fine` checks all six 1:100 arms. Both enforce 1e-7.
At high resolution independently compare supplier sales plus imports to
intermediate purchases, investment and final uses before final-use taxes.
Sum the stored individual Float64 levels and their price products in 128-bit
BigFloat arithmetic and recompute the central bank ledger. This separates
loss in final aggregation from discrepancies already present in matching
or earlier state updates. It cannot recover digits lost in transactions.
Each failing path stops at its first violation. Any rejected arm fails
the high-resolution test.

### Ray replication

[BuildBuddy 6620446b](https://app.buildbuddy.io/invocation/6620446b-38dd-4206-befc-8956d1f4329f)
passed the isolated [single-node Ray
test](../../../../../../qualification/abm/README.md) in 88.2 seconds.
Two independent worker processes returned French 1:10,000 terminal GDP
indices of 99.64011511 and 100.04301520 for seeds 1729 and 1730. Both
reproduce the serial cohort to eight decimal places. Ray fell back to
disk-backed object storage. No scaling or throughput inference follows.
This tests operator-driven placement only. Tenant execution remains closed.

[BuildBuddy 01d60f03](https://app.buildbuddy.io/invocation/01d60f03-ce6d-49f4-995b-938c85aa4c99)
([test invocation](https://app.buildbuddy.io/invocation/6a56fee2-2b4d-4722-a6c1-7b63645e47e4))
passed the independent three-seed cohort in 86.0 seconds. **All six
1:100 arms failed.** The table reports the first rejected quarter, signed
nominal GDP discrepancy, independently recomputed nominal turnover gap,
and the turnover gap divided by seller receipts.

| Country | Arm | Quarter | Native gap | Recomputed gap | Relative gap |
| --- | --- | ---: | ---: | ---: | ---: |
| FR | Native | 2 | 1.2570e-7 | 1.2581e-7 | 9.137e-14 |
| FR | Rule | 2 | 3.0757e-7 | 3.0744e-7 | 2.270e-13 |
| FR | Rate | 2 | 1.1630e-7 | 1.1615e-7 | 8.437e-14 |
| IT | Native | 1 | 1.1953e-7 | 1.1960e-7 | 1.151e-13 |
| IT | Rule | 1 | 1.4171e-7 | 1.4178e-7 | 1.366e-13 |
| IT | Rate | 1 | 1.1953e-7 | 1.1960e-7 | 1.151e-13 |

The discrepancies remain in the stored buyer and seller records even
under higher-precision summation. Changing the precision of the final GDP
report alone cannot reconcile the ledgers. Repeated subtraction from
supplier stock during matching is a candidate source requiring a separate
experiment. No residual is booked as an adjustment.

### Numerical follow-up protocol

Keep the native 1:100 failures above. In a separate experiment replace
only the temporary stock available during each good's matching by a wider
number. Reuse the native initializer, sampler, trading procedures, final
aggregation and all ledgers. The control implementation with Float64 buffers
must reproduce the original 1:10,000 French baseline exactly. Then use
Quadmath 1.1.0 Float128 buffers on all six high-resolution arms at the
same seed, origin and four-quarter horizon. Require every original gate
and independent 128-bit nominal, volume and central bank residuals at most
1e-7 per quarter. Report the path-specific maximum and terminal GDP.
A positive result isolates a numerical mechanism for this experiment.
It does not repair the unmodified package or qualify economic responses.

[The combined numerical test](https://app.buildbuddy.io/invocation/96a5aa5e-66e6-4b04-8691-d214d0745aba)
exceeded the 500-second Julia subprocess budget. No arm was accepted
from that invocation. Run `//qualification/julia:widened_fr` and
`//qualification/julia:widened_it` separately. Each retains the exact
French Float64 replay, each country's complete set of arms, the accounting
limits, and the same process budget.

Both separate precision tests [passed](https://app.buildbuddy.io/invocation/c90d7111-c8e3-4947-bd46-655aebdebe5c)
with the largest independent discrepancy 2.9977e-9 across all six
1:100 arms. See the [complete diagnostic](../../../../../../qualification/abm/README.md#inventory-precision-at-1100).
The unmodified 1:100 paths remain rejected.
