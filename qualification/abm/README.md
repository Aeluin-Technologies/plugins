# Restricted ABM research profiles

These original drivers are outside the economics wheel. They are not
published services. The [license inventory](../license_economics.tsv)
records separate source observations. Before execution or distribution,
review all package, model, replication, binary, dataset, network-service
and combined-work obligations. A separate process supplies no legal finding.
Do not enable these profiles in production or grant arbitrary source access.

## Recovering historical inputs

The audited source is [CalibrateBeforeIT 0.1.0 at 66a442a](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/tree/66a442a01763d4b1a860d85441df26e1270ff972)
(AGPLv3 text). Its [retrieval](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/01a_download_zenodo_tables.jl)
points via the package to [the February Eurostat snapshot](https://doi.org/10.5281/zenodo.18610477).
Never download or unpack it from a plugin. A separate source admission is
required through Gateway and Intake including transport digest, safe
extraction, vintage, licenses, and attested Bronze references. Preserve the
raw snapshot and logs separately from the transformed tables.

The [preprocessing program](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/02_preprocess_raw_eurostat_tables.jl)
combines time partitions of FIGARO, unifies historical and current
unemployment, maps business demography and structural business statistics
to a common activity classification, and fills missing short rates in
selected non-euro countries. Its edits require a private working copy.
The separately admitted output is the input to `recalibrate.jl`, under
`data/010_eurostat_tables` relative to a clean working directory. Require
the exact source pin, full Julia dependency and artifact lock, and the two
approved Zenodo objects specified by the [native profile](../../plugins/economics/src/galadril_plugins/economics/abm/README.md).
Keep the snapshot read-only and deny network access. The driver hashes
every Parquet file, reconstructs the EA19 history and separate French and
Italian calibration objects with the package APIs, checks selected cells
independently, and reports paired four-quarter GDP differences against the
published release. Treat nonzero differences as revisions to investigate.
The source snapshot and its transformations are not proven to be identical
to the publication inputs.

### Audited imputation branches

The [calibration importer](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/src/import_calibration_data.jl)
contains several assumptions that matter for distributional analysis.

* Missing D11 wages receive sector compensation times the observed
  wage-to-compensation ratio for the year. Missing SAL_DC values receive
  100 employees after the conversion from thousands. The driver independently
  checks 2019 source coverage, conversion, retained cells, and both fallback
  formulas. It reports affected sectors and replacement values.
* Consolidated to unconsolidated corporate loans are interpolated from
  annual ratios when both series cover the requested years. Missing series
  can leave loans unconsolidated. Absent quarterly interest and government
  deficit observations can trigger annual fallbacks. Retain the native
  input-branch audit, including whether census levels were available.
* Farm counts and partially reported firm counts can be interpolated or
  extrapolated, rounded and floored at one. Sparse sectors can inherit
  assumed employees per firm. This affects employment concentration and
  sensitivity to the behavioral size threshold.
* French capital consumption is allocated using an EU20 sector profile
  and domestic production. Italian sector coefficients use the national
  source. For both countries a seven-country profile redistributes aggregate
  non-dwelling assets and dwellings are assigned to real estate. An already
  sectorized input does not establish that it was observed at sector level.
* [BeforeIT calibration](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/utils/calibration.jl)
  additionally clips negative intermediate inputs, sets selected product
  taxes to zero, floors productivities and forces each sector to retain a
  firm and each firm at least one employee in the scaled totals.

The [whole-archive qualification](../calibration/README.md#full-archive-protocol)
verified all 34 raw Parquet tables and independently reproduced 1,736
French and Italian enterprise counts. The agricultural holdings survey
did not reproduce the published counts. The fallback derived from
employment did. The unprojected native run reached the 900-second limit
after three classification stages. The [runtime diagnostic](../calibration/README.md#native-reconstruction-and-runtime-limit)
and [projected results](../calibration/README.md#projected-native-results)
show that the FR/IT reconstruction completed in 169.2 seconds using
quarterly unconsolidated loans. The accounting checks passed. Simulated
GDP differed by up to 1.445% from the paired release run despite the
same seed and scale. Country simulation alone cannot
validate upstream imputations. Combined redistribution remains unapproved.

## Financial reference and calibration search

`//qualification/julia:abcredit` uses the independently pinned
[ABCredit](https://github.com/bancaditalia/ABCredit.jl/tree/14d7d5a53c07142234b88812aadcad5464c9d628)
0.1.3 profile (AGPLv3 text). Its 100-step burn-in precedes the initial
observation and 1,000 simulated periods. Each output row contains real
output, combined capital- and consumption-firm debt, and the native bankruptcy rate. This is a separate
financial mechanism benchmark with no mapping to euros or national firms.

[Black-it](https://github.com/bancaditalia/black-it/tree/6577b3cc12d26be0eff1924694dd58ede7a5ae6e)
also carries AGPLv3 text. It separates sampling, simulation and loss
evaluation. For a future approved search, use a coarse bounded search over
the investment response, scoring the mean over a fixed seed set of
squared deviations in standardized growth, rationing and insolvency.
Estimate scales on the training sample only. Repeat the best candidates at
higher fidelity and on independent seeds. Withhold later vintages and
require a matched no-response benchmark. Reject objectives using incompatible
definitions of insolvency or unobserved rationing and avoid treating the
selected response as identified. The two released bundles alone do not
supply this objective's historical micro-targets. No Black-it optimization,
agent-level identification or fit is claimed.

Before the output run, independently require the change in total money
in the Grazzini specification with taxes and subsidies disabled to stay
within 1e-5 over 100 periods, matching the accounting control of the
[registered tree](https://github.com/bancaditalia/ABCredit.jl/blob/14d7d5a53c07142234b88812aadcad5464c9d628/test/stock_flow_consistency.jl).
The registered tree is `9e455600d59dfca343b8078a55b84dd72bc9a796`.
A later master revision retains the 0.1.3 label but changes the collector.
The AGPL license file hash is identical at the two revisions.

By default the raw research profile rebuilds FR then IT. A single optional
country code from the pinned engine's EU27 list selects one national job
instead. For Malta start both the country and area history in 2000. All
other jobs start both histories in 1996. Reject calendar misalignment,
missing 2019Q4 support and unresolved sector cells. No published comparison
is available here outside FR and IT. Independently validate the use of
national rates for non-euro countries and the EA19 external series before
interpreting the runs. This profile is separate from the closed FR/IT
proposal catalog.

## Single-node Ray acceptance protocol

Use the manual Linux x86_64 BuildBuddy target
`//qualification/julia:ray_ensemble`. This is an operator-owned, offline
research harness, outside the plugin and Vision tenant routes.
`requirements_lock.txt` projects Ray 2.59.0 and its base dependency closure
from the Galadril 05eb83fbb uv.lock. Each line retains Linux x86_64 and
portable wheel SHA-256 values for Python 3.13. Regenerate by following
the pinned `ray` package's required dependency edges recursively and sorting
the applicable wheel hashes. Do not mix in extra remote-client or dashboard
dependencies. No system cluster address, job submission endpoint or
external code is accepted.

Before execution require two independent FR jobs with seeds 1729 and 1730,
1:10,000 and four quarters, no rule or rate intervention. Each must run in a
separate worker process, report a full ledger-valid trajectory and return a
different final GDP from the other seed. Require the 1729 GDP index to
reproduce the serial result to eight decimal places. Record wall time as
test cost only. Distribution to multiple hosts, fault recovery, production
admission, revocation and speedup require separate qualification.

## Aggregate release check

Pipe the reviewed stdout of `//qualification/julia:beforeit` into
`export_paths.py` with the economics wheel on the Python path. The script
recognizes only the fixed FR and IT experiment matrix, checks every ledger
through `read_path`, rejects duplicate or incomplete arms and emits the
normalized CSV used by Studio. The [first run](https://app.buildbuddy.io/invocation/71b09d08-59cf-4607-ad52-ee19e7fcf4ee)
reproduced the packaged file byte for byte with SHA-256
`5dd2209748f5f3ad88a6ac838b64a5de23b1355f2ac7a7f6fbf0087321b384d4`.
This parser operates on already attested evidence. It does not authenticate
logs or support arbitrary seeds, countries or horizons.

[BuildBuddy 6620446b](https://app.buildbuddy.io/invocation/6620446b-38dd-4206-befc-8956d1f4329f)
passed `//qualification/julia:ray_ensemble` in 88.2 seconds. Two distinct
worker processes returned 99.64011511 and 100.04301520 respectively.
Shared memory capacity was 65,536,000 bytes so Ray used disk-backed object
storage. The test does not isolate native compute cost. Worker failures
cancel outstanding jobs. The private Ray session is shut down after the run
and Bazel's action boundary must clean up any residual processes. No external
result is committed on failure. Nothing here changes the Vision scheduler.

### Distributed parameter search

The expanded Ray target retains the two baseline jobs, checks both serial
indices and submits four more jobs. Each candidate uses the same two
seeds. The response cap takes the values 0, 1,250 and 2,500 basis points.
Only two single-CPU workers are admitted at a time. Each job starts an
independent Julia process and solves four quarters. The search compares
the first quarter, before changes in demand feed into later observations.
For each cap compute the mean over seeds of
`(desired investment / same-seed baseline desired investment − 0.9)²`.
Minimize this score, resolving ties toward the smaller cap. Reject missing
arms, nonpositive investment, inactive changes and a best score no better
than baseline. The 10% contraction is a **synthetic test target**. No
historical estimate, economic optimum or out-of-sample validation follows
from this grid. This experiment uses Ray directly and no Black-it solver.

[The six-job Ray test](https://app.buildbuddy.io/invocation/414d41f0-cf94-472c-afb1-d1fd8a3c4763)
passed in 279.0 seconds and reproduced both serial GDP indices.

| Cap (bp) | Desired investment, seed 1729 | Seed 1730 | Mean squared loss |
| ---: | ---: | ---: | ---: |
| 0 | 111843.305635 | 111468.970759 | 0.01000000 |
| 1,250 | 110948.463457 | 110584.908280 | 0.00847027 |
| 2,500 | 110053.621278 | 109700.845802 | 0.00706745 |

The grid selected its upper boundary. First-quarter aggregate investment
plans fell by only 1.6002% and 1.5862%, far short of the synthetic 10%
target. That cap applies to individual eligible firms and is attenuated by
their stress and exposure. Successful search execution therefore provides
no evidence that the rule can deliver the target.

## Separate European calibrations

The manual `//qualification/julia:eu27` research target uses **Oliver
Reiter, Steven Hoekstra, Adriano Meligrana and Aldo Glielmo, EuroStat
Tables for BeforeIT Calibration**, 19 February 2026,
[Zenodo 18698434](https://doi.org/10.5281/zenodo.18698434),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The 27 original
`XX_calibration_object.jld2` files are unchanged. The simulations and
diagnostics are new transformations. Check the original Eurostat and any
third-party conditions independently before reuse. Pin the two existing
French and Italian objects plus the 25 objects in `eu25.json`. Check
publication lengths and MD5 on initial capture and SHA-256 at every load.
No additional country is admitted to either plugin proposal.

Predeclare a baseline calibration per country at 2019Q4, followed by
four simulated quarters, seed 1729 and serial matching. Use 1:1,000 as
the primary exploration scale and 1:10,000 as a thinning sensitivity.
Retain all stock, employment and five quarterly ledger gates from the
[engine protocol](../../plugins/economics/src/galadril_plugins/economics/abm/README.md).
Require an exact calendar for the revised four-quarter real GDP benchmark.
Record the terminal simulated growth, retrospective growth, terminal
employment concentration, insolvency fraction and worst absolute ledger
gap for each path. Report individual failures and fail the complete test
if any path fails. Keep small countries in scope even when firm and worker
floors become binding. No missing-country replacement or averaging of the
national paths represents a coupled EU simulation. A shared origin and seed
do not establish comparable monetary regimes or trade shocks.

### National results

[BuildBuddy ff9cd872](https://app.buildbuddy.io/invocation/ff9cd872-01ee-465b-aab8-4b1a651d70a8)
**failed** after 210.4 seconds. Fifty paths passed individually and
four were rejected. Both Luxembourg (LU) and Malta (MT) had undefined
income discrepancies and negative infinite expenditure discrepancies in
both nominal and real terms. Their bank residuals remained finite. No
imputation, zero replacement or accepted trajectory is reported for them.

Growth columns below are percentages from 2019Q4 to 2020Q4. The revised
growth rates come from the same publication, including observations after
the origin. Firm counts refer to the simulated populations. MEUR units
and domestic currency differences do not enter these within-country ratios.

| Country | Firms 1:1,000 | Firms 1:10,000 | Growth 1:1,000 | Growth 1:10,000 | Revised growth |
| --- | ---: | ---: | ---: | ---: | ---: |
| AT | 546 | 90 | -0.614 | -2.831 | -5.078 |
| BE | 846 | 117 | -0.133 | 1.515 | -3.696 |
| BG | 463 | 83 | 6.046 | -3.191 | -3.092 |
| CY | 111 | 62 | -0.800 | 1.786 | -0.837 |
| CZ | 1,265 | 150 | 2.807 | 2.046 | -4.519 |
| DE | 3,595 | 371 | 0.702 | -2.394 | -2.039 |
| DK | 312 | 70 | 1.601 | -0.460 | -1.045 |
| EE | 130 | 62 | 14.312 | 0.138 | -0.946 |
| EL | 968 | 127 | -5.640 | 5.337 | -7.964 |
| ES | 3,668 | 382 | -0.439 | 0.454 | -8.995 |
| FI | 343 | 73 | -2.784 | 0.753 | -1.145 |
| FR | 4,569 | 470 | 0.045 | -0.360 | -3.959 |
| HR | 240 | 66 | 2.172 | -2.598 | -3.499 |
| HU | 887 | 120 | 0.006 | 1.729 | -3.032 |
| IE | 368 | 72 | -3.793 | 10.110 | 7.415 |
| IT | 4,537 | 467 | -0.232 | 0.238 | -5.515 |
| LT | 309 | 69 | -0.030 | 5.411 | 0.295 |
| LU | Rejected | Rejected | — | — | — |
| LV | 182 | 63 | 1.932 | 4.942 | -0.279 |
| MT | Rejected | Rejected | — | — | — |
| NL | 1,907 | 217 | -2.366 | -1.869 | -3.056 |
| PL | 2,467 | 267 | 2.768 | 2.118 | -2.297 |
| PT | 1,263 | 158 | -3.281 | 0.441 | -6.683 |
| RO | 751 | 105 | -6.521 | -5.171 | -2.514 |
| SE | 852 | 115 | 2.443 | -0.805 | -1.970 |
| SI | 204 | 64 | 4.381 | 6.481 | -4.067 |
| SK | 612 | 95 | 6.367 | 1.503 | -0.025 |

Giving each of the 25 matched countries equal weight, the mean absolute
growth error is **4.874 percentage points** at 1:1,000 and **4.003** at
1:10,000, against **3.358** for a zero-growth benchmark. Simulated growth
has the opposite sign from the revised series in 15 and 14 countries
respectively. The finer scale reduces absolute error in 12 countries.
The median absolute change in simulated growth across scales is 2.586
points and the maximum is 14.175 in Estonia. Terminal employment HHI
moves by a median absolute 0.01132 and at most 0.02319 in Finland.
The median absolute insolvency change is zero with a maximum of 2.892
percentage points in Cyprus. Maximum ledger residuals among accepted paths
are 5.821e-8 and 1.141e-8 respectively.

The 62-sector employment and firm floors are material in very small
simulated economies. At 1:10,000 Cyprus and Estonia each have exactly
62 firms. Even where all ledgers close, the scale changes concentration
and the interpretation of a firm. The comparison uses a single seed,
a revised vintage and a year with pandemic disruptions absent from the
baseline. It supplies neither a real-time forecast test nor evidence that
more agents uniformly improve forecast accuracy.

### Rejection diagnostic

Use `//qualification/julia:small_states` only to characterize the four
Luxembourg and Malta rejections in the EU27 test. Reconstruct the same
population, require the stock and employment checks and observe it at
initialization before the first transaction. Test whether any firm with
positive output has zero intermediate productivity and infinite initial
materials. Require that mechanism for every infinite materials observation,
negative infinite nominal GDP, the original NaN income and negative
infinite nominal and real residuals plus finite bank gaps within 1e-7.
Passing the diagnostic means that invalid states were reproduced and
rejected. It cannot count as a successful national path.

[The diagnostic passed](https://app.buildbuddy.io/invocation/68fe0c76-3480-4977-90e8-b4d703872e4c)
in 161.7 seconds. At both scales, Luxembourg sectors 3 and 10 and Malta
sector 2 each have zero intermediate inputs and zero other components of
model output. Sector numbers use the pinned, one-based 62-sector ordering.
The [calibration](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/utils/calibration.jl#L442-L468)
sets undefined intermediate productivity `beta_s` to zero but floors
labor productivity at 1e-6 and retains a firm and worker. Each affected
sector has exactly one simulated firm producing 1e-6. Its
[initial materials](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/model_init/init_firms.jl#L68-L79)
equal `Y_i / (omega × beta_i)`, which is positive infinity. The
[initial GDP calculation](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/utils/data.jl#L105-L130)
also divides by zero. GDP and operating surplus are already negative
infinity before any trade. This is separate from transaction rounding
at 1:100. Neither precision changes nor a larger sample resolve the
undefined economic coefficient. Reconsideration requires a documented
treatment of inactive sectors, including their input-output links, firm
and worker counts. No coefficient has been invented for these sectors.

## Inventory precision at 1:100

All six unmodified BeforeIT 0.6.0 trajectories at 1:100 failed the
per-quarter 1e-7 accounting requirement. The [full native
diagnostic](../../plugins/economics/src/galadril_plugins/economics/abm/README.md#numerical-follow-up-protocol)
also records a timeout for a combined precision experiment. The
[separate French and Italian tests](https://app.buildbuddy.io/invocation/c90d7111-c8e3-4947-bd46-655aebdebe5c)
passed in 161.2 and 176.4 seconds. Each first matched the complete French
1:10,000 baseline with the experimental wrapper in Float64. The sole
deliberate change for the new 1:100 runs was storing the supplier stock
buffer used during market matching in Quadmath Float128. Arithmetic
involving that buffer can also be promoted. Prices, capacity buffers,
saved aggregate series, and tolerances retained their ordinary types.

The following results cover seed 1729 and four quarters from 2019Q4.
The rule caps the investment response at 2,500 bp. The rate arm increases
the first quarter's policy rate by 25 quarterly bp. Each result passed
the original five accounting checks and the separate high-precision
turnover and central bank checks. The gap column gives the maximum absolute
value across those three additional checks and all four simulated quarters.
GDP is in native model units. Changes compare each terminal level with
the same country's high-precision baseline.

| Country | Firms | Arm | Maximum independent gap | Terminal real GDP | Change (%) |
| --- | ---: | --- | ---: | ---: | ---: |
| FR | 45,631 | Baseline | 2.8230715543031693e-9 | 610600.5566512863 | 0 |
| FR | 45,631 | Rule | 2.9976945370435715e-9 | 607185.5930774469 | −0.5593 |
| FR | 45,631 | Rate | 2.7066562324762344e-9 | 618777.1548297727 | +1.3391 |
| IT | 45,360 | Baseline | 6.111804395914078e-10 | 448722.3458342343 | 0 |
| IT | 45,360 | Rule | 4.0745362639427185e-10 | 445957.3469686926 | −0.6162 |
| IT | 45,360 | Rate | 7.8580342233181e-10 | 450536.70547549037 | +0.4043 |

The narrower discrepancy supports the stock arithmetic hypothesis for
these runs. A change in the exhaustion of a supplier can redirect trades
and random draws. No fine-scale identity of paths across precisions is
implied. Precision and population size both change relative to the coarse
runs. One seed cannot identify policy effects, rank granularities or
validate a forecast. The unmodified 1:100 profile remains rejected. The
new variant is confined to the numerical experiment.

## Heterogeneity, labor networks and financial stress

### Protocol before execution

Run `//qualification/abm:micro` in the same pinned offline native profile.
Use the unchanged [French and Italian published inputs](../../plugins/economics/src/galadril_plugins/economics/abm/README.md#provenance-and-limits)
and 2019Q4 origin. This analysis derives aggregate statistics from the
synthetic model. Eurostat and the publication authors bear no responsibility
for these transformations or their interpretation.

Cross France and Italy, 1:10,000 and 1:1,000, seeds 1729–1731, the native
and 2,500 bp adaptive rule, and a first-quarter policy rate change of
zero or +25 quarterly bp. Run four quarters for all 48 arms. Require the
same five quarterly ledgers and initial stock reconciliation as the main
test. Check identical starting microstates within each four-arm comparison.
For seed 1729 require the measured path in every arm to reproduce every
aggregate observation of an independent run through the regular entrypoint.
Reject a partial panel. Report means across three seeds and paired changes,
including the range of rate responses. These are sensitivity measurements,
insufficient for identification or a scale ranking.

* Compute the terminal Gini coefficient of active workers' disposable
  income, including unemployed workers and excluding inactive households
  and owners, and of employment across firms. Use the uncorrected population
  definition. Reject invalid or negative values and zero total mass.
* Track each synthetic worker's employer slot quarterly. Require unchanged
  ordered native worker and firm identifiers and exact equality of every
  firm's reported employment to its number of links. Reconcile hires from
  unemployment, separations into unemployment, unchanged links and direct
  switches to the employed population at each endpoint. Count switches
  across different principal products, and distinct directed origin and
  destination firm pairs used during the four quarters. Divide switches
  and cross-sector switches by the sum of prior-quarter employment over
  the four transitions. Count distinct routes per 1,000 initially employed
  workers. These are observed synthetic labor links. The package does not
  persist a bilateral supplier ledger in its ordinary output.
* At each quarter opening, count negative-deposit, negative-equity firms
  eligible for native refinancing. Independently compute the transfer out
  of bank equity and compare with the package refinancing function on a
  private copy before advancing the unchanged model. Count distinct slots,
  repeats and the terminal backlog separately. Report cumulative events
  per 1,000 slots and the signed bank equity charge relative to opening
  bank equity. Slots persist through refinancing. They do not identify
  continuing legal entities or observed business exits.
* Freeze high-debt membership at opening loans exceeding nonnegative
  deposits. Compare distinct refinancing incidence between groups.
  Track job growth separately for firms starting with at most ten simulated
  employees and for larger firms. Count job outcomes by employer slot,
  retaining refinancing recipients. Repeat the rate contrast conditional
  on the rule. Use the difference between conditional and native rate
  responses to check for interaction. No firm or worker identifier leaves
  the process.

**Scope of the opening comparison.** The driver compared the starting
firm employment, sectors, employer links, worker income, corporate
loans, cash and bank equity for exact equality. This covers the fields
in `opening` and leaves equality of every other agent state unverified.

### Reproducing the contrasts

The [native constructor](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/model_init/agents.jl)
starts a fixed population. The
[labor market](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/markets/search_and_matching_labour.jl)
updates `O_h` in place. Zero denotes unemployment in the active sample.
The endpoints cannot expose intermediate states during matching. For
example, a worker can be dismissed and rehired within a quarter.
[Refinancing](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/agent_actions/bank.jl#L124-L149)
takes place at the start of the next step. For each eligible slot the
bank's signed charge equals loans minus deposits minus the product of
the replacement loan ratio, capital price and capital. Terminal cases
will not incur that charge within this window. Published results never
link synthetic identifiers to observed households, nor to draws at
another scale.

Pipe the attested test stdout through
`uv run --no-project --python 3.13 python micro_report.py` from this
directory. `//qualification/abm:test_micro_report` checks the reducer.
Only rows tagged MICRO are accepted as data. The reducer checks design
completeness, identities of arms and metric bounds. It cannot verify
the authenticity of a log. The native runner separately checks model
accounts and population links.

The report gives the mean untreated endpoint, the mean and extrema of
the paired rate changes, the mean paired rule change and the mean
difference between the rate changes with and without the rule.
For GDP each change is a ratio to the corresponding untreated value
minus one. Other columns use subtraction in model units. Rates and
shares in the report are fractions, except where specified per 1,000.
Changed behavior can alter subsequent random draws, so a shared seed
does not ensure common shocks after initialization.

### Observed heterogeneity

[BuildBuddy 8ba88528](https://app.buildbuddy.io/invocation/8ba88528-4241-4e8b-b169-a7975783ae9f)
passed in 199.8 seconds. All 15 independent controls, 48 arms and 16 full
aggregate replays passed. The [report tests](https://app.buildbuddy.io/invocation/b1146651-3310-4ea1-bf92-1173502785d8)
also passed. The SHA-256 of the 48 MICRO rows in emission order, each
terminated by LF, is
`45bed79e416bc279a35e7f5a009b8de4e3b1ea9b714d5c8662000dcc9f1fe3f4`.
All 24 single-treatment terminal GDP changes reproduced the corresponding
[earlier three-seed output](https://app.buildbuddy.io/invocation/c4b073bc-f6bf-436e-9dd0-e4e2de4a2bd5)
exactly as binary64 ratios. That earlier combined run failed at 1:100.
Only its completed 1:10,000 and 1:1,000 observations enter this check.

The table reports three-seed means for the untreated trajectories.
Switches are per 100,000 prior employed worker-quarters. Routes are
per 1,000 initial jobs. All untreated switches crossed a product sector.

| Country | Scale | Income Gini | Employment Gini | Switches | Routes | Refinancings per 1,000 firms | Bank equity charge (%) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| FR | 1:10,000 | 0.17912 | 0.67569 | 0 | 0 | 8.511 | 0.771 |
| FR | 1:1,000 | 0.17860 | 0.75969 | 0.974 | 0.039 | 8.974 | 0.768 |
| IT | 1:10,000 | 0.22787 | 0.64063 | 0 | 0 | 0 | 0 |
| IT | 1:1,000 | 0.22704 | 0.71097 | 1.377 | 0.055 | 0 | 0 |

Increasing resolution raised the employment Gini by 0.0840 in France
and 0.0703 in Italy while the income Gini moved by less than 0.001.
At 1:10,000 the absence of observed untreated employer-to-employer moves
does not exclude flows through unemployment. At 1:1,000 the French
adaptive arm without a rate shock added 3.575 direct switches per
100,000 worker-quarters over its baseline. These rare counts do not
establish a stable transition network.

Across all arms French refinancings involved 4 of 470 or 41 of 4,569
slots depending on scale. The mean incidence among opening high-debt
slots was 0.928% and 0.982% in the respective untreated populations.
No lower-debt French slot or Italian slot required refinancing. No slot
was refinanced twice and no arm had a remaining terminal backlog. The
rate increase raised the French charge by an average of 0.0050 and 0.0067
percentage points of opening bank equity respectively while the number
of refinancings stayed fixed. The sample cannot explain bankruptcy risk
in a country where the event count is zero.

### Matched policy and investment responses

The GDP columns show percentage changes at quarter four. Brackets give
the range across seeds. The interaction is the rate response with the
adaptive rule minus the response with ordinary behavior, in percentage
points. The two job columns give the change in four-quarter job growth
in percentage points caused within the simulation by the rate arm
relative to the native baseline, grouped by initial firm size.

| Country | Scale | Rate only | Rate conditional on rule | Interaction | ≤10 jobs | >10 jobs |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| FR | 1:10,000 | +0.133 [−0.672, +0.665] | −0.484 [−0.796, +0.033] | −0.618 | +0.001 | −0.045 |
| FR | 1:1,000 | +0.799 [−0.008, +1.328] | +0.597 [−0.014, +1.349] | −0.202 | −0.041 | +0.774 |
| IT | 1:10,000 | −1.017 [−1.685, −0.612] | −0.864 [−1.197, −0.263] | +0.153 | 0.000 | −0.902 |
| IT | 1:1,000 | −0.213 [−0.658, +0.148] | +0.547 [−0.247, +1.203] | +0.760 | +0.065 | −0.207 |

Only the coarse Italian rate response retained its sign across all
three draws with and without the adaptive rule. The finer Italian mean
changed sign after adding the rule, and both seed ranges include zero.
This cannot establish a monetary transmission effect. The ten-worker
threshold is fixed in simulated units, so differences across resolutions
can reflect changed stratum membership. The analysis covers an employment
network. Supplier transactions, individual energy use, realized export
exposure and causal estimates of firm decisions remain unobserved.
