# Economics 0.1.0

This independent Python 3.13 distribution supplies a GOL package, eight
scientific proposal handlers, a Scribe review guide, three acquisition
declarations and a bilingual Studio page. It has no required business plugin.
The host SDK and runtime wheels at 0.2.2 are review builds. See the
[license review](../../docs/economics-licenses.md) before any distribution.

## Install, verify and remove

From the repository root, synchronize the pinned quality environment with
`uv sync --locked --group quality --no-editable`. After populating the uv
cache, run `bash qualification/economics/installation.sh`. This builds twice,
checks each file against the source tree and wheel RECORD, compares bytes
and installs just the economic distribution alongside the locked host in
a fresh environment. The check requires a fresh process for each transition.
It verifies the operator allowlist before and after uninstall, resolves all
eight async factories, reads the deferred guide and checks dependencies.

Tenant removal is separate. Revoke active bindings and dependent pipelines,
cancel jobs and retain immutable evidence under the tenant retention policy
before removing the worker image or wheel. Reinstallation needs fresh approval.
The packaging check exercises no tenant, VM or deployment.

BuildBuddy targets `//:economics_proposal_{amd64,arm64}_inventory_test`
inspect the two offline OCI layouts. On AMD64,
`//:economics_proposal_image_test` also loads both numerical libraries
and eight factories, refuses a mismatched pin and executes a monetary
shock through the proposal launcher without network access. The image
is for qualification only. No push target, production approval or
permission to redistribute qualification engines is implied.

## Use the review contracts

Select an active provider through the host's scoped catalog. Require version
`0.1.0`, its exact `economics.macro` symbol and the isolated worker profile.
Each input is the authorized data projection. Keep parameters empty. The
plugin cannot choose an endpoint, grant access, rewrite history or publish
the response. The [manifest](src/galadril_plugins/economics/plugin.json)
contains closed output schemas. The proposal functions are the executable
input validators.

| Capability suffix after `economics.` | Input and interpretation |
| --- | --- |
| `nowcast` | Four dated and hashed Eurostat captures. Compare DFM, MIDAS, bridge and mixed-frequency Bayesian forecasts in a partial quarter. |
| `forecast` | One GDP release, area, cutoff and horizon. See the selection rule below. |
| `monetary` | Model `nk`, `qpm` or `sw03`, shock in basis points and 1–40 quarters. Structural responses depend on the specified closure. |
| `fiscal` | Household family, temporary wage levy in basis points and duration of the projection. The experiment funds purchases. |
| `figaro` | French 2023 table digest and sector demand in millions of euros. Total gross output includes intermediate use. |
| `energy` | Dated output and import price series, evidence and training cutoff. Compare recipes and scores before any approval. |
| `algorithm.beforeit_rule` | Propose an investment rule for review. |
| `algorithm.beforeit_scenario` | Prepare a bounded request. The dedicated Julia qualification runs separately. |

The Studio page at `/extensions/economics` compares 14 studies packaged
with the release. Its editor and diagrams explain model changes. They cannot
approve or run a replacement. The Scribe guide reviews only supplied evidence.

## Reproduce the research

Read the [independent protocol and outcomes](../../qualification/economics/README.md)
before interpreting a score. Use BuildBuddy with the pinned Bazel version
and `--config=ci` for `//...`. The optional, architecture-specific native
profiles have their own [Julia](../../qualification/julia/README.md),
[household](../../qualification/households/README.md) and
[gEconpy](../../qualification/gecon/README.md) instructions. Their test-only
dependencies stay outside the wheel. The [acquisition protocol](src/galadril_plugins/economics/acquisition/README.md)
keeps Intake responsible for Bronze. A supplied hash binds bytes. It cannot
establish who acquired them, when they were first public or which uses are lawful.

| Evidence | Replay and limits |
| --- | --- |
| [GOL projections](src/galadril_plugins/economics/ontologies/README.md) and [SDMX](src/galadril_plugins/economics/sdmx/README.md) | Distinguish a revised snapshot, source history, a withdrawal and observation availability. |
| [Eurostat and ECB](src/galadril_plugins/economics/forecasts/README.md), [OECD France](src/galadril_plugins/economics/vintages/README.md), [AMECO](src/galadril_plugins/economics/outturns/README.md) | Real-time coverage is sparse. Of 44 ECB dates, ten qualify. Five of twenty point comparisons pass. Monthly or seasonal editions cannot supply a missing publication clock. |
| [ECB wealth](src/galadril_plugins/economics/wealth/README.md), [BIS and IMF](src/galadril_plugins/economics/stability/README.md) | Keep official shares separate from ratios of rounded stocks. Debt stress is conditional. IMF projections are external scenarios. |
| [QPM](src/galadril_plugins/economics/qpm/README.md), [DSGE](src/galadril_plugins/economics/dsge/README.md), [Dynare](src/galadril_plugins/economics/dynare/README.md) | Check solution, vintage and shock conventions. Matched impulse responses cannot establish forecast accuracy or posterior replication. |
| [Energy](src/galadril_plugins/economics/energy/README.md) and [households](src/galadril_plugins/economics/heterogeneity/README.md) | The energy extension changes equilibrium equations. The synthetic fiscal provision has a reviewed interpretation and exclusions. Incompatible tax bases preclude a three-way comparison. |
| [BeforeIT](src/galadril_plugins/economics/abm/README.md) and [production networks](src/galadril_plugins/economics/networks/README.md) | Report scale sensitivity, accounting failures and missed contractions. Keep fixed-coefficient propagation separate from longer-run stock and cohort simulations. |

The [compiled production experiment](../../qualification/composition/README.md)
checks 8,500 equations. The [French energy holdout](../../qualification/energy/README.md)
rejects adoption. Read the [two-sector HANK study](src/galadril_plugins/economics/heterogeneity/sectors.md)
for distributional sensitivity and the [national calibration review](../../qualification/calibration/README.md)
for the scope of the source and imputation checks.
The [PyMC sensitivity analysis](../../qualification/gecon/PYMC_RESULTS.md)
puts 49.02% posterior probability on a negative French price coefficient
under its regression assumptions. It leaves the original rejection in place.

## Prospective rule for aggregate GDP

Use only a complete quarterly chain-linked volume series for one territory from
an approved Eurostat capture. Require 49–256 contiguous levels, no imputation
and no future period, release or capture. The decision clock is a host input.
The projection is conditional on the contents of the supplied release. It is
ineligible as evidence of what was known at earlier dates.

Forecast quarter-on-quarter growth in percent, up to eight quarters ahead.
For each horizon fit a convex combination of persistence and the Bayesian
AR(1) predictive mean by least squares over the last 16 fully observed
targets using expanding origins. Refit at each origin with only its prefix.
Use 500 posterior paths and seed 0. Abstain on indistinguishable competitors.
The weight is descriptive and specific to the geography, horizon and snapshot.
Keep both alternatives. Central 90% quantiles describe the Bayesian paths
alone. Fitted weights and in-window errors cannot establish improved accuracy.
Require disjoint future truth and the independent protocol in
[qualification](../../qualification/economics/PROTOCOL.md) for empirical
acceptance. The structural and fiscal proposals are simulations with explicit
assumptions, separate from statistical forecasts and from identified effects.

Reject the entire prospective forecast if a simulated gross growth factor
is nonpositive. Do not clip or redraw. Historical evaluation deliberately
retains 16 impossible point estimates and 11 impossible draws at the 2020Q2
origin, alongside all scored forecasts. Those failures disqualify an
unconditional positive-support interpretation of the underlying models.

The [nested evaluation](../../qualification/selection/README.md) of this
specific selection rule issued only 336 of 632 planned predictions. The
invalid 2020Q2 fit affected subsequent weight estimation through 2025Q3.
All 16 country-horizon comparisons fell below the registered availability
threshold. Retain the component forecasts for review and abstain from
selecting a winner.
