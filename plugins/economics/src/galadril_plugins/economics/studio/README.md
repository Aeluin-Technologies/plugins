# Studio reference observatory

## Protocol before evaluation

Each released page must validate against the SDK, Registry and Studio validators.
Use public, redistributable observations with provider, series, vintage, units,
transformations and source references. Distinguish observed, estimated and
simulated values in both languages. Require 14 named workflows, paired values
on unique identical period labels, finite results, visible assumptions and
limitations. Reject unknown fields, identifiers, text injection, malformed
vectors and attempts to combine studies with actions. The release descriptor
must fit the 64 KiB wire limit.

For a declared linear response, compare the scaled impulse with independent
full solves at negative, zero and positive amplitudes across the admitted
parameter choices. Accept maximum absolute error below 1e-7 percentage
points. Preserve failures and do not infer empirical validity from linearity.
Check browser controls by accessible names, keyboard navigation, narrow and
desktop layout, locale changes and draft reset. Require the registered
extension shell and host authorization for production. No remote computation
or revision publication is implied by local comparison.

## Release and interaction

The plugin contributes one read-only page under the `economics.forecast`
capability. After approval, installation and activation, search Studio for
the localized study title or open `/extensions/economics`. The `study` query
parameter selects one of the approved IDs. Scientific mode adds identifiers,
numerical precision and any declared comparison fields. The model editor
compares three solved rule specifications and edits the magnitude of the
intervention in B. It reports equation and parameter changes, the output
path and signed differences. A unit impulse means the original +25 basis
points. Multiplying by −2 gives −50 basis points. The scenario lab also
offers a price or demand shock. Edits remain in memory. Selecting another
study discards the comparison.

Generate the descriptor with `studio.descriptor()` in the release build,
serialize with `model_dump(mode="json", exclude_none=True, exclude_defaults=True)`
and place it under `frontend["economics.forecast"]` in the plugin manifest.
The release test checks equality with this projection. No plugin code runs
in the browser. The release includes the numbers, so never add tenant,
private, unlicensed or embargoed material. The page carries no publication,
storage or execution grant. Local edits cannot add equations, commit to
Registry, authorize a causal claim or invoke a live worker.

## Data and reproduction

Source: Eurostat, accessed 30 December 2026. Data adapted by the plugin.
See the [reuse notice](https://ec.europa.eu/eurostat/help/copyright-notice)
and [capture times and SHA-256 digests](../../../../../../qualification/economics/receipts.csv).
These are the four public snapshots used for France and the fixed EA21
aggregate. The area includes France.

* [Real GDP](https://ec.europa.eu/eurostat/databrowser/view/namq_10_gdp/default/table?lang=en) in chain-linked 2020 million euros, seasonally and calendar adjusted.
* [Industrial production](https://ec.europa.eu/eurostat/databrowser/view/sts_inpr_m/default/table?lang=en), B–D, adjusted index, 2021 base.
* [Consumer prices](https://ec.europa.eu/eurostat/databrowser/view/prc_hicp_minr/default/table?lang=en), all items HICP, 2025 base.
* [Unemployment](https://ec.europa.eu/eurostat/databrowser/view/une_rt_m/default/table?lang=en), adjusted total percent of the labour force.

Validate captures with the [independent reader](../../../../../../qualification/economics/snapshots.py).
Feed `sdmx.parse_eurostat` each original payload with its receipt time.
Apply `sdmx.as_of` at 2026-12-30 22:46:07 UTC. For each geography, use
`forecasts.evaluation.align`. The last nine GDP levels supply eight simple
quarterly percentage changes. The last eight monthly unemployment observations
are untransformed. For `q = 4 * 2026 + 3`, use
`estimates(data.history(q), (data.indicators(3 * q),))` from that same
module. Retain the four named h=0 estimates, and BVAR h=1–8 means and
NumPy linear quantiles 0.05 and 0.95 across 500 draws per horizon, seed 0.
The [forecast study](../forecasts/README.md) records missing months, vintage
limitations and the negative results on moving-area real-time data. Initial
replay matched all 34 selected levels, eight nowcasts, 16 predictive means
and 32 quantiles exactly on this machine. The dated values in
[snapshot.py](snapshot.py) permit packaging without network access.

The [quarterly solver](../qpm/README.md), inspired by
[Berg, Karam and Laxton](https://www.imf.org/external/pubs/ft/wp/2006/wp0681.pdf),
generates monetary policy, scenarios, the structural counterfactual, model
comparison and local editor paths. The editor's identifiers name release
alternatives, not Registry revision receipts. The [network models](../networks/README.md)
supply the FIGARO gross-output experiment, conditional debt projection and
sovereign refinancing stress. The [two-asset household experiment](../heterogeneity/README.md)
uses 9 liquid asset grid points and 20 quarters. Grid sensitivity precludes
distributional policy recommendations. [BeforeIT](../abm/README.md) supplies
the experiment matrix using the [calibration reference](https://doi.org/10.5281/zenodo.18698434).
The [native aggregate paths](../abm/paths.csv) come from BuildBuddy run
`71b09d08-59cf-4607-ad52-ee19e7fcf4ee`, BeforeIT 0.6.0 with seed 1729.
The twelve arms cross France and Italy, 1:1,000 and 1:10,000 thinning, and
three mutually exclusive interventions. Compare original behavior with
adaptive investment or a one-quarter +25 bp quarterly rate shock within
the same country and scale. The displayed series rebase each arm's real
GDP to 100 in 2019 Q4. All 60 displayed observations matched the Julia
transcript to eight decimal places. Scientific mode includes simulated
firm counts, changed investment plans at the endpoint and peak insolvency.

The 1:1,000 reference runs missed the four-quarter downturn. France grew
0.045% in simulation versus −3.959% in the revised historical bundle.
Italy contracted 0.232% versus 5.515%. The French adaptive effect on
terminal output changes sign between scales. These paths support neither
a policy recommendation nor a claim of predictive accuracy. No pooling,
multi-seed confidence interval or live Julia invocation occurs in Studio.

## Evidence and limits

The release descriptor fits in 41,651 bytes in compact UTF-8 JSON with
a terminal newline. Four plugin tests checked the release, native paths and all 360
quarterly values across five multipliers, three policy specifications and
three shock channels. The host browser fixture exercised the 14 English
and French studies, both responsive widths for the editor, keyboard controls,
search and withdrawal of approval. These local runs used mocked Gateway
discovery. They establish no production admission, real-time streaming,
solver service execution, empirical accuracy or assistive technology certification.
