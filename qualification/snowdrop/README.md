# Snowdrop linear solver qualification

## Protocol before comparison

The experiment compares the exact upstream `solve_quadratic_equation`
function at revision `ec92f70f48f0fd54bbb4089656d75a92b41b393f` with
the economics QPM stable-subspace implementation. Run only as an
opt-in network-blocked test. No customer data or model code. Use the
existing pinned Python 3.13 numerical profile in this checkout. Reject
unknown or altered inputs before producing the test-only module.

* Match all quarterly equations in the [QPM](../../plugins/economics/src/galadril_plugins/economics/qpm/README.md).
  Include the ex ante real rate, three auxiliary forecasts and two
  inflation lags. All histories start at zero. Use float64.
* Use inflation reaction coefficients 2.0 and 1.5. For each, compare 40
  quarters for no innovations, a +25 annualized bp policy innovation,
  a +1 percent demand innovation, a +1 annual pp price innovation and a
  fully announced mixed path. Innovations vanish after the last date.
* Reject a nonfinite, singular or nonconvergent result. Require full-rank
  current and reduced matrices, a transition spectral radius below 1−1e−7
  and absolute residuals below 1e−9 for transition, innovation and expected
  future-shock matrices and all original equations. Verify stable radius
  and every output gap, annualized inflation and nominal rate to absolute
  tolerance 1e−8. Require a second-quarter contraction after tightening.
  Fail on upstream iteration warnings even if a candidate matrix returns.
* This checks numerical agreement given the assumptions. It makes no
  empirical claim. A match does not establish support for nonlinear
  models, estimation, Snowdrop model loading or a complete installation.

## Provenance and admissibility

[Snowdrop 1.0.11 metadata](https://github.com/gumilevskij/Framework/blob/ec92f70f48f0fd54bbb4089656d75a92b41b393f/pyproject.toml)
declares LGPL-3.0-or-later. The [repository license](https://github.com/gumilevskij/Framework/blob/ec92f70f48f0fd54bbb4089656d75a92b41b393f/LICENSE)
contains GPL version 3. These signals have not been reconciled.
The [paper](https://doi.org/10.21105/joss.08197) describes additional
linear and nonlinear algorithms, model files and estimation. Its license
does not determine the terms of the software or example models.
Research only. No redistribution clearance is inferred from separation,
and no upstream code or models belong in the economics wheel.

Upstream metadata and requirements pin NumPy 1.26.4 and SciPy 1.11.4,
incompatible with the existing Python 3.13 numerical profile. The full
package, YAML and Python authoring, model import graph, generalized Schur
and nonlinear ABLR/LBJ paths are outside this run. No dependency was
installed or relaxed. The evaluated code is the original upstream
[solver](https://github.com/gumilevskij/Framework/blob/ec92f70f48f0fd54bbb4089656d75a92b41b393f/snowdrop/src/numeric/solver/BinderPesaran.py#L168-L253)
on different numerical dependencies.

The Bazel repository rule retrieves one 11,340-byte file with SHA-256
`6eaab3e95df087945381cb7f5c77e18628b14b95fb7b4031f026ccc8c8eda36d`.
A bounded test-only step verifies size and digest before retaining only
lines 1–10 (notice and numerical imports) and 168–253 (the standalone
function), including original line endings. The resulting 3,170 bytes
must match SHA-256
`9cb9dbe588ef282aca3a3b1b10c02e728a0bd88f89634ac7b93d73f3b8a82dd6`
both at extraction and before import. The source and test artifact stay
outside version control. The solver receives only the fixed matrices in
`replication.py`. No model parser, user-authored equations or installer
runs. The solver's maximum-iteration branch prints a warning and returns
a candidate. This gate rejects that branch explicitly.

## Independent equilibrium equations

Let the nine coordinates be output, inflation, nominal and real rates,
inflation forecasts one to three quarters ahead and inflation lagged one
and two quarters. The lead of forecast three represents the fourth lead.
The lag of lag two represents the third lag. With lead, current and lag
matrices F, C, L and innovation loadings P, the homogeneous transition A
satisfies `(C + F A) A = −L`. Define `D = C + F A`.
Snowdrop's impact R, news Z and normalized inverse W must satisfy
`D R = −P`, `D Z = −F` and `D W = C`. The constant must vanish.
Backsolve `b[t] = R e[t] + Z b[t+1]` with zero terminal news, then use
`x[t] = A x[t−1] + b[t]`. Compute one additional transition to check
the final period. Residuals include all nine equations at every date.
The mixed path places demand −0.5 in quarter 5, supply +0.75 in quarter
7 and policy +0.25 in quarter 8. The independent economics solver tests
the Blanchard–Kahn root count and jump rank. This upstream routine alone
does not certify equilibrium uniqueness.

## Evidence

Local offline numerical comparison on Python 3.13.15, NumPy 2.5.4 and
SciPy 1.18.1, with one OpenBLAS thread. Both settings passed all five
paths, totaling 1,200 compared economic values.

| Inflation response | Stable radius | Maximum residual | Maximum path or radius difference |
| ---: | ---: | ---: | ---: |
| 2.0 | 0.913060296926 | 3.41e−13 | 2.16e−12 |
| 1.5 | 0.926368912887 | 1.33e−12 | 7.83e−12 |

Three negative tests rejected malformed source or kernel bytes, an
upstream warning, and an invalid candidate. The manual BuildBuddy
targets are `//qualification/snowdrop:test_source` and
`//qualification/snowdrop:replication`. Run with the repository CI
configuration. These targets do not certify the full Snowdrop runtime.

[BuildBuddy](https://app.buildbuddy.io/invocation/b1146651-3310-4ea1-bf92-1173502785d8)
also passed the source controls and the replication in 0.8 and 0.9 seconds,
respectively, in the offline test environment.
