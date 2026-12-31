# ECB household wealth and monetary stocks

## Protocol defined before evaluation

Select quarterly household closing net wealth in millions of nominal euros
for France and the two fixed euro area compositions. Require the bottom
half and deciles 6 through 10 to exhaust the published aggregate to within
EUR 0.05 million, allowing independent rounding of seven values to hundredths
of a million. Retain the residual. Decline missing or overlapping groups,
nonpositive total wealth, or a larger discrepancy. Negative household net
wealth is possible and must not be clipped. For two monthly ECB balance
sheet series require exact levels and statuses. Check keys, frequencies,
units, confidentiality, end-of-period collection, exact reference periods
and point-in-time selection against independent CSV projection. No imputation
or retrospective release inference. Require zero values before acquisition.

Independent comparator predeclared after validating the levels. Compare the
B50 and D10 shares against the ECB's separately disseminated percentage series
B50 and T10 by identical area and quarter. Require every common absolute
difference to be at most 0.0051 percentage points, allowing for rounding to
two decimal places. Report missing references and the maximum error.

## Results and limitations

Source ECB statistics, retrieved 30 December 2026. All 2,491 decoded rows
matched the separate CSV projection for period, group where applicable,
geography, decimal level or percentage, and status. Replaying a microsecond
before acquisition returned zero observations. All 205 area-quarter balance
sheets reconciled, with a maximum absolute residual of EUR 0.02 million.
No group or independent reference was missing.

**The percentage comparison failed for 101 of 410 observations.** The
largest absolute error was 0.091303 percentage points for the wealthiest
French decile in 2024-Q3. Its cause has not been established. A breakdown
of the source amounts in euros may be used for reconciliation. Use the
separate ECB percentage series for the published wealth share. Do not
substitute computed ratios, assume that estimates use identical methods,
or treat exact reproduction of a balance sheet as validation of inequality.

| Area | Quarters | Latest period | ECB B50 (%) | ECB T10 (%) | B50 failures | T10 failures |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| FR France | 67 | 2026-Q2 | 5.02 | 55.3 | 17 | 42 |
| I9 fixed euro area 20 | 68 | 2025-Q4 | 5.08 | 57.22 | 1 | 17 |
| I10 fixed euro area 21 | 70 | 2026-Q2 | 4.73 | 57.81 | 6 | 18 |

These are estimated closing net assets of households (S14). The groups
are ranked by wealth. The bottom half and successive deciles D6 to D10
are mutually exclusive. The official T10 refers to the top tenth. The
[ECB DWA FAQ](https://data.ecb.europa.eu/sites/default/files/2024-01/DWA%20FAQ.pdf)
describes the survey and accounts context. No individual balances, within-group
distribution, Gini coefficient or longitudinal household transitions are
identified. A first request for U2 returned France alone. Inspecting the
series keys identified the fixed compositions I9 and I10. The missing
2026 quarters for I9 stay missing.

The monthly balance sheet indicators (BSI) cover 323 months each from
2000-01 to 2026-11. The latest M3 stock was 17764057 million euros, adjusted
for working days and seasonality. The latest loan stock was 7032459.7042186605
million euros, unadjusted, for lending by MFIs excluding the Eurosystem to
households and nonprofit institutions serving households. Both are provisional.
These cover changing-composition U2, with different sector definitions
and adjustments. Never divide one by the other as a household leverage proxy,
or join to fixed-area household wealth by date alone.

## Replay

The reviewed profiles check exact keys, ordered source columns and dimensions,
unit multipliers, closing collection, observation statuses and public
confidentiality. Each capture is identified by its raw SHA-256. Retain the
original file for labels, notes and source precision. These profiles do not
resolve arbitrary ECB XML structures. They are offline readers under the
existing SDMX observation model. Neither the Eurostat private adapter nor
the RTD adapter accepts these CSVs. No service is activated by importing
the package.

Use independently pinned payloads and trusted acquisition instants. The UTC
times below are local download completion times. No row supplies a release
timestamp, vintage or revision. The source update field is blank. The shared
`as_of` selector works only from the actual capture time onward. A later
partial snapshot cannot borrow older groups. A repeated public request may
return a different revision. Store the bytes and corresponding receipts under
the original authorized selection. No archive is distributed here.

| Capture | UTC completion on 2026-12-30 | Rows | SHA-256 |
| --- | --- | ---: | --- |
| [dwa_stock.csv](https://data-api.ecb.europa.eu/service/data/DWA/Q.FR+I10+I9.S14.N.LE.NWA.B50+D6+D7+D8+D9+D10+_Z.EUR.S.N?format=csvdata) | 23:12:45.346028 | 1435 | `c01ff73ad6f99497697c8f19218f368a7573d417fce8ff4c501bb15ec8bb32f9` |
| [dwa_percent.csv](https://data-api.ecb.europa.eu/service/data/DWA/Q.FR+I10+I9.S14._Z._Z.NWA.B50+T10.PT.S.N?format=csvdata) | 23:15:00.615496 | 410 | `3a1da9dfa46e767ec48adafaa654cc4ed704424a95d4defd243bdec1bcc4be28` |
| [m3.csv](https://data-api.ecb.europa.eu/service/data/BSI/M.U2.Y.V.M30.X.1.U2.2300.Z01.E?startPeriod=2000-01&format=csvdata) | 23:12:04.576704 | 323 | `1b03d1b8e4d14d75ec55b897957bae4cec4cc40abfaa582b1bc1a4354994ea41` |
| [loans.csv](https://data-api.ecb.europa.eu/service/data/BSI/M.U2.N.A.A20.A.1.U2.2250.Z01.E?startPeriod=2000-01&format=csvdata) | 23:12:08.626167 | 323 | `97850c739998dc04ffe3ee74e8e0ee1ca1f8e2eb6f1a4c4006146cb30cf90080` |

For offline replay after verifying these file hashes, the following example
uses the captures in the table. The decision clock is the last acquisition.

```python
from datetime import datetime
from pathlib import Path

from galadril_plugins.economics.sdmx import as_of
from galadril_plugins.economics.wealth import (
    compare_shares,
    parse_ecb_shares,
    parse_ecb_stocks,
)


def capture(clock: str) -> datetime:
    return datetime.fromisoformat(f"2026-12-30T{clock}Z")


cutoff = capture("23:15:00.615496")
levels = parse_ecb_stocks(
    Path("dwa_stock.csv").read_bytes(),
    acquired_at=capture("23:12:45.346028"),
)
shares = parse_ecb_shares(
    Path("dwa_percent.csv").read_bytes(), acquired_at=cutoff
)
quarters = {(o.geo, o.period) for o in levels}
checks = [
    check
    for geo, period in sorted(quarters)
    for check in compare_shares(
        levels + shares, geo=geo, period=period, cutoff=cutoff
    )
]
print(len(quarters), len(checks), sum(not c.within_tolerance for c in checks))
for name, clock in (("m3", "23:12:04.576704"), ("loans", "23:12:08.626167")):
    monthly = parse_ecb_stocks(
        Path(f"{name}.csv").read_bytes(), acquired_at=capture(clock)
    )
    visible = as_of(monthly, cutoff)
    print(name, len(visible), visible[-1].period, visible[-1].value)
```

## Source rights

The [ESCB reuse policy](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html)
requires attribution and preservation of original statistics and metadata,
subject to the applicable disclaimers. Third-party material requires
separate permission. The ratios, residuals and discrepancy counts here
are our calculations. They carry no ECB endorsement. The source figures
remain separate from calculations, and no confidential data are used.
