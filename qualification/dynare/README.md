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

## Native Octave differential protocol declared before execution

Use only the original reviewed structural equations from the US 2007
replication. Extract fixed decimal declarations and initial estimates
independently from the typed AST backend. Require both the reviewed archive
and a second fixed SHA-256 on the entire controlled specification. Exclude
the original native statement, estimation, data loading, prior execution,
steady-state program and shock decomposition. Retain the original equation
block with its local definitions. The compiled run uses our own commands
for steady state, determinacy and order-one impulse responses.

Require Octave 7.3.0 and Dynare 5.3 from the signed Debian 12.15 index.
Require rank and root-count checks, identical variable and shock order,
finite results and at most 1e-8 maximum absolute difference separately
for 40 steady levels, 40 by 40 transition, 40 by 7 impact, all 2,240
one-standard-deviation impulse entries and 320 conditional forecasts
starting from the stationary point plus 0.01 in each state. Compare these
with the alternative Python QZ solution of the Dynare 7 AST import.
Use 8 quarters, including shock impact in quarter 1 of each impulse
response and excluding the initial condition from the forecast.

### Runtime and provenance

The manual `//qualification/dynare:octave` target for BuildBuddy x86_64
uses `runtime.lock.json`, derived from Debian Bookworm 12.15 main amd64
[archive metadata](https://snapshot.debian.org/archive/debian/20260712T000000Z/dists/bookworm/).
The signed InRelease dated 11 July 2026 has SHA-256
`77737fa4b34f2693e982cc9ee35736816c35a7778fc2d326cc1bbf5b301fe1aa`.
The Packages.xz SHA-256 is
`9e0b5aabb2465b3d2e7a7fe27f9913846277833f7a2826e7767acccff5b588c5`.
During selection GnuPG verified both archive signatures and the stable
release signature using the [Debian keys](https://ftp-master.debian.org/keys.html)
obtained over HTTPS. This records the provenance of the lock. It is not
a fresh check of current security patches or a verified release image.

Bazel fetches SHA-256-pinned files from Debian, with a pinned snapshot
fallback. The test rechecks identities, lengths and digests before extracting
members with Python's data filter. It never interprets maintainer scripts,
runs apt, modifies system paths or starts a display. Debian's two absolute
Dynare MATLAB-directory references are relocated within the disposable
workspace. Octave rebuilds its package list from the private prefixes.
The native engine inherits only explicit process settings and depends on
the executor's system ABI, including glibc, libstdc++ and libcurl. A test
network tag alone does not establish physical isolation. Use only a
restricted executor with the approved immutable inputs.

The original source pin is
`cd2790c33f253d6b8e6205423935642bf9b103a9217bfa261eb75b55be5de9c8`.
The private structural projection preserves lines 38–42 and 92–177
of that exact file, with normalized line endings. Its SHA-256 is
`fc1b84b88a11cd57d4d7937406ec848e64588f92daa4d21d23602d0a6954a466`.
The read-only driver restores declaration ordering using Dynare's state
permutation, compares all named IRFs, and uses `simult_` with zero shocks
for conditional means. Do not select another source, run raw replication
commands, enable callbacks or interpret arbitrary model assets.

[Debian Dynare](https://packages.debian.org/bookworm/dynare) and
[GNU Octave](https://packages.debian.org/bookworm/octave) have GPL-3+
primary notices. The model's own GPL terms remain applicable separately.
JSONLab has mixed GPL and BSD notices. Debian's command-line Octave
links GraphicsMagick, bringing image and codec dependencies including
HEIF, x265 and AV1 into the dependency review even with graphics disabled.
No MATLAB distribution, package installer, Ghostscript or FFmpeg is part
of the lock. Treat this as internal research only. Review each package's
copyright, source obligations and binary compatibility, including copyleft
and codec terms, before distribution. No general license clearance, SBOM
attestation or permission to publish follows from a successful test.

[Notice inventory](notices.tsv) covers all 63 pinned packages
(41,764,524 compressed bytes). Each SHA-256 is over the package copyright
file. Labels are distinct top-level License fields from the Debian notice
and can include multiple alternatives, examples or components absent
from the actual payload. Unstructured files require manual review.
The libgfortran5 documentation link points to gcc-12-base
12.2.0-14+deb12u1 archive
`1896a2aacf4ad681ff5eacc24a5b0ca4d5d9c9b9c9e4b6de5197bc1e116ea619`.
Its notice explicitly places libgfortran under GPL-3+ with the GCC Runtime
Library Exception 3.1. The libwmflite notice includes AGPL-3 with a font
exception for fonts/*, but the verified binary package contains the shared
library, its link and documentation only. No font files were present in it.
These observations do not constitute a compatibility determination.

The input denial target `//qualification/dynare:test_inputs` checks that
unapproved model text and a substituted manifest fail before invocation.
The native target also verifies the Octave driver hash before invocation.

### Native numerical evidence

[BuildBuddy 34dc6ec4](https://app.buildbuddy.io/invocation/34dc6ec4-2e58-4046-9b5d-5940b47acd91)
ran the native structural comparison in 3.1 seconds. Dynare found 12
explosive roots for 12 forward-looking variables and passed its rank
check. All 4,480 entries were finite and within the declared tolerance.

| Quantity | Entries | Maximum absolute difference |
| --- | ---: | ---: |
| Stationary levels | 40 | 0 |
| Transition matrix | 1,600 | 1.0405010186786967e-12 |
| Innovation impact | 280 | 1.6092682741941644e-13 |
| Conditional forecast | 320 | 9.103828801926284e-15 |
| Impulse responses | 2,240 | 2.5579538487363607e-13 |

Octave reported the relocated Dynare path taking precedence over the
site entry and an unavailable X13 executable. No seasonal adjustment
was requested. Early attempts failed on Debian member compression and
library search paths. Resolving GraphicsMagick from its actual location
and including libnuma1 closed the native startup dependencies. The
first combined test analysis also exposed conflicting Python bytecode
outputs, addressed by sharing two test-only libraries.

This verifies the original structural equations at initial estimates
under a reviewed driver. The archived replication program was not run.
The comparison neither estimates a posterior nor tests empirical
accuracy. The Python side of this test uses the imported model directly.
The separate GOL materialization comparison above remains distinct.

[Combined BuildBuddy replay](https://app.buildbuddy.io/invocation/12deda5c-9eed-4777-bb3e-84476cf1a563)
passed after sharing the test libraries. Both replication and octave ran
uncached. The input-denial test used its cached successful result.
