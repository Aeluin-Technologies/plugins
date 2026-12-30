# French quarterly GDP replay from OECD monthly editions

Prospective protocol extending qualification/economics/PROTOCOL.md v1.
Use OECD STES revisions v4.0 FRA GDP volume in national currency and
production volume excluding construction (index). Keep the original edition
month as the only historical availability evidence. Never infer an exact
publication instant. Use both snapshots for the **second** month following
each origin quarter at the start of the third month. This approximates a
historical information set from published monthly snapshots and excludes
any later revision. It cannot prove contemporaneous acquisition by Galadril.
Do not mix vintages within a transform. Require positive complete levels
from 2000Q4 and December 2000 through the origin. Exclude an origin with
missing inputs, flagged breaks or already observed targets. Report all gaps.
Check each target against the earliest captured OECD edition containing
the target with its predecessor, distinct from an INSEE flash release.
Require this edition to follow the forecast edition.

Apply v1 to 2015Q1–2025Q3 origins, horizons 1–8 ending by 2025Q4,
including persistence, AR(1), VAR and BVAR with the shared settings.
Additionally test the QPM GDP projection from 40 historical levels, using
each adjacent pair of forecast levels for growth (last observed for h=1).
No h=0 comparison as the current quarter's second monthly output is not
expected by this cutoff. Horizon counts quarter steps after the last
observed GDP, so h=1 predicts a quarter already underway. Report per-horizon
RMSE, MAE, signed bias, and BVAR empirical CRPS and 90% coverage.
Use the v1 aggregate point and density acceptance criteria. No pooling with
other countries, revised-only forecasts or institutional claims.

Before scoring, a coverage check showed the second-month editions often
lack the final industrial month. Retain the original experiment and run
a separate third-month protocol with the same exclusions, models and
metrics. Its cutoff is the first day of the following quarter. Thus h=1
is a backcast of the just-ended quarter, still prior to the first
captured target. Neither protocol estimates calendar lead time from h.

Separate nowcast protocol, frozen after the two quarterly runs. For each
third-month edition with all required quarterly inputs use exactly the
first industrial production change of the quarter under prediction, or
skip if unavailable. Compare DFM, MIDAS, bridge and mixed-frequency BVAR
to persistence and AR(1) on the same first-available GDP truth as h=1,
using the same point screen. Label these rows h=0 and index them by
target quarter, 2015Q2 to 2025Q4, in line with the shared nowcast API.
At this cutoff the target quarter just ended. These nowcasts are backcasts.

## Provenance and replay

Source: OECD [Short-term economic statistics revisions](https://data-explorer.oecd.org/vis?df%5Bag%5D=OECD.SDD.STES&df%5Bid%5D=DSD_STES_REVISIONS%40DF_STES_REVISIONS&df%5Bvs%5D=4.0).
The two unmodified public CSV captures each contain 310 distinct editions.
They reside outside the plugin. The application consumes approved captures
offline. No operator credentials, licensed archive redistribution or live
Intake qualification are implied.

| OECD request | Acquired UTC | Rows | SHA-256 |
| --- | --- | ---: | --- |
| [gdp.csv](https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/FRA.Q.B1GQ_Q.XDC._T.?startPeriod=2000-Q4&endPeriod=2025-Q4&format=csvfile) | 2026-12-30T22:52:01Z | 16199 | `963cddf927ffc296775632a2efbecfad02c245ba5a4c0168a190bc7eca030720` |
| [industry.csv](https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES_REVISIONS@DF_STES_REVISIONS,4.0/FRA.M.PRVM.IX.BTE.?startPeriod=2000-12&endPeriod=2025-12&format=csvfile) | 2026-12-30T22:52:11Z | 48173 | `b9770ae49911f25e0b2bca0b2ec2f8e7e426ea3ab98e75583b789df562ad85b0` |

EDITION is part of the SDMX observation dimensions. Publication instants
and individual revision identifiers are unavailable. The series have no
adjustment code in the response. No seasonal adjustment is inferred or
applied. We keep the original precision and base metadata and calculate
percentage changes within an edition. The August 2025 industrial snapshot
flags May 2015 as B and so lacks a usable input. The first missing input
for each rejected origin is recorded in `Experiment.gaps`. The two
edition maps `origins` and `truths` retain the historical evidence.

For these exact hashes, with the economics wheel and qualification
dependencies in the active environment, run from the plugins repository.
Set OECD_DIR to the directory holding both files. The independent scorer
rejects changed source bytes. Fresh downloads may contain additional
editions or a different row order. For new evidence, pass actual capture
instants to `parse_archive` and register a separate run.

```sh
for cohort in SECOND THIRD NOWCAST
do
  uv run --no-project --active python qualification/economics/produce.py "$cohort" "$OECD_DIR" > "$cohort.jsonl"
  uv run --no-project --active python qualification/economics/editions.py "$cohort.jsonl" "$OECD_DIR" "$cohort" > "$cohort.csv"
done
```

## Historical results

Independent replay matched all 1,887 forecast rows. The complete scores
including failures, regime splits, bias, MAE, RMSE, coverage and CRPS are
in `qualification/economics/oecd_{second,third,nowcast}.csv`.

* SECOND retained 8 of 43 origins (295 predictions). At h=1 the QPM
  scored 1.017 percentage points RMSE versus persistence 1.126 and AR(1)
  1.150. BVAR missed the point screen at 1.212 despite 87.5% interval
  coverage and passing the density screen.
* THIRD retained 43 of 43 (1,580 predictions). At h=1 QPM and BVAR scored
  3.538 and 4.618 versus persistence 6.003 and AR(1) 7.099. VAR scored
  6.473, failing the screen. In regular quarters AR(1) scored 0.219,
  beating both QPM (0.226) and BVAR (0.500). Crisis observations strongly
  influence aggregate comparisons.
* NOWCAST retained only 2018Q2 and 2021Q4 (12 predictions). Four models
  beat both baselines in this tiny sample. No reliable ranking follows.

Different cutoffs change cohort composition. Comparing raw scores across
these panels cannot identify the benefit of waiting for another edition.

**Support failure.** In THIRD the 2020Q2 origin at h=8 gives −1622.11%
for AR(1) and −397.89% for VAR. Across THIRD nine point forecasts and
eleven BVAR draws are at or below −100%, implying nonpositive real GDP.
These unbounded growth models retain those failures in their scores.
Passing a comparative screen does not establish a valid economic density.
