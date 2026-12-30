# Economic statistics and scientific evidence

## Qualification protocol

The wheel must carry one complete UTF-8 module at `ontologies/macro.gol`.
Check it through the public SDK source envelope and the Rust GOL parser,
project analyzer and archive compiler with a disposable test authority.
Require deterministic archive pins, rejection of an unknown reference,
a malformed type refinement, a rule with the wrong domain and an absent
authority. Check that the release and acquisition clocks can disagree and
that no source vintage is mandatory. A successful compilation establishes
neither Registry activation nor the economic validity of an observation.

## References and scope

[Eurostat sector accounts](https://ec.europa.eu/eurostat/web/sector-accounts/information-data)
separate transactions from revaluations and other volume changes.
[ESA 2010 chapter 1](https://ec.europa.eu/eurostat/esa2010/chapter/view/1)
distinguishes institutional sectors and industries. The
[SDMX information model](https://docs.sdmx.org/latest/framework/framework/3_framework-the-sdmx-information-model/)
distinguishes structures, ordered keys, measures and attributes. These
are modeling references. No third-party data or code lists ship here.

## Identity and use

One publication of `economics.macro` version `0.1.0` keeps the 37 entities
and six enums under one Registry generation. Business references may cycle.
A tenant must separately approve relationship bindings, Cedar resources,
the Restricted classification and Economics compartment, routes and sinks.
Only Registry compiles and activates the installed package. The SDK proposals
carry no delegation, target revision, approval or model execution rights.

* Preserve the DSD digest, dataflow, ordered dimension concepts and codes,
  units, frequency, seasonal adjustment and geography when resolving a
  `StatisticalSeries`. FR, EA20 and EA21 denote distinct perimeters.
  Keep nominal levels, volume measures, base periods and transformations
  explicit. Preserve the capture and DSD bytes outside the graph.
* Pass a public decoded Eurostat row and host-resolved instance UUIDs to
  `ontologies.proposals.propose_eurostat`. Check the series key against the
  row before admission. Reuse an existing release or capture only after
  checking its complete identity. The three proposals describe publication,
  capture and observation. Decimal text preserves precision. Missing values
  remain null. Source flags and revision tokens survive independently.
  Link a prior observation through `Revision` only with verified lineage.
* `*_unix_us` means signed UTC microseconds since 1970, encoded as decimal
  strings for GOL i64. GOL's instance validator at the baseline below
  rejects external types, including `gal.time.Instant`, even when the
  archive compiler accepts their descriptors. The provider's update string
  has no implicit timezone or release semantics.
* `propose_availability(row, cutoff=...)` produces the separate reference-free
  `AvailabilityEvidence` required by Gateway's observation partition.
  Use a separate instance per series key, period and cutoff. Its
  `observations` string encodes input predicates only. Compute
  `HistoricalEvidence.Contemporaneous(Vintage)` through an authorized Gateway
  question on that instance. Positive evidence requires acquisition and
  release by the cutoff and a documented edition. Missing information
  leaves premises unknown. A late capture explicitly refutes that claim.
  Conflicting evidence retains both polarities. Only unopposed support
  qualifies this stricter archival claim. A contemporary snapshot may
  still be available after acquisition under the SDMX selector. A host
  must independently check the raw capture, clock and archival provenance.
* `ForecastShapes` restricts quantile levels to interior basis points.
  Distribution support, crossing checks and decimal parsing belong to the
  model adapter. Forecast issuance cannot precede its information cutoff.
  The BeforeIT simulation profile covers 2019Q4 starting conditions in
  France and Italy. Its denominator counts represented agents per simulated
  agent. Rates use quarterly basis points. A zero response is the native
  baseline. A nonzero adaptive investment cap is at most 5,000 basis points.
  Resource admission remains independent of the model's parameter bounds.

## Replay and evidence

Run from the plugins repository with GOL checked out at the Galadril
baseline `e27d955f0ba812b97ff6047ca79a2f8abc5fe3ac`. The external test
uses Rust's parser, semantic model, GOLC archive compiler, GOLD derivation
and certificate replay, and GOLT validation. It does not require the
plugin wheel to contain a compiler.

```sh
uv run --locked python -m unittest discover -s plugins/tests -p 'test_economics_ontology*.py'
export CARGO_TARGET_DIR="$(mktemp -d)"
(cd ../GOL && cargo build --locked -p galadril-ontology)
rustc +1.98.1 --edition 2024 --test qualification/economics/ontology.rs \
  -L dependency="$CARGO_TARGET_DIR/debug/deps" \
  --extern galadril_ontology="$CARGO_TARGET_DIR/debug/libgaladril_ontology.rlib" \
  -o "$CARGO_TARGET_DIR/ontology"
"$CARGO_TARGET_DIR/ontology"
```

Local checks passed seven SDK tests and five Rust tests, including all
64 signed input combinations, removal of a field label, denial without
a Cedar authority, seven quantile boundary cases, invalid references
and type mutations. A Unicode comment preserved the archive pin and
a refinement change altered it. Source SHA-256 was
`d7aa096edc7ca959680c285a3faf1dfbf637307b5871f9d70ce011f7b0a9e348`.
The actual run reused a cached Rust 1.98.1 default-feature GOL library
with SHA-256 `3dd52ad7287aeeaa306c9227fdd5ac94c7e415b9a48ef10364c157480f07ffb7`.
Its exact source revision was unverified. A clean replay at the stated
pin remains required. The fixture denies all Cedar access. The signed
rule tests use direct program evaluation with a synthetic scope.
No live authorization, persistence, authorized read, activated generation,
tenant isolation, revocation or forecast accuracy is established here.

A local replay used the SDMX team's [Eurostat GDP capture](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/namq_10_gdp/Q.CLV20_MEUR.SCA.B1GQ.FR+EA21?format=SDMX-CSV)
and [structure](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/datastructure/ESTAT/NAMQ_10_GDP/latest?references=children).
Their SHA-256 digests were respectively
`7188d18a1dde6240a50dccd30cfce9901b494e5faf95e78a088cea38de6d288b`
and `11c70276eccef1d84a403227a95aed3fab31588d283181530fc7b3ea87d75777`.
Local modification times recorded acquisition at 2026-12-30 22:46:05 UTC
and 22:48:22 UTC. These are local observations without trusted receipts.
At the later cutoff, all 314 FR and EA21 rows matched an independent CSV
read for period, exact value and flag. Four proposals per row round-tripped
through SDK 0.2.2 JSON validation with fixture UUIDs. Only acquisition
was supported. Publication and vintage remained unknown. Both endpoints
can change, so repeat exact comparisons only with the pinned bytes.
