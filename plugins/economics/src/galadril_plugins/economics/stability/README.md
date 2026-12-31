# Debt service in France

## Protocol before evaluation

Use the Bank for International Settlements (BIS) WS_DSR quarterly
cross-section for France. Compare each extracted series to an independent
CSV dictionary read of the official bulk capture and require exact equality
of all 330 period, sector and decimal value triples. Check no availability
before capture, full availability at capture, time zone equivalence, invalid
clocks and digest rejection. No interpolation or retrospective release dates.

For each of three borrower series take the difference between the last ratio
and the arithmetic mean of the preceding 40 quarters. Hold debt payments
fixed while income falls 10%. Require the stressed ratio times 0.9 to equal
the original within 1e-10 percentage points. Separately compare rolling
one-quarter forecasts from persistence and a trailing four-quarter mean
for 2010-Q1 through 2026-Q2 inclusive, with the same 66 targets. Record
MAE, RMSE and signed forecast-minus-observation bias, all in percentage
points. Retain the worse model and the 2020–21 subsample. This exercise
describes a revised snapshot, with no acceptance threshold for forecasting
skill and no claim that these records were then available.

## Supplemental IMF replay protocol before evaluation

Verify the France WEO projection for annual real GDP growth in 2027–31
against direct decimal extraction from the frozen DataMapper response.
Require five exact value matches and no selection before capture. Chain
a real GDP index starting at 100 in 2026 and compare every level to an
independent cumulative product within 1e-10 index points. Reject missing
years, mixed indicators, nonpositive growth factors or substituted bytes.
No realized target is available for scoring those forecasts at acquisition.

## Provenance and rights

[Bank for International Settlements (2026), Debt service ratios,
BIS WS_DSR 1.0](https://data.bis.org/topics/DSR), accessed 30 December
2026. A direct SDMX API request returned HTTP 503. We used the
[official bulk ZIP](https://data.bis.org/static/bulk/WS_DSR_csv_col.zip)
instead. The fixed capture clock is 2026-12-30T23:12:51Z, recorded after
receipt. The ZIP is 10,805 bytes. SHA-256 identities are

* ZIP `c27090584e9d5b1345992aa6724fa578dc3515f5670e5c98ff0708c246b06d51`
* WS_DSR_csv_col.csv `a6432359898cf0f88b69d78063a51273f7b4461de739794e757d8aa7d8d221eb`
* French numeric rows in H,N,P order, comma-separated and joined by LF
  without final LF `94dbccaab5f8c2c093ddb0afea55656edcba43c85ed48f957f8ec6f1a7690373`

The bundled extract preserves decimal strings from the three Q:FR series.
FREQ maps to freq, BORROWERS_CTY to geo and DSR_BORROWERS retains H
(households including NPISHs), N (non-financial corporations) and P
(total private non-financial sector). PC_INCOME denotes percent of income
used to service debt. It is an internal unit derived from the BIS definition.
The ratios have different denominators. Do not sum them or infer absolute
payment amounts. The [BIS terms](https://data.bis.org/help/legal) require
source credit, no implied endorsement, marking unofficial translations
and no additional charge for inclusion. BIS does not guarantee fitness or
accuracy. The calculations here are independent and provide no investment
advice. Review the current terms before distributing the product.

International Monetary Fund, 2026, [World Economic Outlook, October 2026,
France](https://www.imf.org/external/datamapper/profile/FRA), Washington,
DC, © IMF. The [DataMapper NGDP_RPCH response](https://www.imf.org/external/datamapper/api/v1/NGDP_RPCH/FRA)
captured at 2026-12-30T23:14:50.659296Z contained multiple economies despite
the country suffix. Its 121,784 bytes had SHA-256
`5200170b0f19f025e4e0a4e7685d8d5182e11068bff6ef4c92aea400739f0148`.
The decoder selects only values.NGDP_RPCH.FRA, annual percent change in
real GDP. PC_CHANGE and projection are local annotations. The edition
comes from the [WEO dataset page](https://www.imf.org/external/datamapper/datasets/WEO).
The [IMF terms for statistical data](https://www.imf.org/en/About/copyright-and-terms)
direct potential commercial reusers to request permission. No such
permission has been established here. Neither IMF values nor the payload
are bundled. Use only a rights-cleared original response for replay.

Both sources pass through the shared Observation and as_of contracts.
The clocks refer to local research captures only. These mutable endpoints
supply no signed receipt, independently verified publication timestamp,
per-cell vintage, revision identity, seasonal adjustment field or pinned
DSD in the downloaded files. Unavailable attributes remain empty. No
seasonal or price transformation was applied. A replacement payload requires
new review of rights, structure, availability and digest. Production
acquisition and tenant authorization remain with the host's Bronze path.

## Results

The 330 BIS triples matched exactly. No rows were accessible one microsecond
before capture. The last quarter was 2026-Q2. Under a 10% income loss
the ratio becomes DSR / 0.9. The analysis holds interest and principal
payments fixed and admits income changes from −50% through +100%.

| Borrower | Observed % | Gap in points | Stressed % |
| --- | ---: | ---: | ---: |
| H | 6.0 | −0.3425 | 6.6667 |
| N | 59.4 | 1.6725 | 66.0000 |
| P | 20.3 | 0.5050 | 22.5556 |

Each cell below gives MAE / RMSE / bias in percentage points.
The trailing mean had higher RMSE in every comparison. The increase in
corporate errors in 2020–21 cautions against interpreting normal-period
error magnitudes as stress-period guarantees.

| Borrower and window | Persistence | Trailing four quarters |
| --- | ---: | ---: |
| H, full | 0.032 / 0.059 / 0.005 | 0.060 / 0.093 / 0.011 |
| H, 2020–21 | 0.013 / 0.035 / −0.013 | 0.050 / 0.064 / −0.050 |
| N, full | 1.026 / 1.685 / −0.211 | 1.872 / 2.867 / −0.499 |
| N, 2020–21 | 3.325 / 4.092 / −0.425 | 6.100 / 7.091 / −1.244 |
| P, full | 0.159 / 0.249 / −0.047 | 0.309 / 0.441 / −0.108 |
| P, 2020–21 | 0.425 / 0.568 / −0.100 | 0.850 / 0.980 / −0.288 |

All five WEO projections matched decimal extraction and the largest
difference in the derived index was 4.27e-14 points or less. Selection
one microsecond before capture failed. This checks transformation fidelity.
It provides no evidence of IMF forecast accuracy. The annual GDP projections
are kept separate from quarterly income shocks and debt-service estimates.

## Reproduction

The installed package runs offline. Execute
`uv run --no-sync python -m unittest discover -s plugins/tests -p 'test_economics_stability.py'`.
The original captures allow additional exact comparisons. The following
snippet expects approved bytes in memory, outside the installed package.

```python
import csv
import io
import json
import math
import zipfile
from decimal import Decimal
from galadril_plugins.economics.stability import (
    ACQUIRED_AT,
    WEO_ACQUIRED_AT,
    Borrower,
    analyze,
    france_dsr,
    replay_bis,
    replay_weo,
)

for sector in Borrower:
    print(analyze(sector, ACQUIRED_AT, -0.10))

observations = replay_bis(bis_bytes)
assert observations == france_dsr()
with zipfile.ZipFile(io.BytesIO(bis_bytes)) as archive:
    text = archive.read("WS_DSR_csv_col.csv").decode()
expected = {
    (row["DSR_BORROWERS"], period): Decimal(amount)
    for row in csv.DictReader(io.StringIO(text))
    if row["BORROWERS_CTY"] == "FR"
    for period, amount in row.items()
    if "-Q" in period
}
assert len(expected) == 330
assert expected == {
    (dict(row.dimensions)["DSR_BORROWERS"], row.period): row.value
    for row in observations
}

result = replay_weo(imf_bytes, WEO_ACQUIRED_AT)
direct = json.loads(imf_bytes, parse_float=Decimal, parse_int=Decimal)
rates = tuple(
    direct["values"]["NGDP_RPCH"]["FRA"][str(y)] for y in range(2027, 2032)
)
assert tuple(row.value for row in result.forecasts) == rates
for i, level in enumerate(result.real_gdp_index, 1):
    reference = 100 * math.prod(1 + float(g) / 100 for g in rates[:i])
    assert abs(reference - float(level)) < 1e-10
```
