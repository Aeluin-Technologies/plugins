# Dynare 7 Linux replay protocol

Use the [reviewed model, preprocessor and licensing notes](../../plugins/economics/src/galadril_plugins/economics/dynare/README.md).
Keep the original, outputs and generated code outside distributions.
Run `//qualification/dynare:replication` on BuildBuddy Linux x86_64.
The test substitutes the verified executable's runfiles path and a fresh
temporary directory for the two guest mount points. No calls to the
preprocessor, input validation or output checking are mocked. Use only
the two pre-reviewed sources, the fixed Smets–Wouters model and the safe
algebraic export generated during the test. The network denial tag relies
on executor enforcement. This is not a tenant VM test.

Before running, require 40 equations and seven exogenous innovations,
all three captured compute files matching the macOS SHA-256 commitments,
stable QZ dynamics, and maximum stationary, Jacobian, policy and reference
differences below 1e-8. Reprocess the exported text in a separate workspace.
Require identical variable order, shock identities, shock scales, steady
levels and solution matrices. This does not execute MATLAB or Octave,
estimate the posterior or validate historical predictions. Preserve the
preprocessor evidence separately from the supported linear equations.

[BuildBuddy 9f3b336b](https://app.buildbuddy.io/invocation/9f3b336b-e621-4c64-be48-0ee6d9bba631)
passed the Linux comparison in 1.0 seconds. All three native compute
outputs matched the macOS file digests. Both fresh preprocesses produced
the same policy after import. Only the linear export was round-tripped.

An additional local replay of the archived macOS compute files used the
compiler built from GOL `615ddd2f99bf76baa701cb89a7366b8d6f3de1ff`,
with synthetic artifact and history pins of 64 repeated a and b characters
respectively. The resulting fingerprint was
`6fbdd54f392fcc5a77f34700bb9b38abc67d2d871cc3d578e53b6fac6b8ca45d`.
The independent recursion took 665 iterations. Maximum absolute differences
were 2.13e-12 for transitions, 2.15e-12 for impacts, 5.87e-12 for impulses
and 9.53e-14 for conditional forecasts, rounded upwards. Distinct test pins
give a distinct fingerprint. No deployment approval is attached.
