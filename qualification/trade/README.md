# Cross-border production in France, Italy and Germany

Adding Italian suppliers to the 2023 French network raises the **modeled
gross output** associated with €1 million of additional final demand for
French D35 production from €1.960763 million to €1.987402 million. Of
this increase in coverage, €0.026059 million is production in Italy and
€0.000580 million is additional production in France through feedback.
This comparison moves the accounting boundary. It cannot establish
a gain from trade or a GDP effect.

This research exercise uses the [economics wheel's solver](../../plugins/economics/src/galadril_plugins/economics/networks/production.py).
It runs outside the plugin and grants no data access or deployment rights.
The [pre-solve protocol](PROTOCOL.md) has SHA-256
`9bdf2151b3d9a0dcbcb8d1aec382073b8213d317471cb7f54ce21fb37c6c842f`.
The [complete 15 outcomes](results.csv) include signs, missing countries,
residuals and iteration counts. Empty country cells indicate exclusion.

## Accounting and comparison

[Eurostat FIGARO](https://ec.europa.eu/eurostat/cache/metadata/en/naio_10_fcp_esms.htm)
provides the industry-by-industry table at current basic prices. The values
below are annual intermediate sales in millions of euros. Row countries
supply column countries. The three off-diagonal pairs are asymmetric.

| Supplier | France | Italy | Germany |
| --- | ---: | ---: | ---: |
| France | 2,055,317.109 | 39,499.224 | 56,001.196 |
| Italy | 45,679.130 | 1,834,702.923 | 38,090.485 |
| Germany | 82,697.024 | 53,151.275 | 3,374,127.583 |

All 39,744 overlapping cells matched exactly between the three origin and
three destination slices, including final uses. The same Eurostat release
underlies the two selections, so this is a check on decoding and alignment.
U was inactive in all three countries. All 189 other industry accounts
balanced exactly at the published thousand-euro precision. The discrepancy
column carries the measured wedge, zero throughout. Domestic FR flows and
outputs matched the previously frozen [France table](../../plugins/economics/src/galadril_plugins/economics/networks/france.py)
within 1e-8 million euros per cell.

For an included producer i, output X equals intermediate sales to modeled
buyers plus all final uses and intermediate exports to other buyers. For
each buyer j, the cost identity is X = modeled intermediate purchases +
outside intermediate imports + primary inputs + rounding. Primary inputs
here combine operating surplus, employee compensation and net taxes on
products and production. This total differs from basic-price value added.
The DOM row group supplies accounting items, never a fourth country.

Technical coefficients are intermediate sales divided by buyer output.
The conditional solution satisfies ΔX = AΔX + Δd. Outside intermediate
imports change by the base import share times each buyer's ΔX. Their
foreign producers do not propagate demand back. Outside sales remain
fixed. Adding an economy moves its corresponding purchases and sales into
A and leaves gross output bases untouched. Cross-country final use stays
exogenous even when both partners enter. There is no monetary union
aggregate, exchange-rate mechanism, capacity constraint, substitution or
price response.

| Demand impulse | Scope | Nodes | France | Italy | Germany | Total |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| FR D35 +1 | FR | 20 | 1.960763 | | | 1.960763 |
| FR D35 +1 | FR IT | 40 | 1.961343 | 0.026059 | | 1.987402 |
| FR D35 +1 | FR IT | 126 | 1.957795 | 0.025535 | | 1.983330 |
| FR D35 +1 | FR IT DE | 60 | 1.962058 | 0.026563 | 0.041545 | 2.030165 |
| IT D35 +1 | IT | 20 | | 1.976238 | | 1.976238 |
| IT D35 +1 | FR IT | 40 | 0.025375 | 1.976659 | | 2.002034 |
| IT D35 +1 | FR IT | 126 | 0.024693 | 1.977032 | | 2.001725 |
| IT D35 +1 | FR IT DE | 60 | 0.025746 | 1.976927 | 0.023422 | 2.026095 |

The D35 energy industry occupies all of section D. In the same bilateral
geography, changing from sections to industries changes total gross output
by −0.004072 million for the French energy shock and −0.000309 million
for the Italian one. The 126-node case uses 63 industries per country.
Three countries at this resolution exceed the wheel's 128-node limit.

The manufacturing experiment moves demand by −1 million in Italy. The
coarse version targets section C and the detailed version targets C29,
motor vehicles, trailers and semi-trailers. In combination with the
French energy shock this gives net imports from outside the two countries
of +0.040554 million at section level and −0.009348 million at industry
level. This sign change also reflects the different goods shocked.
Gross production is nonzero even with zero net final-demand change.
The primary-input change offsets the import change in each case.

## Diagnostics and negative result

The first industry-level run failed because an input check interpreted
the French C18 negative exogenous sales balance (−412.833 million)
as a new negative shock. The inventory and valuables item P5M for C18
alone was −1,036.094 million across all destinations. The corrected
check preserves the signed source cells. It prevents further demand
reductions against a negative balance and rejects negative counterfactual
gross production. A regression test covers both the negative baseline
and attempted additional reduction. No source values or predeclared
acceptance tolerances changed.

The independent oracle starts with the demand vector and propagates
purchases column by column. If q is the largest input share, the remaining
1-norm after a wave v is bounded by ‖v‖₁ q / (1 − q). It required 36–38
rounds. Maximum absolute differences from the pivoted direct solve were
below 1.59e-13 million euros. The largest direct residual and signed
balance error were below 4.45e-16 and 6.32e-16 million respectively.
The two solvers share the assembled ledger. The oracle checks numerical
agreement, while the independent mirrored rows, cost totals and domestic
comparison check assembly. None measures predictive validity.

## Pinned offline replay

Source is Eurostat naio_10_fcp_ii4, annual 2023, MIO_EUR, dataset update
2026-07-20T11:00:00+02:00. This update timestamp does not establish an
original release date or a historical information set. The API responses
contain no observation flags or separate seasonal adjustment dimension.
The [Eurostat reuse conditions](https://ec.europa.eu/eurostat/help/copyright-notice)
apply to the source statistics. All reported matrices and effects are
our derived aggregates. Raw captures stay outside the repository.

Use approved, unmodified response bodies under the local filenames below.
The source queries link to mutable endpoints. [ledger.py](ledger.py)
pins each SHA-256 and limits each input to 4,500,000 bytes. A new
revision or byte order requires review before reuse. Capture times
below are UTC completion observations, not trusted publication receipts.

| Local file and source | UTC capture | SHA-256 |
| --- | --- | --- |
| [FRorig.json](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/naio_10_fcp_ii4?c_orig=FR&time=2023) | 2026-12-30 | `283d2922dd003f749dad215159ddc8149b3c2713761370e0d3f67821499ce47b` |
| [FRdest.json](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/naio_10_fcp_ii4?c_dest=FR&time=2023) | 2026-12-31 00:18:56 | `6eae34202d530b5bf88e426dc2655d5bd86f189eb5595c7b60f6f241a9f63092` |
| [ITorig.json](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/naio_10_fcp_ii4?c_orig=IT&time=2023) | 2026-12-31 00:18:44 | `fa2ec475192a694b9107147ab839acc62a73998905119c93c4ad30f68f50a6f7` |
| [ITdest.json](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/naio_10_fcp_ii4?c_dest=IT&time=2023) | 2026-12-31 00:19:04 | `4cd1171b05ad04327a685b35aea63de3ba9e50facc540c02882455f3c457069f` |
| [DEorig.json](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/naio_10_fcp_ii4?c_orig=DE&time=2023) | 2026-12-31 00:19:20 | `88c468ab4de62966975f387ad851355b274bbcc3c29bf2e09a32ac5048dab9fb` |
| [DEdest.json](https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/naio_10_fcp_ii4?c_dest=DE&time=2023) | 2026-12-31 00:19:32 | `0e5cb9458cf6156a050b36560d7ca833b7c052e06c18b736d808217063f66fe6` |

From the plugins repository with its approved environment, set
`CAPTURES` to the input directory and `OUTPUT` to a separate destination.

```sh
export PYTHONPATH=plugins/economics/src
uv run --no-sync python qualification/trade/test_trade.py
uv run --no-sync python qualification/trade/replay.py "$CAPTURES" > "$OUTPUT/trade.csv"
cmp qualification/trade/results.csv "$OUTPUT/trade.csv"
```

The recorded run used CPython 3.13.15 and Pydantic 2.14.4. The summary
SHA-256 was `2d3b6c6803ed63d696bd8a247144f73170c8cb4dd7d2c5a92ad6fc2e620afb7e`.
The BuildBuddy unit test target is `//qualification/trade:test_trade`.
It exercises synthetic ledgers offline. Manual real replay additionally
requires all six approved source bodies.
