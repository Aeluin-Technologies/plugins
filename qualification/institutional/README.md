# Spring Commission forecasts versus an annual BVAR

**All four comparisons are inconclusive.** Only twelve of eighteen planned
forecast pairs were eligible under the [protocol](PROTOCOL.md). The
European Commission's archived projections have lower matched RMSE than
both the BVAR and persistence in all four cohorts. The small number of
observations and the effect of the 2020 shock prevent a general ranking.

| Area | Target | Matched/planned | Commission RMSE | Persistence RMSE | BVAR RMSE | BVAR CRPS | BVAR 90% coverage |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| France | Same year | 4/7 | 0.229 | 4.813 | 4.921 | 2.665 | 75% |
| France | Following year | 4/6 | 4.821 | 5.655 | 5.592 | 3.684 | 50% |
| EA20 | Same year | 2/3 | 0.471 | 2.169 | 0.937 | 0.722 | 100% |
| EA20 | Following year | 2/2 | 0.522 | 1.972 | 0.651 | 0.596 | 100% |

Errors are percentage points of annual real GDP growth. The
[full results](results.txt) include each matched target, forecast,
subsequent estimate, scores and exclusions. For example, in Spring 2020
the Commission projected −8.248% French growth for 2020. Persistence
predicted +1.315% and the BVAR +1.685%. The Spring 2021 estimate was
−8.115%. The Commission could respond to news in 2020 while both
statistical benchmarks use only completed calendar years through 2019.

## Interpretation and comparability

Each match uses the same archived origin edition, geographic definition,
target year, volume transformation and subsequent estimate. Both model
inputs stop before the two projected levels. The target's denominator
also comes from the same vintage as its numerator, including when both
levels are Commission projections. A change of reference year across
editions never leads to dividing levels across price bases. A same-year
target is a partial-year forecast. The BVAR takes one annual step from the
last complete year for this target and two for the following year.

The [protocol](PROTOCOL.md) was fixed before fitting with SHA-256
`250b78d13c6db721f8c066db8ceec032cf67ec6dc2537f9291583227acabdc99`.
The original [AMECO replay](../../plugins/economics/src/galadril_plugins/economics/outturns/README.md)
had already exposed 2023–26 outcomes. This exercise cannot claim a blind
holdout. It adds earlier archives and applies stricter origin eligibility.

The eligibility clock is the close of the listed release day. ZIP member
dates **cannot prove** that every byte in today's archive was available
then. A GDP chapter modified after the listed date disqualifies the
entire origin. Retain its historical estimate for the later outcome,
explicitly as archived. The internal information cutoff used by Commission
forecasters and their other inputs are unobserved. Publication-day access
and contemporaneous model execution remain unverified. These results
support an edition-matched retrospective comparison only. No latest-only
series, synthetic vintage, later release or third-party projection enters
the model history.

## Inputs

European Commission, DG ECFIN, [AMECO spring archives](https://economy-finance.ec.europa.eu/economic-research-and-databases/economic-databases/ameco-database/ameco-archive_en).
Capture times are UTC. The [archive hashes](sources.sha256) must match
before any ZIP member is opened. File size limits are 13 MB per archive,
1 MB for the nested 2022 GDP ZIP and 4 MB per uncompressed GDP chapter.
No members are extracted to disk. Keep raw inputs outside the repository.

| Archive | Listed date | AMECO6.TXT modified | Captured UTC | Forecast origin |
| --- | --- | --- | --- | --- |
| [2019.zip](https://economy-finance.ec.europa.eu/document/download/2dbfb168-f2f9-43b8-bfb7-c6efa0e4da88_en?filename=ameco_spring2019.zip) | 2019-05-07 | 2019-05-03 | 2026-12-31 00:26:59 | France |
| [2020.zip](https://economy-finance.ec.europa.eu/document/download/e6e8f547-0d9b-40f6-b9d8-98d11b502696_en?filename=ameco_spring2020.zip) | 2020-05-06 | 2020-04-30 | 2026-12-31 00:27:18 | France |
| [2021.zip](https://economy-finance.ec.europa.eu/document/download/17372dca-211c-42b6-9a1d-89559b985d23_en?filename=ameco_spring2021.zip) | 2021-05-12 | 2021-06-01 | 2026-12-31 00:27:19 | Excluded |
| [2022.zip](https://economy-finance.ec.europa.eu/document/download/c5be576e-fbea-45f3-98a5-3cf59d16d70a_en?filename=ameco_spring2022.zip) | 2022-05-16 | 2022-05-30 | 2026-12-31 00:27:02 | Excluded |
| 2023.zip | 2023-05-15 | 2023-05-12 | 2026-12-30 23:12:28 | France, EA20 |
| 2024.zip | 2024-05-15 | 2024-05-15 | 2026-12-30 23:12:43 | France, EA20 |
| 2025.zip | 2025-05-19 | 2025-05-26 | 2026-12-30 23:12:44 | Excluded |
| 2026.zip | 2026-06-03 | 2026-06-02 | 2026-12-30 23:12:30 | Outcomes only |

The [2023–26 download links](../../plugins/economics/src/galadril_plugins/economics/outturns/README.md#provenance-and-boundaries)
identify the same captures. The 2025 origin has only a same-year planned
target because no following-spring 2027 estimate was available. The EA20
series is fixed at twenty countries. Earlier monetary union compositions
are excluded. The [Commission reuse notice](https://commission.europa.eu/legal-notice_en)
covers EU-owned content under CC BY 4.0 unless otherwise indicated.
Third-party rights may apply. All growth, projections by the BVAR,
benchmark errors and scores are our calculations. No source ZIPs are
redistributed or endorsement implied.

## Offline verification

With all eight pinned files in AMECO_DIR, run from the plugins repository
using the approved environment. The recorded run used CPython 3.13.15
and NumPy 2.5.4.

```sh
export PYTHONPATH=plugins/economics/src
uv run --no-project --python 3.13 python -m unittest qualification.institutional.test_comparison
uv run --no-project --python 3.13 python -m qualification.institutional.study "$AMECO_DIR"
uv run --no-project --python 3.13 python -m qualification.institutional.verify "$AMECO_DIR"
```

The independent check rebuilt the panel by named year columns using
floating-point differences instead of Decimal ratios. It verified all
12 admission keys, the forecasts and estimates and 6,000 GDP simulations
within 1e-9 absolute tolerance. Both passes use the same public BVAR
estimator. This checks alignment and input reconstruction, without
independently validating the estimator. Tests also vary the institutional
projection cells and outturns and compare empirical CRPS against the
direct pairwise definition.
