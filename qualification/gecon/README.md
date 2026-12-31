# Optional gEconpy replication protocol

Run only on the Linux x86-64 isolated BuildBuddy test worker with the
dedicated gecon_pip hub and no network. Use Python 3.13 and the hashes in
requirements.txt. This worker accepts two generated GCN programs only.
Do not load user-authored files. All caches and models are test-local.
Do not distribute the worker or add the engine to the economics wheel.

## Acceptance criteria before execution

1. Check version 2.5.1, parse both optimization problems, keep the unit
   marginal-cost variable, and reject a nonsquare system.
2. Require the candidate to gain exactly two variables and equations
   (fuel choice and price process). Verify the fuel FOC independently of
   labels by requiring an equation that vanishes for two distinct feasible
   factor-price combinations and fails when the import expense doubles.
3. At unit TFP and price, evaluate every derived equation on the analytic
   allocation, including the Euler condition across dates. Require maximum
   absolute residual under 1e-8. Require the engine's declared steady state
   to agree with the analytical allocation within the same tolerance.
4. Redifferentiate after changing only the candidate's cost objective to
   charge the fuel expense twice. The original allocation must then fail
   the changed fuel optimality condition by more than 1e-3.

This is a symbolic and deterministic steady-state replication. No
posterior, empirical data, or cross-country evidence is implied.

## Provenance and isolation

[PyPI version metadata](https://pypi.org/pypi/geconpy/2.5.1/json)
pins the Python-only wheel to SHA-256
`48338c56175d176750c8b26a3c847d357f6afefba87371a54ba0a24d84064b34`.
The inspected wheel contains the GNU GPL version 3 text in
`geconpy-2.5.1.dist-info/licenses/LICENSE`. Its example models are unused.
There is no redistribution clearance for this engine, its bundled models
or the transitive dependency set. Research isolation alone does not grant
one. The isolated test uses our own generated constraints and objective,
without an external calibration or observation file.

The Python 3.13 Linux x86-64 lock contains 63 exact distribution versions
with SHA-256 alternatives. Regenerate with the command in its header and
review every change before fetching binaries. The separate Bazel hub
accepts wheels only. The test target links the standard-library energy
primitives directly to avoid importing the general plugin dependency graph.
The engine uses FAST_COMPILE and CPU binary64. The worker's test directory
contains all writable caches and the short-lived GCN files. Network denial
must also be enforced by the remote execution environment. A test tag alone
does not certify enforcement.

Run the manual target `//qualification/gecon:replication` with the repository's
BuildBuddy configuration and Linux x86-64 target platform. No engine import
is required for the economics installation or its unit tests. The program
compares residuals via symbolic substitution and requests the analytical
steady state through the engine. A supplied steady state is a check of
interoperability, not an independent numerical root search.

The test installs a [CPython audit hook](https://docs.python.org/3.13/library/sys.html#sys.addaudithook)
before the scientific import to reject audited connection, transmission
and DNS calls. It exercises the hook using a synthetic audit event without
opening a socket. This diagnoses unintended Python network calls. Native
code and child processes still require the external worker boundary.

## Replication evidence

The initial BuildBuddy profile failed before model evaluation. ArviZ
Stats 1.4.0 suppressed a missing optional dependency and ArviZ Plots
could not import ecdf. Explicit runfiles for the locked xarray integration
and a direct import probe resolved the failure.

BuildBuddy invocation `3b296d3d-28c7-49cf-bad3-b4eb2a9e95d4` passed the
manual target with the following values.

| Quantity | Baseline | Imported energy |
| --- | ---: | ---: |
| Equations / variables | 11 / 11 | 13 / 13 |
| Maximum absolute residual | 8.882e-16 | 4.441e-16 |
| Maximum supplied steady-state difference | 0 | 0 |
| Derived fuel conditions | 0 | 1 |
| Absolute fuel residual after objective intervention | inapplicable | 1 |

The engine evaluated the steady-state identities supplied in the program.
Only the fuel equation was checked at a second price. The intervened
objective is recompiled, and the changed FOC is evaluated at the prior
allocation. This does not solve a new distorted equilibrium. PyTensor
reported that it ignored the device flag, which was subsequently removed.
The run did not independently verify infrastructure network policies.

## Python engine comparisons on French production

The [engine protocol](ENGINE_PROTOCOL.md), SHA-256
`cba659bdea8b77329ea8bb14a2feb3bba2f8021394379a0be94ecb068c7a48ec`,
preserves the [French data](../energy/README.md), 99 training transitions,
conditional assumptions and [reference prior](PYMC_PROTOCOL.md). It checks
whether implementations encode the same statistical object. These tests
cannot rehabilitate the rejected C2 calibration.

Each target is manual, CPU-only, restricted to Linux x86-64, and uses
the existing test profiles. The [household lock](../households/requirements.txt)
retains its JAX and jaxlib 0.12.2 versions. Only the NumPyro comparison
requires three additional pinned wheels, NumPyro 0.23.0,
multipledispatch 1.0.0 and tqdm 4.70.2. No deployment dependency changes.
The other comparisons reuse the unmodified gEconpy profile. Keep the two
wheel closures in separate test processes. Use the same BuildBuddy
configuration as the other manual qualifications.

### Numerical tasks and fit

- `//qualification/gecon:test_symbolic` constructs the Gaussian sum of
  squares from sufficient statistics, differentiates with [SymPy 1.14.0](https://docs.sympy.org/latest/tutorials/intro-tutorial/calculus.html)
  and substitutes each four-dimensional test point. It also compiles a
  separate observation loop with [Numba 0.68.1](https://numba.readthedocs.io/en/stable/user/performance-tips.html),
  requiring a nopython signature and retaining default strict arithmetic.
  Symbolic differentiation is useful for a compact algebraic oracle.
  The compiled loop supports repeated evaluation of known derivatives
  and still requires independent checks when the equation changes.
- `//qualification/gecon:test_jax` builds a vector of
  [NumPyro Normal log probabilities](https://num.pyro.ai/en/stable/distributions.html)
  and uses CPU [JAX differentiation](https://docs.jax.dev/en/latest/_autosummary/jax.hessian.html)
  with JIT and binary64. Both gradient and Hessian come from the same
  distribution expression. This tests NumPyro's likelihood contribution,
  without running NUTS, variational inference or a GPU workload.
- `//qualification/gecon:test_laplace` uses
  [pymc-extras](https://www.pymc.io/projects/extras/en/stable/generated/pymc_extras.inference.fit_laplace.html)
  0.20.0 with PyMC 6.5.1. The fit group provides the joint mode and
  inverse Hessian. The requested 16 deterministic-seed approximation
  draws are unused in the statistics. This method checks local curvature
  when a regular interior mode is available. It cannot certify tail
  probabilities in non-Gaussian, constrained or multimodal models.

The derivative oracle forms residuals r and design X. With log scale s
and precision w = exp(-2s), the first three score entries are w X'r.
The last is w r'r - n. The Hessian consists of -w X'X, cross terms
-2w X'r and scale entry -2w r'r. Each kernel evaluates all 21 scalar
entries at the three declared points, twice. The sum-of-squares,
observation-loop and automatic-differentiation formulations use the same
normalized sample. No timing superiority is inferred.

The Laplace comparison uses the same constant-Jacobian transformation,
then returns to original log price units. At the joint mode the residuals
are orthogonal to the design, so the scale and coefficient cross terms
vanish. The joint scale estimate is RSS / 99 in variance units. The exact
marginal Student variance instead uses RSS / 94 in the numerator, giving
the specified square-root ratio. This difference is expected even with
perfect numerical optimization.

The [Python license inventory](../license_economics_python.tsv) records
the added wheels and embedded license digests. NumPyro is Apache-2.0,
multipledispatch uses BSD-3-Clause and tqdm carries both MPL-2.0 and MIT
terms. No worker redistribution approval follows from the numerical test.

### Engine comparison evidence

[BuildBuddy invocation 852fe355-7c61-4ccf-85ca-eb024c19f9fc](https://app.buildbuddy.io/invocation/852fe355-7c61-4ccf-85ca-eb024c19f9fc)
passed both derivative tests. The maximum absolute discrepancies were
5.68e-14 for SymPy, 3.69e-13 for Numba and 1.71e-13 for NumPyro with JAX.
These checks cover this Gaussian density, its score and its Hessian.

The initial Laplace test failed. The adapter assumed the fit vector of
four distinct scalar variables followed declaration order. The selected
entry, converted to price units, was -0.008540260323653. Independently
computing the transformed lag coefficient and applying that conversion
gave -0.008540260323668. The adapter now declares a single flat vector
with four explicitly indexed coordinates. This preserves likelihood,
prior, zero initialization, optimization settings and thresholds. It
removes dependence on scalar variable ordering during model transforms.

[BuildBuddy invocation b03d5154-3cbc-4fd2-ae97-69e59c60714c](https://app.buildbuddy.io/invocation/b03d5154-3cbc-4fd2-ae97-69e59c60714c)
passed the revised Laplace test and reused the two successful derivative
tests from cache. The mode was 0.00007915908463 and the local Gaussian
standard deviation was 0.003153031652. Both passed their analytical
comparisons. The exact t standard deviation was 0.003235802461. The
Gaussian probability of a negative slope was 0.4899853246, lower than
the exact 0.4901638563 by 0.0001785317. Neither resolves the sign.
