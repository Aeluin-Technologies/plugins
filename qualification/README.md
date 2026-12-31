# Interoperability fixtures

Consumers pin a signed Git commit and the SHA-256 of each input. Only test
targets may depend on these fixtures. No release or tenant approval is implied.
Never deploy the test wheels or the placeholder image digests.

* `contracts.zip` contains only GOL, Avro, three approval examples and a
  generated source definition. A host can validate all of them without
  installing an extension or executing an approval generator.
* Application journeys can additionally consume the exact wheels whose
  manifests and records were checked when recording this corpus. They exercise
  packaged behavior across the two repositories. Keep those dependencies
  outside host libraries, executables and deployment rules.

Version 1 records the distributions and approval tools at commit
`b10d217e1ee824842ef87f3889f17e40ef5da4c7`. Reproduce the snapshot at
that revision in a new directory. Later SDK and documentation changes affect
wheel bytes and do not rewrite the recorded corpus.

```sh
uv sync --locked --no-editable
for name in law contentieux_judiciaire recours_contentieux_administratif utils; do
  uv build --wheel --no-sources --out-dir dist "plugins/$name"
done
PYTHONPATH=. .venv/bin/python build/quality/fixtures.py dist/recorded
diff -qr qualification/v1 dist/recorded
```

Record a new baseline only when updating compatibility tests. Released
versions continue to evolve independently. CI checks the frozen digests on
every change and the consuming repository independently pins each file.

## Canonical administrative application

Version 2 records the new module contracts, three legal distributions at
0.5.0 and Utils at 1.1.0. The Galadril consumer pins the signed commit
containing these files. Reproduce in a clean checkout of that revision.

```sh
uv sync --locked --group quality --no-editable
for name in law contentieux_judiciaire contentieux_administratif utils; do
  uv build --wheel --no-sources --out-dir dist "plugins/$name"
done
PYTHONPATH=. uv run --no-sync python build/quality/fixtures.py dist/recorded-v2
diff -qr qualification/v2 dist/recorded-v2
```

For cross-repository tests before publication, supply the absolute path to
`qualification/v2` as Bazel's `--distdir` on the BuildBuddy configuration.
The HTTP repository rules continue to verify the pinned SHA-256 digests.

The version 2 wheels also expose each namespace package's own `py.typed`
marker so downstream checkers read its inline types. For Utils the only
changes from version 1 are this marker, the already updated client dependency
(0.1.2 in METADATA) and the wheel RECORD.
The earlier signed fixtures and any published distributions stay untouched.

## Mission-specific administrative skills

Version 3 changes only the administrative wheel and its checksum. Rebuild
the administrative wheel at this revision, copy the three other wheels
from version 2 into an empty dist directory and run the same recorder
with destination dist/recorded-v3. Compare it with qualification/v3.
The wire contracts and approval examples remain identical. This is a
test snapshot, independent of the Valdorne corpus numbering.

## Multi-context pleading previews

Version 4 records the administrative wheel with anchored, bounded preview
reads. Rebuild as for version 3 and compare against qualification/v4.
The administrative wheel and checksum are the only changed artifacts.
Every source pin is preserved. The separate vault submission limit still
applies after fresh authorization and review.

## Structured references in administrative pleadings

Version 5 preserves the wire contracts and replaces only the administrative
wheel and its checksum. Rebuild as for version 4. A preview retains the
literal filing separately from its printable projection. An incomplete
initial party description prevents the reviewed vault request. Publication
of the snapshot neither approves a legal filing nor releases an application.

## Semantic court references

Version 6 binds authorized display labels through local declarations in
recoursadmin. Long exhibit quotations preserve the source locator. The
reasoning skill separates formal reasons from substantive grounds.
Only the administrative wheel and checksum change. Version 5 remains
available for replaying earlier runs.

## Responsive briefs

Version 7 separates private objections from the arguments useful to a party.
The writing instructions and internal review workflow change together. Rebuild
the administrative fixture as above. The template, host contracts and other
distributions remain identical to version 6. Preserve earlier fixtures for
pre-change comparisons.

## Instance monitoring and scoped prose

The two test wheels in `instance/v1` preserve the law.core 0.8.0 ontology.
They add receipt-bound prose and an event-driven review separate from drafting.
Use the workspace build backend with `uv build --wheel --no-build-isolation`
for law and contentieux_administratif, then check SHA256SUMS. The authenticated
owner calls `Cabinet.accept` for each serialized delivery, including judgments.
Only the owner can select the visible history, the original documents, the
released text and the verified authorities. A receipt is not a public draft.
Use a new delivery reference for a correction and link the prior assessment.
Previous GOL events can be reviewed using `on_receipt` with the same checks.
A host without delivery integration receives no automatic monitoring.

## Economics

The [independent replay](economics/README.md) and
[package guide](../plugins/economics/README.md) distinguish measured results
from experimental and rejected models. Use the [Linux Dynare replay](dynare/README.md)
for the native linear conversion and [Julia profiles](julia/README.md) for
native reference checks. Review the [license inventory](../docs/economics-licenses.md)
before any use beyond controlled qualification.

### What to reproduce

These research profiles run outside the wheel. An accepted test may
reproduce a scientific rejection. Keep the comparison set, vintage rules,
failed paths and reasons for abstention alongside the result.

| Question | Evidence and scope |
| --- | --- |
| Can an independently installed release complete the host protocol? | [Vision](vision/README.md) checks the installed worker, denial after startup and refusal at release. The main OCI job also requires the private AMD64 worker test. No push target exists for that image. |
| Does composition change the equations? | [Production](composition/README.md) checks compiled obligations, replacement and withdrawal. [Pensions](coupling/README.md) passes lagged debt between Python and Julia under a separately compiled plan. |
| Can another engine solve the admitted system? | [Dynare with Octave](dynare/README.md), [alternative solvers](alternative_solvers/README.md), [Snowdrop](snowdrop/README.md), [gEconpy](gecon/README.md) and [household engines](households/README.md) use different fragments. Retain the complex-root failure and the original Laplace ordering error. |
| What can be recovered from European institutional models? | [ECB](ecb_structural/README.md) checks NAWM II and EAGLE policy outputs. [JRC](jrc/README.md) checks QUEST III steady-state conditions and French GM3-EMU response paths. Neither exercise rebuilds the entire model. |
| Did the model beat its competitors? | [Model 1002](dsge/BAYES.md), [AMECO](institutional/README.md), [releases](insee/README.md), [model selection](selection/README.md), [DynamicFactorMQ](dynamic_factor/README.md), [volatility and lower tails](volatility/README.md). Check common dates and missing outcomes before comparing scores. |
| Which population assumptions matter? | [Source reconstruction](calibration/README.md), [BeforeIT](abm/README.md) and [Mesa activation order](mesa/README.md). The employee-based proxy and the agricultural survey are different hypotheses. Separate national calibrations do not constitute a euro-area agent economy. |
| Which links transmit a shock? | [FIGARO](trade/README.md) separates gross production by country at fixed prices. [BIS-MS](bis_ms/README.md) checks French and EA20 cost weights against the 2019 OECD tables. [Lifetime](lifetime/README.md) tests savings and fiscal accounting. [Causal comparisons](causal/README.md) use a constructed population with a known effect. None of these identifies a live policy effect. |
| What does distribution cost? | [Local transfer](transport/README.md), [runtime selection](transport/libraries.md) and [binary audit](rights/README.md) cover distinct questions. License clearance and provider charges cannot be inferred from byte counts. |

### Replay the combined BuildBuddy selection

Use the repository's pinned Bazel on BuildBuddy Linux x86-64. The private
operator needs read access to reviewed upstream inputs. No workload may
receive the build credential. Keep the checked lockfile and distinguish
cached actions from fresh measurements.

```bash
bazel test --config=ci --lockfile_mode=error --keep_going //... \
    //:economics_proposal_image_test \
    //qualification/calibration:{replay,farm_fallback,business} \
    //qualification/julia:{frbny,gensys,benchmark,resolve_calibrate} \
    //qualification/households:reference \
    //qualification/gecon:{replication,pymc_followup,test_jax,test_laplace,test_symbolic} \
    //qualification/alternative_solvers:{replication,test_source} \
    //qualification/abm:micro //qualification/dynamic_factor:reference \
    //qualification/dsge:frbny_bayes //qualification/snowdrop:{replication,test_source} \
    //qualification/dynare:{replication,octave,test_inputs} \
    //qualification/coupling:native //qualification/transport:distribution
```

The example requires Bash brace expansion. Both
`//qualification/calibration:raw` and
`//qualification/calibration:raw_projected` require the full approved
Eurostat archive. The first run exceeded 900 seconds during the final
business conversion. The second profile checks the rows and all lookup
domains required by the two national importers before applying the same
native transformations. Only the four business tables are projected.
The strict `//qualification/calibration:farm_survey`
hypothesis is expected to fail on the published bundle. Keep that
rejection distinct from the exact proxy reproduction. See each linked
protocol for additional manual tests, including expensive simulations,
resource-sensitive controls and operator-owned data outside Bazel.
