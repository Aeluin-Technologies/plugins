# Julia capabilities and qualification boundaries

## Source review

The links below point to the exact modules inspected. The [source inventory](sources.tsv)
pairs them with package versions, declared Julia compatibility, upstream project
URLs and SHA-256 digests of the project, entry module and README. Compatibility
strings are Julia Pkg constraints. Direct compatibility does not imply a
resolvable shared environment. Review records alone add no dependencies.

### Institutional engines

[ModelConstructors 0.2.6](https://github.com/FRBNY-DSGE/ModelConstructors.jl/blob/87bf1776baae4a54ea669174d9cbcbb5a0176dd6/src/ModelConstructors.jl) exposes parameters, transformations,
priors and regime-dependent counts. Preserve each untransformed parameter,
its scale, bound, prior and regime index alongside the pinned specification.
Check a round trip through the native transformation before allowing any
parameter update. An array with the right length can still silently reorder
a prior. The current [headless ss10 exercise](../julia/README.md#model-1002-result)
builds the native model and solves at the reference parameters.

[StateSpaceRoutines 0.4.3](https://github.com/FRBNY-DSGE/StateSpaceRoutines.jl/blob/a7d8428bdab1ad2a55beaadff31d60fc8bb13ce3/src/StateSpaceRoutines.jl) supplies Kalman filtering, likelihoods
and smoothers. Compare likelihood increments and filtered state covariances
quarter by quarter with identical initial covariance, missing-data masks,
vintage and observation order. Smoothing uses later observations and must be
excluded from real-time predictions. [SMC 0.1.16](https://github.com/FRBNY-DSGE/SMC.jl/blob/71f329f6200ef65e411c320b90a77e7bc532d7ca/src/SMC.jl) supports particle mutation,
resampling and marginal data density diagnostics. Preserve the prior, schedule,
seed, resampling events and weighted particle cloud per vintage. Require a
restart comparison and effective sample size diagnostics before accepting a
posterior or constructing conditional forecasts. Neither those posterior checks
nor an institutional forecast follow from the observed 380 impulse values.

[Dynare 0.10.4](https://github.com/DynareJulia/Dynare.jl/blob/3403dc98c224b97be2b1ff4d04910f2ca1c18b40/src/Dynare.jl) exposes its own preprocessing, parsing, forecast, impulse and
smoothing interfaces. Its preprocessor and generated program would require
isolated execution, explicit generated-source identity and a comparison with
the [Octave exercise](../dynare/README.md) at the same parameterization,
timing convention and shock normalization. Presence of DynarePreprocessor
under MacroModelling does not qualify this Julia engine. Preserve the
[direct MacroModelling test](../julia/README.md) for mutable equation
changes inside immutable revisions.

### Alternative numerical and behavioral methods

| Candidate | Matching scientific operation | Admission decision and comparison |
|---|---|---|
| [MacroEconometricModels 2.2.2](https://github.com/FriedmanJP/MacroEconometricModels.jl/blob/5581f91e494483fd8179ba3121927098bd54def3/src/MacroEconometricModels.jl) | VAR, VECM, structural identification and nowcasting | This revision requires Julia 1.13, outside the 1.10.14 profile. A separate runtime needs a common lag order, deterministic terms, release mask and horizon-by-horizon comparison. |
| [ModelingToolkit 11.50.1](https://github.com/SciML/ModelingToolkit.jl/blob/ab2556bd11e5d4772c658741ea402d8d2e4d770b/src/ModelingToolkit.jl) and [Symbolics 7.56.5](https://github.com/JuliaSymbolics/Symbolics.jl/blob/514b5aecc42bec547711afb53653ea8437d00dc6/src/Symbolics.jl) | Structural reduction, symbolic substitution and differentiation | Retain a map from each eliminated equation to the original typed revision. Evaluate residuals in original units and compare Jacobians by finite differences away from kinks. Do not equate an ODE reduction with a forward-looking expectations solution. |
| [DifferentialEquations 8.1.2](https://github.com/SciML/DifferentialEquations.jl/blob/4d09b717d13107bcf6010571d67135485a131058/src/DifferentialEquations.jl) | Continuous-time stock dynamics between discrete shocks | This entry module reexports SciMLBase and OrdinaryDiffEq. Compare Tsit5 and Rodas5P to a known stock path at the same observation times. Pin tolerances and stop at policy changes. A stochastic solver requires a separate dependency check. |
| [Turing 0.49.1](https://github.com/TuringLang/Turing.jl/blob/85770380ed2b7d11fa0be183236c2dc51a32aae8/src/Turing.jl) | Declarative posterior and NUTS sampling | Compare against the conjugate scalar posterior with fixed data and prior. Require multiple seeds, convergence diagnostics, effective sample sizes and predictive coverage. The deterministic posterior benchmark contains no MCMC timing. |
| [JuMP 1.33.0](https://github.com/jump-dev/JuMP.jl/blob/454c8402bc32eb59c2f75f8fb9531e4b98d91562/src/JuMP.jl) | Constrained allocation or policy optimization | A separate optimizer and its tolerances must be pinned. Require primal feasibility, dual residuals, slackness and sensitivity to binding constraints before feeding a solution into the next period. |
| [Agents 7.1.3](https://github.com/JuliaDynamics/Agents.jl/blob/6d84d632b75e3488646aa55d48f3b59ac89a09bf/src/Agents.jl) | Standard time-stepped or event-driven populations | Compare event ordering, population conservation and RNG allocation to a toy ledger. Changing scheduling can alter a credit cascade. Retain the native BeforeIT scheduling for institutional runs. |
| [ABCredit 0.1.3](https://github.com/bancaditalia/ABCredit.jl/blob/14d7d5a53c07142234b88812aadcad5464c9d628/src/ABCredit.jl) | Separate credit and firm dynamics | The [isolated execution](../abm/README.md) is a distinct mechanism check. It cannot inherit BeforeIT's calibration or provide evidence for France by relabeling its output. |
| [CalibrateBeforeIT 0.1.0](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/src/CalibrateBeforeIT.jl) | Eurostat table combination, interpolation, euro membership and initial accounts | Use frozen raw tables, log each imputation and reconcile initial accounts against the published calibration. Distinguish replay of inputs from the independent [BeforeIT simulations](../julia/README.md). |

### Data boundaries

[Unitful 1.30.1](https://github.com/JuliaPhysics/Unitful.jl/blob/34fb8b5a8f281f4e48334553c87d8c062537f6cc/src/Unitful.jl) provides dimensions and explicit conversions. Require
dimension checking before stripping units. Euros in different price bases,
a percentage and a percentage-point change still need economic semantics.
[DataFrames 1.8.3](https://github.com/JuliaData/DataFrames.jl/blob/909d65ed591162dc0f5d4884986dd00bb42c398d/src/DataFrames.jl) is already present in native profiles. Assert the
expected key cardinality and unique area, period and vintage after joins.
[Arrow 3.0.0](https://github.com/apache/arrow-julia/blob/cd08b590a90ccdc1012106e8c4d5b48edf75fd85/src/Arrow.jl) provides table, IPC and write paths. Qualify cross-language
batches using null versus NaN, dictionary order, time zone and unit metadata,
schema identity and truncated-buffer rejection. Current tests transport
archives and parse numeric rows. They establish no Arrow compatibility or
batch throughput.

## PackageCompiler decision

[PackageCompiler 2.4.7](https://github.com/JuliaLang/PackageCompiler.jl/blob/9f4ba020fdf3e82f05841d774d4d31417dff70ba/src/PackageCompiler.jl) declares Julia 1.10 compatibility.
Its source tree and DifferentialEquations are already in the
[headless FRBNY lock](../julia/frbny.lock.json). That source inventory
alone provides no benchmark of a compiled system image. The
[sysimage guide](https://github.com/JuliaLang/PackageCompiler.jl/blob/9f4ba020fdf3e82f05841d774d4d31417dff70ba/docs/src/sysimages.md)
and [application guide](https://github.com/JuliaLang/PackageCompiler.jl/blob/9f4ba020fdf3e82f05841d774d4d31417dff70ba/docs/src/apps.md)
distinguish loading a custom image with Julia from producing a relocatable
application. For the stable worker candidate, use an incremental image built
from a reviewed package project and an offline representative execution file.
Its purpose would be to precompile frequent specializations. Keep proposed
models, credentials, calibration data and user-generated code out of the
build. Supply an explicit fleet CPU target and pinned compiler. The inspected
source checks `JULIA_CC` before searching for GCC or Clang on Linux, so the existing standalone Julia input
does not by itself establish a reproducible build.

Embedded dependency versions take priority when the system image is loaded.
Key the image on Julia, CPU, compiler, package and artifact closure, image
flags, trace workload and code revision. Keep a clean restart path on every
key change. A new parameter value can still trigger new method specialization.
The [five-process run](../julia/README.md#follow-up-timing-protocol)
recorded 43.027 ms initial and 45.433 ms revised JIT medians with no
invalidation recompilation. Neither value bounds the improvement in startup.

Require another five cold and warm pairs with the same numerical gate and
a measured image delta before adoption. At N launches compare the build
time plus actual distribution and extraction time over all distinct replicas
plus N measured worker times for each alternative. Track CPU and resident
bytes separately. A startup saving pays for additional fixed work only when
the accumulated saving exceeds it. Never add nested JIT time to worker wall
time. Current evidence includes the [ordinary runtime transfer](README.md)
only. No PackageCompiler image, application, optimizer, additional sampler or
extra runtime was built for this review.
