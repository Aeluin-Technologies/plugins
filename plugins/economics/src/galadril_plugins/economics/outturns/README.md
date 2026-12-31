# European Commission annual real GDP release replay

## Protocol before evaluation

Compare Spring 2023–2025 AMECO real GDP volume forecasts for the
release year and the following year to estimates in the following
spring after each target year (through Spring 2026). Include France
and the fixed euro area of 20 members only where available. Do not
substitute moving membership or interpolation. Use same-edition
100 × (level / previous level − 1) throughout. Retain the component
levels, edition dates, territory and price reference independently.

For each country and horizon report all matched observations, signed
forecast minus later estimate, MAE and RMSE in percentage points.
Compare to persistence of prior-year growth and the prior three growth
rates' arithmetic mean computed strictly within the forecast edition.
Pass a descriptive point screen if RMSE beats both and n ≥ 2. Treat
tiny samples and revisions as limitations. Missing, ambiguous, changed
or out-of-horizon data cannot qualify. These later estimates can change
and are neither final nor the first official statistical releases.

## Provenance and boundaries

The European Commission Directorate-General for Economic and Financial
Affairs publishes [AMECO archives](https://economy-finance.ec.europa.eu/economic-research-and-databases/economic-databases/ameco-database/ameco-archive_en).
The four captures below were retrieved on 2026-12-30 UTC. Store each
unchanged ZIP under its year outside the plugin. The SHA-256 pins in
`archive.py` identify the complete source archives.

| File and official download | Listed | GDP chapter modification date | Acquired UTC |
|---|---|---|---|
| [2023.zip](https://economy-finance.ec.europa.eu/document/download/adbcba6f-8169-4d6d-80e7-7a365ff6e87d_en?filename=ameco_spring2023.zip) | 2023-05-15 | 2023-05-12 | 23:12:28 |
| [2024.zip](https://economy-finance.ec.europa.eu/document/download/ad8d7bd0-c4d9-4860-b597-bb613408d6bd_en?filename=AMECO_2024_Spring_final.zip) | 2024-05-15 | 2024-05-15 | 23:12:43 |
| [2025.zip](https://economy-finance.ec.europa.eu/document/download/b4b375e7-80a6-4581-b8fd-9c207790cd01_en?filename=ameco0.zip) | 2025-05-19 | 2025-05-26 | 23:12:44 |
| [2026.zip](https://economy-finance.ec.europa.eu/document/download/d3ed1fcf-b29e-4d89-ae92-c7956592d355_en?filename=ameco-spring-2026.zip) | 2026-06-03 | 2026-06-02 | 23:12:30 |

**Timing limit.** The 2025 chapter carries a ZIP modification date one
week after its listed edition date. AMECO also notes an update in June
2026 following the May forecast. Neither file dates nor edition labels
establish an exact release instant. These results concern archived
editions only. Never feed their listed dates to a historical decision
as publication timestamps. Real-time release-day qualification remains
open. Replaying a known archive still requires its actual capture instant.

The offline adapter accepts at most 8 MB, verifies the full archive
before reading only AMECO6.TXT (≤4 MB) in memory, and rejects drift
or missing series. No extraction to disk or external code execution.
This semicolon table is a native AMECO format. It shares the SDMX
adapter's absolute capture clock but has no SDMX structure identifier.
Live service ingestion and production authorization are separate.

Use FRA.1.1.0.0.OVGD and EA20.1.1.0.0.OVGD. For the latter the aggregate
weights national growth rates by prior-year current prices in ECU/EUR.
Retain each original unit, price basis (2015 through Spring 2024, 2020
thereafter), and six consecutive annual values. The supported range of
1 to 100,000 billion applies to these two series alone. No seasonal
adjustment, cross-edition level ratio or imputation is applied.

The [Commission reuse notice](https://commission.europa.eu/legal-notice_en)
covers EU-owned content under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
unless otherwise indicated. Separate third-party rights may apply. This
repository supplies attributed calculations and links, without distributing
the source archives. Percentage changes, errors and scores are our
transformations. The Commission has not endorsed this exercise.

## Offline replay

With the economics wheel installed, set AMECO_DIR to the directory
containing the four exact captures. Use actual timestamps from acquisition
receipts when loading new copies. For the recorded captures use the
following code.

```python
from datetime import datetime
from os import environ
from pathlib import Path
from galadril_plugins.economics.outturns import parse_spring, replay

root = Path(environ["AMECO_DIR"])
archives = tuple(
    parse_spring(
        (root / f"{year}.zip").read_bytes(),
        datetime.fromisoformat(f"2026-12-30T23:12:{second}Z"),
    )
    for year, second in ((2023, 28), (2024, 43), (2025, 44), (2026, 30))
)
for screen in replay(archives):
    print(screen)
```

## Results

All ten comparisons matched an independent check indexing both annual
columns by name and computing ratios in double precision within 1e-10
percentage points. There is no spring 2027 estimate in this cohort, so
2026 growth forecasts have no score. The four descriptive screens passed.
Two or three observations per cell cannot establish general superiority,
especially when baselines include pandemic growth reversals.

| Territory | Years ahead | n | Bias | MAE | RMSE | Persistence RMSE | Three-year mean RMSE |
|---|---:|---:|---:|---:|---:|---:|---:|
| FRA | 0 | 3 | −0.228 | 0.242 | 0.297 | 1.122 | 1.248 |
| FRA | 1 | 2 | 0.335 | 0.335 | 0.346 | 0.992 | 1.726 |
| EA20 | 0 | 3 | 0.044 | 0.400 | 0.488 | 1.798 | 1.421 |
| EA20 | 1 | 2 | 0.392 | 0.392 | 0.522 | 1.972 | 1.318 |

| Origin | Target | FRA forecast % | FRA estimate % | Error pp | EA20 forecast % | EA20 estimate % | Error pp |
|---|---|---:|---:|---:|---:|---:|---:|
| 2023 | 2023 | 0.724 | 0.704 | 0.021 | 1.096 | 0.430 | 0.665 |
| 2023 | 2024 | 1.419 | 1.166 | 0.252 | 1.587 | 0.851 | 0.736 |
| 2024 | 2024 | 0.729 | 1.166 | −0.438 | 0.839 | 0.851 | −0.013 |
| 2024 | 2025 | 1.259 | 0.841 | 0.418 | 1.439 | 1.392 | 0.047 |
| 2025 | 2025 | 0.573 | 0.841 | −0.268 | 0.870 | 1.392 | −0.522 |

Errors and scores use unrounded values. Each projection for the following
year exceeded the subsequent estimate. Keep this annual cohort separate
from the OECD and ECB quarterly comparisons.
