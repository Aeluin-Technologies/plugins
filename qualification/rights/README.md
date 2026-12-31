# Numerical wheel audit

**Release blocked.** Trivy 0.76.2 produced [four HIGH license-file
matches](alerts.tsv) on macOS arm64, CPython 3.13. The Economics wheel
SHA-256 was `011bf57fc501f9e12d87c3734ad4cfc4fb90a1cbaa8bee20c0fbb0714a7b0b77`.
The original audit SHA-256 was
`3bf0a9f5fed1729a5ad50d01ce344c523f07772feab775d03152bf7232646e87`
and the 19-component CycloneDX report SHA-256 was
`2902d9ed8c18622e477daac03b7ed4be9bfd7cf74e90bd20301a4ddf9c3e430c`.
Keep the scanner threshold and all four findings.

Each file contains both the GCC runtime exception 3.1 (NumPy line 165,
SciPy 166) and the GPLv3 text (240 and 241). Both matches in a file
can arise from that single notice. Their confidence measures text matching.
Determining which code is present and whether an exception applies requires
separate evidence. The scan's temporary installation was removed. The
[inspection](native.tsv) used a separate installation with matching versions
and tags. Byte identity with the temporary installation remains unproven.

## Inputs and observed contents

These are the CPython 3.13 archive SHA-256 values in [uv.lock](../../uv.lock)
checked against the [NumPy release](https://pypi.org/pypi/numpy/2.5.4/json)
and [SciPy release](https://pypi.org/pypi/scipy/1.18.1/json). Linux wheels
carry both manylinux 2.27 and 2.28 tags.

| Platform and evidence | NumPy 2.5.4 | SciPy 1.18.1 |
| --- | --- | --- |
| macosx_14_0_arm64, installed files only | `6d6a71b9d9a97c03633aa12565ef2825ffa036cc1d99cfd50dacf0f128af4fe2` | `ea324d9dd34c38bfb9bec8ca4d1b407db97dbb74029f566b8e322b1b6fe56fe6` |
| Linux x86_64, archive bytes verified | `6ffa07666f8da0eef81d149934a626d0d95fbd6838432a33e66245423a9062c0` | `fdaf5ea890a6183d0565f51a61799d67081bd5b1cf03c5f4b3fd3732108625c9` |
| Linux aarch64, archive bytes verified | `1c2e71b04c6cad90026e544501bbe0ab9290fa8a4d845e7e8c0d124fb429c988` | `d416b16cccfd70fbf62400e84d0bb2f4e6af519a45557f1692c749b37f14b315` |

All three platforms contain 19 NumPy and 106 SciPy extensions. NumPy also
ships static archives libnpymath.a and libnpyrandom.a on each platform.

* **macOS NumPy** links three extensions to system Accelerate. The generic
  OpenBLAS, LAPACK and GCC family notices do not correspond to separately
  bundled shared libraries or direct imports here.
* **macOS SciPy** links 16 extensions to Accelerate. The odr extension
  `__odrpack` loads bundled libgfortran.5.dylib, which loads bundled
  libquadmath.0.dylib and libgcc_s.1.1.dylib. The notice's Linux filename
  patterns alone would miss these three files.
* **Linux x86_64 NumPy** links three extensions to the bundled ILP64
  OpenBLAS library, which links to libgfortran and through it to
  libquadmath. All three are in numpy.libs.
* **Linux x86_64 SciPy** links 16 extensions to bundled OpenBLAS, which
  uses the libgfortran-040039e1 and libquadmath-96973f99 pair. The
  `_fblas` and `__odrpack` extensions use a second pair with prefixes
  libgfortran-83c28eba and libquadmath-2284e583. Account for all five
  files in scipy.libs. Both Linux packages reference external libgcc_s.so.1
  and libz.so.1 via their Fortran runtimes. Identify providers in the
  actual image.
* **Linux aarch64** also links 3 NumPy and 16 SciPy extensions to the
  respective bundled OpenBLAS library. NumPy includes one libgfortran
  and SciPy includes two, with the second again used by `_fblas` and
  `__odrpack`. Both packages refer to external libgcc_s.so.1 and libz.so.1.
  Both licenses mention quadmath. Neither wheel contains a standalone
  libquadmath or lists it as a direct dependency.

SciPy build configuration reports gfortran 13.4.0 on macOS and 14.2.1
on Linux. Linux OpenBLAS binaries contain version strings 0.3.34.106.0
(NumPy) and 0.3.31.dev (SciPy). These clues cannot identify every source
revision, modification or compiler input. The evidence covers direct loader
references. Static inclusions, runtime lookups and the final images need
their own review.

## Conditions to resolve before redistribution

* The primary BSD notices on all three platforms match the release text
  for [NumPy](https://github.com/numpy/numpy/blob/v2.5.4/LICENSE.txt)
  and [SciPy](https://github.com/scipy/scipy/blob/v1.18.1/LICENSE.txt)
  before the appended material, normalizing trailing whitespace. Keep the
  full copyright, conditions and disclaimers with binary documentation
  and observe non-endorsement. Retain the additional notices, reconcile
  [OpenBLAS](https://github.com/OpenMathLib/OpenBLAS/blob/develop/LICENSE)
  and [LAPACK](https://www.netlib.org/lapack/LICENSE.txt) against the actual
  builds, including LAPACK's intellectual property disclaimer. Project
  references alone cannot establish the shipped revisions.
* The wheel notices identify GCC runtime terms. Compare the
  [libgfortran](https://github.com/gcc-mirror/gcc/blob/releases/gcc-13.4.0/libgfortran/runtime/error.c)
  and [libgcc](https://github.com/gcc-mirror/gcc/blob/releases/gcc-13.4.0/libgcc/libgcc2.c)
  file headers and [GCC exception 3.1](https://spdx.org/licenses/GCC-exception-3.1.html).
  Obtain exact sources and build records for each hash. Check file-level
  coverage, independent modules and eligible compilation of all target
  code. Separately assess [GPLv3](https://www.gnu.org/licenses/gpl-3.0.html)
  notice and corresponding-source duties for the runtimes themselves.
* The wheels identify libquadmath separately under
  [LGPL 2.1 or later](https://spdx.org/licenses/LGPL-2.1-or-later.html).
  The short notice and link leave delivery of the full text to verify.
  Review sections 4–6 for library source and modifications, user replacement
  or relinking and permission for reverse engineering to debug modifications.
  Do not extend GCC's exception to this library by association.

Repeat inspection on actual release images and scan all intended
distributions, including their base layers. Preserve original notices,
establish source delivery and resolve the findings under the existing
release process. This audit grants no clearance.

## Reproduction

Run from the plugins repository on macOS with Apple LLVM objdump (21.0.0
used here), Python 3.13, the matching installed site-packages and the
four original Linux wheels. Set AUDIT to the original Trivy JSON.
The first command compares the sanitized file, license, severity and
confidence fields. Use a shell with pipeline failure propagation.

```sh
set -eo pipefail
jq -r '.Results[] | select(.Class == "license-file") | .Licenses[]? |
  select(.Severity == "HIGH" or .Severity == "CRITICAL") |
  [.FilePath, .Name, .Severity, .Confidence] | @tsv' "$AUDIT" |
  LC_ALL=C sort | diff -u qualification/rights/alerts.tsv -
uv run --no-project --python 3.13 qualification/rights/inventory.py \
  "$MAC_SITE" "$NUMPY_AMD64" "$SCIPY_AMD64" "$NUMPY_ARM64" "$SCIPY_ARM64" |
  diff -u qualification/rights/native.tsv -
uv run --no-project --python 3.13 -m unittest discover -s qualification/rights
```

[inventory.py](inventory.py) checks selected files against RECORD, validates
Linux archive hashes against the lock and reads loader tables without
importing packages. The 484 data rows cover 130 macOS, 135 Linux x86_64 and
132 Linux aarch64 native files plus 87 notice, configuration and metadata
files. The BuildBuddy target `//qualification/rights:test_inventory` tests
the parser and recorded evidence independently of the original binaries.

For an independent loader check, run `otool -L` on each macOS .so and
.dylib, excluding each dylib's own install ID (`otool -D`). All 128 lists
matched the recorded direct dependencies. For a second integrity check,
compare SHA-256 as unpadded URL-safe base64 against the cached unpacked
wheel RECORD for every package-directory file plus LICENSE.txt and WHEEL.
All 907 NumPy and 1,427 SciPy entries matched. The cached RECORD SHA-256
values were `089d8c9d0b1e358c6d89c8d2d1a5fc087506f6992579f9d08d42c7a76dd1653a`
and `38c868fd55ba4ec6cf75be50b29175f7272b36d8c937569aa62a4352446bac15`
respectively. The cache and installation may share files. This consistency
check cannot authenticate the original macOS archives.

## Separate Julia calibration archive

[DuckDB_jll 1.5.6+0](https://github.com/JuliaBinaryWrappers/DuckDB_jll.jl/releases/tag/DuckDB-v1.5.6%2B0)
supplies an x86_64 glibc cxx11 archive for the
[calibration lock](../julia/calibrate.lock.json). The [20 native members](duckdb.tsv)
comprise 18 static archives, the shell and the shared library. Both ELF
objects use libstdc++ and libgcc_s from outside the archive. The other
1,343 regular files comprise 1,339 headers and four CMake files. No
member name indicated a standalone license or notice. One embedded MIT
notice in `include/duckdb/execution/merge_sort_tree.hpp` credits
Salesforce. Retain the header notices and supply missing upstream notices.
The static archives include JSON, Parquet, Mbed TLS, RE2, utf8proc and
Zstandard. Map compiled components to their respective sources and terms
before redistribution, including the code inside the shell and shared
library. The [release review](../../docs/economics-licenses.md#calibration-database)
links the recipe and upstream terms.

With ARCHIVE set to the original DuckDB.v1.5.6.x86_64-linux-gnu-cxx11.tar.gz
file, these read-only checks verify the archive, member list and hashes.
Compare each ELF NEEDED entry in order with the last column. No artifact
needs to be installed or invoked.

```bash
set -eo pipefail
echo "3cd72d1ffb14c1c47a1c6155fd11c4e5487342c7fa367a373ee7e6738a8e712f  $ARCHIVE" | shasum -a 256 -c -
tar -tf "$ARCHIVE" | grep -E '(^bin/duckdb$|\.(a|so)$)' | LC_ALL=C sort |
  diff -u <(tail -n +2 qualification/rights/duckdb.tsv | cut -f1) -
tail -n +2 qualification/rights/duckdb.tsv |
while IFS=$'\t' read -r path digest size links; do
  actual=$(tar -xOf "$ARCHIVE" "$path" | shasum -a 256 | cut -d ' ' -f1)
  test "$digest" = "$actual"
  if [[ "$links" != static-archive ]]; then
    observed=$(tar -xOf "$ARCHIVE" "$path" | /usr/bin/objdump -p - |
      awk '$1 == "NEEDED" { print $2 }' | paste -sd, -)
    test "$links" = "$observed"
  fi
done
```
