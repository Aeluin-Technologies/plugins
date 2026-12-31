# Isolated scientific reference tests

This package belongs only to research qualification. No package is installed
in a tenant environment, the SDK, a wheel, a service or an image. The test
driver admits fixed repository scripts only. Bazel verifies compressed inputs
against SHA-256 before sending them to Linux x86_64 BuildBuddy. A fresh private
directory holds Julia, the depot and scratch data for each test. Packages
cannot be obtained through the user's Julia environment. Network denial is
requested via the Bazel test tag and must be enforced by the executor. Neither
offline package settings nor the launcher are a sandbox for untrusted scripts.

Use the repository's BuildBuddy CI configuration. `//qualification/julia:resolve`
runs the Julia 1.10.14 Pkg solver against a frozen
[General](https://github.com/JuliaRegistries/General/tree/a500bcc7f3060921d303a51fcea5039f31f70099)
registry separately for each engine. This reports source versions and Git
trees, without installing packages. Pkg's installed-only filter is disabled
only for resolution. The private solver API is tied to the
[pinned Julia build](https://julialang-s3.julialang.org/bin/versions.json).
Recheck it before any update. Resolution alone does not qualify execution,
data rights, artifact signatures, redistribution or service operation.

## Python–Julia comparison protocol (declared before execution)

Compare CPython 3.13 and Julia 1.10.14 in one Linux x86_64 test action, one
thread, no third-party numerical library. Alternate launch order over four
fresh process pairs for the baseline and five for the follow-up. Cold means a new process with no user cache, while OS file
pages may be hot. Time a no-op process separately. Include runtime startup,
compilation, printed output and shutdown in end-to-end wall and CPU seconds.
Record worker peak RSS, compressed Julia input and unpacked runtime sizes.
Keep these distinct from OCI size, actual transfer, cache hits, storage bills
and monetary costs, which require separate provider telemetry.

Use the same deterministic scalar Float64 model in both languages. Solve
x = a + 0.875 x by fixed-point iteration from zero to a step at most 1e-12
(1,024 iterations maximum). Independently compare with 8a. Estimate the
posterior mean of a slope with N(0,1) prior and unit Gaussian error given
4,096 deterministic observations x = (i mod 17) / 16 and
y = 0.875 x + (i mod 7 - 3) / 32. Simulate 2,048 paths of 64 steps from zero
with the same recurrence and centered uniform innovations. Use integer
Park–Miller 16807 modulo 2147483647 seeded with 17, continued across paths.
Compare the average terminal value, posterior mean and equilibrium on every
run. Require absolute and relative tolerances 1e-10 and finite outputs.

Measure first call, 12 warm calls, then revision of the intercept from 0.125
to 0.25 followed by another 12 warm calls. Record each phase separately.
Use Julia value dispatch on the revision to measure specialization. Measure
precompilation separately for a third revision with intercept 0.375. Python
bytecode compilation and Julia method precompilation have different scopes.
Do not rank compilers by these times. Report nearest-rank p50/p95/p99 and
retain failures. No speed requirement, overall language ranking or inference
about the institutional models follows from this microbenchmark.

[PackageCompiler sysimages](https://julialang.github.io/PackageCompiler.jl/stable/sysimages.html)
could move package loading and selected specializations to build time. Their
embedded dependency versions take precedence over project versions. No custom
image is used here. Adoption requires a separate cold and warm comparison,
including build duration, artifact size, CPU target, licenses, and invalidation
on changes in package closure, Julia version or model revision.

Run `//qualification/julia:benchmark` uncached for timing and retain the whole
test log including hardware, runtime versions, quantiles and largest absolute
difference. Julia's cumulative compile and recompile counters bracket each
three-phase measurement. These counters may include compiler overhead outside
the wall timer. The first call of revision two measures fresh specialization,
not necessarily invalidation of prior machine code. A zero recompile counter
is meaningful. CPython's separate bytecode file is measured but never loaded.
The third Python call therefore provides a numerical comparison only.

## External reference inputs

Each manual native profile has its own source and artifact set and runs in a
separate test action. The script and sibling include files are repository
inputs. The profiled dependency graph is an
[implicit package directory](https://docs.julialang.org/en/v1/manual/code-loading/)
plus Julia's standard library. The test process never calls Pkg.add or
instantiate. The offline depot contains only reviewed platform-specific
[artifacts](https://pkgdocs.julialang.org/v1/artifacts/). Only the FRBNY checkout profile needs a build script, the digest-verified
HDF5 JLL binding generator described below. The Julia process loads from source with compiled
modules disabled. This avoids shared writable caches and is unsuitable for
estimating production startup time.

To update a lock, resolve the exact engine release against a reviewed registry
commit. For each non-stdlib result, verify that the downloaded source tree
matches the registered Git tree and package UUID. Review Project.toml, license
files, build scripts and Artifacts.toml. Select Linux x86_64 glibc artifacts
using libgfortran5 and cxx11 where required. Verify their unpacked Git trees
independently. Record the SHA-256 of every compressed input, keep the same UUID
and version, and repeat licensing and behavioral checks on every change.
The Julia package server may recompress an identical tree. A changed transport
hash requires review even in that case. No runtime fallback to another mirror,
registry or version is enabled.

## Measured scalar results

[BuildBuddy ce76290f](https://app.buildbuddy.io/invocation/ce76290f-341e-4f4f-9517-f9110db4797f)
ran the protocol on an AMD EPYC 9755 executor. All 108 paired evaluations
agreed exactly for all three outputs (maximum absolute difference zero).
At the first revision the observed equilibrium was 0.9999999999935797,
the posterior mean 0.8743320251003348 and the simulated mean 1.0252382998067224.
The reported quantiles are nearest ranks, so both high quantiles of four
samples are the maximum. See [the full measurements](benchmark-results.txt).

| Metric (p50 unless stated) | CPython 3.13.13 | Julia 1.10.14 |
|---|---:|---:|
| Fresh no-op process, ms | 7.704 | 114.055 |
| First model call, ms | 11.695 | 9.786 |
| First call after change, ms | 11.096 | 11.177 |
| Warm solve, microseconds | 7.251 | 0.440 |
| Warm conjugate estimation, microseconds | 320.181 | 5.051 |
| Warm Monte Carlo, ms | 11.221 | 0.434 |
| Warm total p50 / p95 / p99, ms | 11.552 / 15.351 / 19.331 | 0.441 / 0.461 / 0.464 |
| Worker wall time, ms | 324.428 | 271.413 |
| Worker CPU time, s | 0.3234 | 0.2679 |
| Peak RSS, bytes | 25,706,496 | 245,972,992 |

Julia's initial and revised calls included respectively 9.321 and 10.698 ms of
JIT work. Both recompilation counters were zero. Explicit precompilation of two
third-revision specializations took 11.159 ms. Python's separate bytecode file
took 1.819 ms to create. The measured Julia runtime was 174,168,743 compressed bytes and 627,703,760 unpacked regular-file bytes. Python
came from the existing test toolchain. Image and billing comparisons remain
unmeasured. Python reduced startup and memory here, while Julia reduced warm
scalar execution time. These measurements do not cover vectorized Python or
any institutional engine.

## Admission evidence

The Julia archive pin was checked against the upstream [versions
catalog](https://julialang-s3.julialang.org/bin/versions.json) and its
[detached signature](https://julialang-s3.julialang.org/bin/linux/x64/1.10/julia-1.10.14-linux-x86_64.tar.gz.asc)
verified with gpgv against the [Julia release key](https://julialang.org/downloads/manual-downloads/)
with fingerprint `64B779A570972FFF7BFC2B54EAD471E1A1F2C10A`. Routine Bazel
runs check the pinned digest. Reverify the signature on updates.

The manual `//qualification/julia:resolve_dsge` diagnostic is intentionally
separate. General's [DSGE compatibility table](https://github.com/JuliaRegistries/General/blob/a500bcc7f3060921d303a51fcea5039f31f70099/D/DSGE/Compat.toml)
constrained registered DSGE 1.3.0 to JLD2 0.1.3–0.3.3 while the Julia 1.10.14
solver required 0.4.28–0.6.8. The registered release did not resolve. A
different Git checkout needs its own review, resolution and qualification.

### Reproducing the archive audit

Use a dedicated network-enabled BuildBuddy runner with no tenant or deployment
credentials. The ordinary RBE test pool denied public DNS, which is desirable
for the actual reference actions. A separate runner succeeded for the audited inputs. The audit is a transport review only. In each fresh runner
directory place `audit.py` and one reviewed TSV as `sources.tsv`, then run
`python3 audit.py`. Use the source inventory first and the incremental
MacroModelling inventory in a separate run. Each row selects a package by
name, UUID and registered Git tree, or an artifact by name, the literal
`artifact` and its wrapper-declared Git tree. The tool accepts only fixed-host
HTTPS requests without redirects, checks bounded downloads and expansions,
recomputes Git object identifiers in memory, and reports SHA-256 without
extracting files or importing packages. Match output by tree, since a name
can occur at different versions in isolated environments. Keep generated
records out of the signed lock until reviewed. Inspect any build scripts or
artifact declarations flagged by the tool. A digest or a solver result alone
does not approve a package.

BeforeIT 0.6.0 resolved 74 external packages plus three binary artifacts.
ABCredit 0.1.3 resolved 44 packages without additional binary artifacts.
The first profile uses [Zenodo 18698434](https://zenodo.org/records/18698434)
FR and IT inputs. See the [license review](../license_economics.tsv).
In particular WeightVectors, Rmath, ABCredit and the Dynare preprocessor
require separate copyleft consideration. No conclusion of legal independence
or permission to redistribute follows from test process isolation.

### Observed native outcomes

[BuildBuddy 71b09d08](https://app.buildbuddy.io/invocation/71b09d08-59cf-4607-ad52-ee19e7fcf4ee)
passed `//qualification/julia:beforeit` (90.4 s) and
`//qualification/julia:abcredit` (35.3 s). These durations include setup
and model compilation. BeforeIT calibrated France and Italy at 2019Q4 at
two scales, ran reference and shocked paths and reproduced the Austrian
trajectory. For the typed French proposal, seed 1729 and a 1:10,000 scale,
421 of 470 firms changed desired investment in the first quarter and 441
in the fourth. The unmodified four-quarter level of real GDP was 608320.44
and the behavioral variant reached 610921.26 in model units. Results are
sensitive to scale. The Italian 1:1,000 baseline growth error reached 5.28
percentage points against the retrospective target. This is a material
negative result. See the [ABM protocol](../../plugins/economics/src/galadril_plugins/economics/abm/README.md)
for calibration limitations and the independent ABCredit replay.

### FRBNY release and source isolation

Julia 1.8.5 and 1.6.7 archives carry signatures from the retired release
key ending `03D6E495`. The current Julia download instructions advise
against relying on that key. Neither runtime is admitted. No compatibility
range was widened and no release metadata was patched.

The development source is a distinct revision even though its project
still reports 1.3.0. `//qualification/julia:resolve_frbny` selects dependencies
from that revision's [Project.toml](https://github.com/FRBNY-DSGE/DSGE.jl/blob/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb/Project.toml)
only. The full repository contains over 2.7 GB of files. The independent
`//qualification/julia:gensys` test uses only the [unmodified solver](https://github.com/FRBNY-DSGE/DSGE.jl/blob/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb/src/solve/gensys.jl),
the [license](https://github.com/FRBNY-DSGE/DSGE.jl/blob/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb/LICENSE)
and [equation and solution fixtures](https://github.com/FRBNY-DSGE/DSGE.jl/tree/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb/test/models/representative/m1002)
from that commit, each independently pinned. Use the same stability cutoff of
1 + 1e-6 as the original [caller](https://github.com/FRBNY-DSGE/DSGE.jl/blob/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb/src/solve/solve.jl#L47).
Require existence and uniqueness and compare every coefficient in the 68
unaugmented states against the corresponding blocks of the official 84-state
transition, intercept and 24-shock impact matrices with relative and absolute
tolerance 1e-8. This does not test equation construction, state augmentation,
Bayesian estimation, forecast conditioning or the entire DSGE package.

[BuildBuddy 6620446b](https://app.buildbuddy.io/invocation/6620446b-38dd-4206-befc-8956d1f4329f)
passed the isolated Gensys comparison (9.2 s), the MacroModelling revision
test (112.6 s) and the two-task, single-node Ray BeforeIT ensemble (88.2 s).
Other targets in the invocation failed. The [first MacroModelling
attempt](https://app.buildbuddy.io/invocation/30777c5f-c945-41f7-a1ee-4ccf7ec2f986)
failed to find a stable first-order solution. After exact substitution of the
static input-cost relation, the demand impact was 0.01923077 before revision,
0.01298701 after revision, and 0.01923077 after restoration. Maximum absolute
discrepancy against the 20-period analytical responses was 1.74e-18.
MacroModelling 0.3.1 resolved 65 external packages plus three binary artifacts.
Ray workers used separate local depots. The run exercises parallel independent
trajectories and does not qualify networked multi-node scheduling.

The [initial combined multi-seed test](https://app.buildbuddy.io/invocation/56d0093e-645c-4d0b-b6cb-70f29ca81089)
failed on the fine-scale accounting threshold. A nominal discrepancy of
1.257e-7 exceeded the 1e-7 gate. The separate `fine` and `multiseed` profiles
preserve the distinction between fine-scale diagnostics and ensemble evidence.

[BuildBuddy 01d60f03](https://app.buildbuddy.io/invocation/01d60f03-ce6d-49f4-995b-938c85aa4c99)
then passed `multiseed` in 86.0 s and rejected six fine paths on the
independent accounting checks. The fine profile remains unqualified. The
single-node Ray workers produced terminal GDP indices 99.64011511 and
100.0430152 for seeds 1729 and 1730 respectively.

### Separate source metadata

[BuildBuddy 4ebc7b95](https://app.buildbuddy.io/invocation/4ebc7b95-b260-4655-8558-d2ac9a18eed2)
selected 359 package trees, including 109 binary wrappers, from the pinned
FRBNY source project. [The selection](frbny-resolution.tsv) records project,
name, UUID, version and Git tree. The separate [remote blob
audit](https://app.buildbuddy.io/invocation/ab4b624b-03c2-4d85-b8e7-39bfbf455380)
verified the [source inventory](frbny-source.tsv) of 296 Julia files, the
license, project metadata and three Model 1002 fixtures, totalling 4,246,567
bytes. The same-commit [README](https://github.com/FRBNY-DSGE/DSGE.jl/blob/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb/README.md)
was checked separately by Git blob and SHA-256 and included to preserve the
additional notices, bringing the inventory to 302 files. Each row gives
the path, upstream Git blob ID, SHA-256 and length.
These are the files selected from tree
`f07b074e27c2335402c3068838c945cc1b611841` at commit
`c09dfe881f8809f65b8c0f08a761ec6cc456a6fb`. A successful source audit
and dependency solution alone do not constitute a native DSGE.jl build.

### Optional Model 1002 execution

The `//qualification/julia:frbny` target is manual and research-only.
It mounts the selected FRBNY files as a package in a private depot. Verify
the resulting simultaneous-equation coefficients and the augmented transition,
shock impact, intercept and measurement system against the three fixtures
before consuming any impulse response. See the [DSGE test
protocol](../../plugins/economics/src/galadril_plugins/economics/dsge/README.md).
The source project selection is checked against every row in the resolution
snapshot. The [regular](https://app.buildbuddy.io/invocation/4f4a99f4-ea3e-439d-9b7a-f6f7a38085bd)
and [institutional](https://app.buildbuddy.io/invocation/0e9d7ca9-4f77-4f58-a275-d8ca973f4617)
remote audits verified 276 and two new source trees respectively. Together
with the 81 shared package trees these cover the 359 selected external sources.

The first attempted full dependency selection included FFmpeg and Ghostscript
before a licensing concern was identified. The FFmpeg build combines nonfree
and GPL codec options. Do not copy or reuse that earlier build, including
through a shared cache. The current research profile deliberately excludes
GR, Plots and StatsPlots and their exclusive transitive packages. It keeps
247 external source packages from the 359 originally selected, and 27 binary
inputs. The complete resolution remains available as evidence only.
No FFmpeg, Ghostscript, Qt, media codecs or their wrapper packages occur in
the executable lock.

The test makes a private source copy after verifying the pinned inputs. It
imports the declared ColorTypes dependency directly for ShockGroup metadata
in place of StatsPlots, and removes the `plot/` and `packet/` include lines from
the module entry point only, with resulting SHA-256
`599e15c09d5157050783fab87e9bef528bf770c7a8de0a9ebb2972f9b98fc5af`.
There are no substitute modules. The equations, subspecifications, solution and
measurement routines remain unchanged. This is a headless adaptation, and
any result pertains only to that adaptation.

The FRBNY binary subset selects x86_64 Linux glibc, cxx11, libgfortran5,
LLVM 15 and MPICH. In addition to four reused artifact pins, the reviewed
wrapper metadata declares the release URLs and SHA-256 values of 23 inputs.
Their archive bytes are checked before use. Lazy Intel MKL,
Intel OpenMP, oneTBB and alternative MPI providers are outside this run.
These source and artifact pins provide no permission for redistribution.
See the separate license review for excluded providers and redistribution risks.

HDF5 0.16.16 needs a generated provider declaration. After matching a second
SHA-256 pin the test runs the upstream [HDF5 build
script](https://github.com/JuliaIO/HDF5.jl/blob/v0.16.16/deps/build.jl) with
no ambient system library settings. Its default branch writes the JLL
binding into the temporary package directory. The scientific process uses
optimization level one and a 1,500 MB garbage-collector hint. The hint is
not an enforced memory limit.

The first headless attempt [failed in
initialization](https://app.buildbuddy.io/invocation/249486e0-8a49-4ae4-aefe-bb58739ae9ee).
StateSpaceRoutines brings in Tracker, NNlib and KernelAbstractions, which
eagerly load GPUCompiler and require the LLVMGPU artifact even for this CPU
test. The expanded artifact selection follows the pinned wrapper digests for
that compiler stack and the CPU OpenCL backend. No GPU execution is claimed.

The next [source initialization](https://app.buildbuddy.io/invocation/fdc6b2ce-8979-4589-8b9f-5550bf9ae173)
identified an implicit StatsPlots re-export of `Colorant` in the upstream
`ShockGroup` type. The current profile imports the project's already declared
ColorTypes provider directly. This preserves the model metadata without
loading the excluded plotting stack.

### Fine-scale numerical diagnostics

The combined [widened-precision experiment](https://app.buildbuddy.io/invocation/f5c5d358-1fe8-4d77-8dd4-3aade9537472)
timed out at the 500 second subprocess limit. Two independent country
tests [passed](https://app.buildbuddy.io/invocation/78416d92-6455-43f9-80b3-891ec8c0ecc0)
with the same limit, in 161.2 and 176.4 seconds. The maximum measured
independent accounting gap over the six widened trajectories was
2.998e-9. See the [experiment notes](../abm/README.md) for the numerical
intervention. These runs do not qualify the original fine-scale algorithm.

The separate `eu27` target combines the original two verified input files
with 25 additional [country pins](../abm/eu25.json). Each calibration remains
an independent national simulation. No aggregation to a coherent joint
European economy is implied.

### Model 1002 result

The [headless FRBNY test](https://app.buildbuddy.io/invocation/ab30b0fa-1693-447d-92e5-ffacf97884de)
passed in 129.2 seconds. It constructed Model 1002 subspecification ss10
from the pinned development sources, built the equilibrium equations, solved
the augmented system and constructed the measurement equations. All five
equilibrium arrays, three state-system arrays and four measurement arrays
matched their same-commit reference files within the predeclared 1e-8
tolerance. The transition spectral radius was strictly below one.
The test checked the innovation and nominal-rate labels and emitted 20
quarterly deviations of all 19 observables for a one-standard-deviation
monetary shock. No posterior estimation, real-time forecast reproduction,
unmodified package qualification, or production performance claim follows.
A [second run](https://app.buildbuddy.io/invocation/c337a2cb-1a81-4230-a734-d745279c0374)
passed both the full headless source check and the independent Gensys
comparison. The native harness now also compares every emitted impulse
value against the Python `model1002` recursion on the same fixtures, requiring
20 ordered rows of 19 finite observations and absolute error at most 1e-8.
The [recorded solver output](https://app.buildbuddy.io/invocation/493e6050-2291-4c40-b80d-f12a9a9af613)
showed maximum absolute discrepancies of 1.2491e-16 for the structural
equations, 2.4923e-12 for the transition system and 8.3933e-14 for the
measurement system. An independent Python check of the emitted 380 impulse
values found a maximum absolute discrepancy of 1.3434e-14. This is
fixed-parameter numerical agreement on the ss10 test specification.
The [integrated comparator rerun](https://app.buildbuddy.io/invocation/3ae9d8e8-5c65-4357-be6e-971c86b3f12f)
reproduced that maximum impulse error in 113.7 seconds and passed the
separate comparator tests in 1.2 seconds.

The initial broader profile [failed](https://app.buildbuddy.io/invocation/9efab05b-6757-4154-b760-83200d72fecc).
It is excluded from reuse for the licensing reasons above.

[BuildBuddy 57904d31](https://app.buildbuddy.io/invocation/57904d31-aa01-4b0a-bf47-d9098295962d)
rejected the full EU27 target. Fifty of the 54 country and scale pairs
emitted results. Luxembourg and Malta failed at both 1:1,000 and 1:10,000.
The separate `small_states` target replays the rejected cases. The partial
sample must not be presented as complete EU coverage.

[BuildBuddy 68fe0c76](https://app.buildbuddy.io/invocation/68fe0c76-3480-4977-90e8-b4d703872e4c)
reproduced the four expected rejections. Positive initialized output with
zero input productivity led to infinite material inputs for two firms in
Luxembourg and one in Malta at both scales. Initial nominal GDP was already
nonfinite. The diagnostic passed by reproducing the fault. The simulations
remain rejected.

### Follow-up timing protocol

The initial four-process sample did not satisfy the aggregate evaluation's
minimum of five. For the follow-up, use five fresh process pairs and preserve
the same kernels and all 12 warm iterations per revision. In addition report
the median of the first ten warm calls within each process, then the median,
minimum and maximum of those five process summaries. Retain the full pooled
timings and nearest-rank percentiles. Record kernel SHA-256 values and the
digest of 4,096 little-endian binary64 input pairs followed by 131,072
little-endian binary64 centered innovations. Report the logical regular-file
sizes of the available runtime trees. Archive bytes are not evidence of
actual network traffic or physical storage charges.

[BuildBuddy 191e3c23](https://app.buildbuddy.io/invocation/191e3c23-14a8-4737-a3ac-ddef0fda29df)
ran this follow-up on an AMD EPYC 9754. All 135 paired evaluations agreed
exactly on all three outputs. The [full measurements](benchmark-five-results.txt)
include the Linux kernel, digests and pooled percentiles. The table shows
medians [minimum, maximum] over five processes. The warm rows use the
first-ten summary above. End-to-end totals include all 27 calls per worker.

| Metric | CPython 3.13.13 | Julia 1.10.14 |
|---|---:|---:|
| Fresh no-op process, ms | 15.967 [15.822, 16.161] | 214.714 [164.213, 219.817] |
| First call, ms | 18.813 [18.394, 20.304] | 43.636 [43.046, 45.313] |
| First call after change, ms | 18.554 [18.089, 19.403] | 46.095 [44.960, 48.862] |
| Warm solve, microseconds | 12.575 [12.489, 12.850] | 0.582 [0.556, 0.606] |
| Warm estimation, microseconds | 501.165 [492.913, 505.165] | 10.396 [10.396, 10.396] |
| Warm simulation, ms | 17.783 [17.610, 18.393] | 0.563 [0.561, 0.564] |
| Warm total, ms | 18.305 [18.121, 18.911] | 0.574 [0.571, 0.575] |
| Warm total after change, ms | 18.278 [18.186, 18.855] | 0.575 [0.574, 0.576] |
| Bytecode or explicit method compilation, ms | 2.432 [1.191, 2.761] | 45.595 [44.225, 49.087] |
| Worker wall time, ms | 538.553 [525.400, 556.897] | 538.459 [508.853, 545.578] |
| Worker CPU time, s | 0.533 [0.522, 0.545] | 0.528 [0.500, 0.538] |
| Peak RSS, MiB | 26.625 [26.625, 26.625] | 244.621 [244.461, 244.660] |

Julia spent a median 43.027 ms in initial JIT compilation and 45.433 ms
specializing after the change. All measured invalidation recompilation
counters were zero. Python started faster and used less memory. Julia's
shorter warm calls offset its startup and compilation costs for this run,
with overlapping end-to-end ranges. The logical Python toolchain size was
633,638,923 bytes and Julia's unpacked runtime was 627,703,760 bytes.
These are different kinds of installation. In this experiment Python's archive size, actual
transfer, storage charges and image sizes remain unmeasured.

### CalibrateBeforeIT offline profile

`//qualification/julia:resolve_calibrate` [resolved 86 package trees](https://app.buildbuddy.io/invocation/154d8b02-de9c-403c-af2e-308eed810eeb)
against the same General registry and Julia 1.10.14. The
[upstream project](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/Project.toml)
is unregistered. Its codeload archive was checked file by file against
the Git blob identities of that commit, including the module and bundled
tests. The [research lock](calibrate.lock.json) pins its SHA-256 separately
from General sources. The archive retains its top-level directory. The
standalone resolver uses the external dependencies imported by core code,
including Interpolations and BeforeIT, and the declared DuckDB_jll
constraint. It pins BeforeIT to 0.6.0. Julia supplies the standard libraries.
No GUI or developer session is needed, so Plots and Revise are outside this
profile. The upstream module itself stays unedited.

Seventy-seven registered package trees reuse reviewed transport digests.
Nine additional source archives totaled 1,128,416 bytes. Their Git tree
identities were checked against the solver output before recording SHA-256.
The existing OpenSpecFun, Rmath and Zstd artifacts are joined by
[DuckDB_jll 1.5.6+0](https://github.com/JuliaBinaryWrappers/DuckDB_jll.jl/blob/7ab9f211c04671120bd192b70da45406d3063be1/Artifacts.toml)
for x86_64 Linux glibc cxx11. DuckDB.jl 1.5.5 and QuackIO 0.1.5 are
the resolved wrappers. Keep networking blocked and the depot and home
private. Do not fetch database extensions or CSV test fixtures. The two
pinned FR and IT objects are distinct from raw tables. Resolution verifies
selection only. See [the calibration protocol](../abm/README.md) for the
scientific checks. This is a private research profile with no redistribution
or deployment approval.

The [offline selection replay](https://app.buildbuddy.io/invocation/5da07d95-b8ac-4985-bceb-874b96b54c19)
now rejects any difference between Julia's 86 resolved names, UUIDs,
versions and tree IDs and the rows derived from the CalibrateBeforeIT lock.
The [transport experiment](../transport/README.md) separately measures
compressed bytes, local socket traffic and allocated storage.
