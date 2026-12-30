# Production contribution and withdrawal

This test binds the public Economics recipe to the effective program from
[GOL 615ddd2](https://github.com/Aeluin-Technologies/GOL/commit/615ddd2f99bf76baa701cb89a7366b8d6f3de1ff).
Use that exact source and its lock with Rust 1.98.1. From the plugins root
with the reviewed Economics distribution installed, run the following
against a sibling GOL checkout. Preserve the archive on mismatch.

```bash
set -euo pipefail
test "$(git -C ../GOL rev-parse HEAD)" = 615ddd2f99bf76baa701cb89a7366b8d6f3de1ff
test -z "$(git -C ../GOL status --porcelain)"
(cd ../GOL && cargo build --locked --release -p galadril-ontology --example science_compile)
compiler=../GOL/target/release/examples/science_compile
q=qualification/composition
for model in baseline candidate; do
    uv run --no-sync python "$q/effective.py" emit "$model" | "$compiler" | cmp "$q/$model.cert" -
    uv run --no-sync python "$q/effective.py" emit "$model" | "$compiler" --effective | cmp "$q/$model.json" -
    uv run --no-sync python "$q/effective.py" verify "$model" < "$q/$model.json"
done
```

BuildBuddy target `//qualification/composition:test_effective` checks the
archived bytes without a compiler dependency. Recompilation above is an
independent step. Compare the same 500 capital, productivity and price
triples per model using seed 92127, uniform on [0.1, 2.5]. The numerical
oracle is the closed-form solution. Fix alpha at 0.33, the imported
input share at zero or 0.10, beta at 0.99 and leisure weight at 2.
Require maximum absolute residual below 1e-10. Both maxima were
4.44e-16 across 4,000 baseline and 4,500 candidate equations respectively.
The GOL compiler merges the contributor's production constraint into
the owner's simultaneous block. A substituted solver, shifted state,
tampered coefficient, altered operator or missing withdrawal footprint
must fail.

The contributor's removal invalidates both `energy.production` and
`economics.solve`. Reverting requires requalifying the baseline solver.
Use only recompiled certificates under current authority for a real replay.
Repeated hexadecimal digits here stand for test artifacts and history.
They cannot activate a Registry binding. The example uses fixed synthetic
parameters. The [French exercise](../energy/README.md) independently
tests whether the structural assumptions fit an observed sample.

A local authorized-code replay used Galadril `d31b268a` with independently
regenerated certificate bytes for both recipes. Passing each archive
and fresh result to `amarth.cooperation.impact.replay` and calling
`withdraw(candidate, "energy", baseline)` returned exactly the two
invalidated actions above and one proposed action, `economics.solve`.
The historical evidence remained unchanged. This tested the advisory
projection only. No tenant transaction or service call was involved.

Independent review replaced the production equation with the identity
`y = y`. Every residual still passed. The oracle now checks separate
SHA-256 commitments to the full input recipe and full effective output
before evaluation. Any byte change requires a new review, including
changes to obligations, relations or fingerprints. Archive equality
alone cannot verify scientific meaning, ownership or authority.
