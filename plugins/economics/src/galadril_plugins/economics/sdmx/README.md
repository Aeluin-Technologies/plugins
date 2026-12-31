# Eurostat acquisition and replay

Qualification plan (defined before parser evaluation). Freeze the downloaded
SDMX-CSV and SDMX-ML with UTC capture completion and SHA-256. For each flow,
compare every value, flag, geography and period to an independent DictReader
projection. Require exact decimal equality, no duplicate key, all codes in
the corresponding DSD, zero results immediately before capture, full results
at capture, deterministic replay after input permutations. Reject conflicts,
unavailable versions, malformed periods, structure drift, unexpected codes,
untrusted XML declarations and over-budget payloads. Treat Eurostat's LAST
UPDATE as a dataset attribute only. This experiment evaluates decoding and
availability, never the predictive skill of a forecast.

## ECB real-time database protocol

Predeclare historical replay checks on the two official RTD histories.
For every change instant, compare all available values against an independent
forward event replay. Require exact agreement with decimal-to-float conversion.
Check removal at VALID_TO, reinstatement only at the subsequent VALID_FROM,
order independence and rejection of duplicate/conflicting changes. Measure the
first available RTD vintage per period, never infer an original press release.
Keep acquisition time separate. A retrospective vintage experiment asks what
the archive records for a historical date, not what the local host had acquired.

## Usage and interpretation

The sole Bronze path belongs to [Intake via the private adapter](../acquisition/README.md).
The decoders have no transport, tenant, publication or storage authority. Resolve
grants, isolate state per authorized source and pin the original bytes with
trusted capture timestamps outside this package. The SHA-256 values below are
local research receipts from file completion times in UTC. They identify
downloads, not independently signed releases.

```python
from galadril_plugins.economics.sdmx import (
    as_of,
    data_structure,
    parse_eurostat,
    parse_rtd,
)

definition = data_structure(metadata_bytes)
rows = parse_eurostat(csv_bytes, acquired_at=captured, structure=definition)
visible = as_of(rows, cutoff)
archive = parse_rtd(archive_bytes, acquired_at=archive_capture)
historical_levels = archive.as_of(cutoff)
```

[Eurostat](https://ec.europa.eu/eurostat/en/web/user-guides/data-browser/api-data-access/api-introduction)
provides the current observation set. Persist each original download together
with its [structure and children](https://ec.europa.eu/eurostat/en/web/user-guides/data-browser/api-data-access/api-detailed-guidelines/sdmx2-1/structure-queries).
The CSV dataflow version 1.0 does not identify a DSD version. A DSD is an
independent artifact. Review its binding to the dataflow, pin the approved
digest, retain it and enforce its availability before using the projection.
Explicitly passing a DSD checks field order and versioned codelist membership.
Without a DSD, validation is restricted to the registered series shape and
codes. This profile supports UTF-8 SDMX-CSV and one ESTAT SDMX-ML 2.1 DSD
with enumerated dimensions, conditional flags and confidentiality. It
rejects DTDs, markup declarations, nonblank confidentiality, unexpected
columns, duplicate periods and unapproved series. It does not validate an
arbitrary XML schema or infer dataset content constraints from broad codelists.
Supply an explicit immutable `SeriesProfile` for another reviewed ESTAT
series with annual, monthly or quarterly frequency and geography last.

The key includes geography, adjustment, unit and all other series dimensions.
France (FR), fixed EA20, fixed EA21 and ECB moving-membership S0 differ.
Quarterly GDP is chained 2020 volume in millions of euros, seasonally and
calendar adjusted. Industrial production covers B–D, adjusted, 2021=100.
Unemployment is seasonally adjusted percent of the active population, total
age and sex. All-items HICP with COICOP18 is a 2025-based index. Historical
COICOP inflation is a year-on-year percent change. There is no implicit
rebasing, annualization, deflation, imputation or interpolation. Empty or
colon values remain missing. Flags including estimates and breaks survive.
For duplicate FR coverage choose one capture, never sum the two extracts.
An explicit missing observation replaces a value. Omission alone cannot
prove withdrawal. Restrict a query to a known comparable selection.

`as_of` requires a time-zone-aware cutoff and both acquisition and any supplied
publication by that time. A later acquisition never fills a historical gap.
A documented release orders dated revisions. Undated snapshots use the
capture clock. Mixed clocks and contradictory simultaneous events fail.
No guessed archive labels or inferred publication lags are introduced.

The [ECB experimental RTD](https://data.ecb.europa.eu/data/datasets/RTD)
uses a separate provider clock. Requests require `includeHistory=true`.
Only the two documented keys, original units, positive levels and public A/E
observations are accepted. Check completeness against a trusted pinned
retrieval. CSV alone cannot attest that a query requested every event.
`RtdSeries.first_release` means earliest observation **in this archive**.
`Replace` starts at VALID_FROM. `Delete` removes at VALID_TO, including
the one-second gaps in 2021. Exact decimals and statuses remain in histories.
Only `RtdSeries.as_of` converts visible levels to floating point for modelling.
Preserve the original for source titles, other attributes and notes. Treat
provider HTML as inert data. No arbitrary markup is rendered or fetched.

## Observed qualification

On 30 December 2026 all 3,692 [Eurostat](https://ec.europa.eu/eurostat/help/copyright-notice)
rows across six downloads, including repeated FR GDP, matched the reference
projection. The five structures resolved without missing codes. Reversing
the input preserved results. No rows were visible one microsecond before
their capture and every row was visible at its capture. This tests the
data clock only. The DSDs were retrieved separately and later.

| Dataset and scope | DSD | Rows | Last reference period |
| --- | --- | ---: | --- |
| NAMQ_10_GDP FR + EA21 | 174.0 | 314 | 2026-Q3 |
| STS_INPR_M FR + EA21 | 179.0 | 872 | 2026-10 |
| UNE_RT_M FR + EA21 | 160.0 | 848 | 2026-10 |
| PRC_HICP_MINR FR + EA21 | 28.0 | 695 | 2026-11 |
| PRC_HICP_MANR FR + EA20 | 108.0 | 649 | 2025-12 |
| NAMQ_10_GDP FR + EA20 | 174.0 | 314 | 2026-Q3 |

EA20 and Y15-74 were refused by UNE_RT_M. Using TOTAL and EA21 changes
the requested perimeter explicitly. The current HICP index requires
COICOP18 TOTAL. The earlier CP00 annual rate stops in December 2025.
No extrapolation joins these flows.

Both ECB histories matched the independent chronological replay at every
distinct change instant within each series, including exact period sets.
A snapshot comparison counts each level present at that instant. First
release checks matched for all 439 reference periods.

| RTD key | Changes | Deletes | Instants | Level comparisons | Last period |
| --- | ---: | ---: | ---: | ---: | --- |
| Q.S0.S.G_GDPM_TO_C.E | 14,980 | 240 | 211 | 16,016 | 2026-Q2 |
| M.S0.Y.I_XCONS.X | 21,057 | 83 | 253 | 34,147 | 2025-08 |

The full industrial download exceeds the 8 MiB Intake snapshot limit.
The two disjoint official requests through December 2007 and from January
2008 reproduced the same 85 + 212 period histories, retaining every change.
One incomplete download timed out and was excluded before comparison.
Every partition must be approved independently, and consumers should
check the complete expected period set and reject overlap before use.
The offline RTD decoder caps input at 16 MiB. Both CSV decoders cap rows
at 50,000. These checks do not qualify provider availability, production
delivery, or forecast accuracy.

### Source receipts

These links identify public provider queries. Repeating a mutable query
may return later data. Reproduction requires the retained originals. No
data archives are bundled with the package.

| Query | UTC completion on 2026-12-30 | SHA-256 |
| --- | --- | --- |
| [Eurostat gdp21.csv](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/namq_10_gdp/Q.CLV20_MEUR.SCA.B1GQ.FR+EA21?format=SDMX-CSV) | 22:46:05.552558 | `7188d18a1dde6240a50dccd30cfce9901b494e5faf95e78a088cea38de6d288b` |
| [Eurostat industry21.csv](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/sts_inpr_m/M.PRD.B-D.SCA.I21.FR+EA21?format=SDMX-CSV) | 22:46:05.978107 | `7b52b1deeb33fc38b599beaf440e7ed846e050f29ca4f90da8404cae63f169a5` |
| [Eurostat unem.csv](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/une_rt_m/M.SA.TOTAL.PC_ACT.T.FR+EA21?format=SDMX-CSV) | 22:45:57.296923 | `976561bab57476792af7d6a13b7aadf2f005901bf23a5cc6fca7efb79182fb37` |
| [Eurostat hicp21.csv](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/prc_hicp_minr/M.I25.TOTAL.FR+EA21?format=SDMX-CSV) | 22:46:06.387806 | `010634f8872b2cb2afe1a5614a34f90dee5b91df8de248bc56b906bea1dc5579` |
| [Eurostat inflation.csv](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/prc_hicp_manr/M.RCH_A.CP00.FR+EA20?format=SDMX-CSV) | 22:45:12.769125 | `6c9b4d84c8ccc59434931939e81d02e337b16cde34d94e99f294842f82d7bf00` |
| [Eurostat gdp.csv](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/namq_10_gdp/Q.CLV20_MEUR.SCA.B1GQ.FR+EA20?format=SDMX-CSV) | 22:44:55.430701 | `32f7ef3e057b29a8d69d7d48b38dac278fe86033783417af34a6af2dfd0db12c` |
| [Eurostat namq_10_gdp.xml](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/datastructure/ESTAT/NAMQ_10_GDP/latest?references=children) | 22:48:22.925775 | `11c70276eccef1d84a403227a95aed3fab31588d283181530fc7b3ea87d75777` |
| [Eurostat une_rt_m.xml](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/datastructure/ESTAT/UNE_RT_M/latest?references=children) | 22:48:32.356643 | `c76b58d7e279b642b7a9c529fd4b7537f16a1b4fb72f29ad90a998b6d6172d91` |
| [Eurostat prc_hicp_manr.xml](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/datastructure/ESTAT/PRC_HICP_MANR/latest?references=children) | 22:48:38.931240 | `c75403a6f871ab0022e615d4a94da99e2d3612003761572ac84433d619ad2612` |
| [Eurostat STS_INPR_M.xml](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/datastructure/ESTAT/STS_INPR_M/latest?references=children) | 22:46:50.486730 | `8e33ddfd16a161a9e12e3424880f1f9e059306ddec66a04c51cea9f2e1435706` |
| [Eurostat prc_hicp_minr.xml](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/datastructure/ESTAT/PRC_HICP_MINR/latest?references=children) | 22:48:08.838841 | `61c840d6970c2df2c7e80d06d31aa60e270de5817f6ac272dba3ee7df25793c2` |
| [ECB gdp.csv](https://data-api.ecb.europa.eu/service/data/RTD/Q.S0.S.G_GDPM_TO_C.E?includeHistory=true&format=csvdata) | 22:46:27.475363 | `96163b0f2e79d805606cf7fe7c89dfb2f15284543602382f214eb26f983da5bc` |
| [ECB industrial.csv](https://data-api.ecb.europa.eu/service/data/RTD/M.S0.Y.I_XCONS.X?includeHistory=true&startPeriod=2000-12&format=csvdata) | 22:50:23.722207 | `9dc5723ce6fa3c53e26d8eb2c09ca707f7764122905d8001cbe0e94ea24d22ae` |
| [ECB industrial_early.csv](https://data-api.ecb.europa.eu/service/data/RTD/M.S0.Y.I_XCONS.X?includeHistory=true&startPeriod=2000-12&endPeriod=2007-12&format=csvdata) | 22:55:40.882887 | `dd3824f5474e1dec8ad2e1f4826def334b9d6191458f2b48869fcdf45eb51279` |
| [ECB industrial_b.csv](https://data-api.ecb.europa.eu/service/data/RTD/M.S0.Y.I_XCONS.X?includeHistory=true&startPeriod=2008-01&format=csvdata) | 22:54:59.320911 | `8f6057ae930f2465a08baad578acc9478ec39e16b3e3c1c305cd2d92948624e6` |
