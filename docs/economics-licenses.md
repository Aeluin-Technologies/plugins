# Economics rights and dependency review

**Review on 2026-12-30 and 31.** Keep external engines, model files, replication
programs and calibration inputs out of the Economics wheel. No clearance
for distributing a combined image, sysimage, database or hosted reference
engine follows from this review. A library grant, a data grant and
permission to run a service are separate questions. This is engineering
evidence for review, without a legal determination.

## Reproducible source check

The [inventory](../qualification/license_economics.tsv) pins the raw file,
commit or Git blob and SHA-256 for each Julia observation. The `registry_tree` column
joins the Julia 1.10.14 Pkg resolution by package name and version.
A dash marks a reference outside those resolutions. This is a metadata
join. A tagged source can differ from its registered tree, particularly
for monorepo subdirectories. Labels ending in `-text`
indicate the license text seen, without inferring an “or later” grant from
the boilerplate examples. Review all rows for the same package together.
To recheck with Bash, from this repository's root, read the reviewed
inventory from the signed revision and run the following read-only check.
It downloads license and declaration text only and never executes it.

```bash
set -euo pipefail
sed 1d qualification/license_economics.tsv |
while read -r package version tree observation digest url; do
  case "$url" in
    https://raw.githubusercontent.com/*|https://api.github.com/repos/*/git/blobs/*) ;;
    *) exit 1 ;;
  esac
  actual=$(curl -fsS -H "Accept: application/vnd.github.raw+json" --max-filesize 65536 --max-time 30 "$url" | shasum -a 256 | cut -d ' ' -f1)
  if [[ "$actual" != "$digest" ]]; then
    echo "$package $version $observation changed" >&2
    exit 1
  fi
done
```

This checks byte identity only. Before admitting another resolution, compare
each UUID, version and Git tree against the [Julia qualification
profile](../qualification/julia/README.md), verify any changed source and
its notices, and check all enabled extensions, build scripts, binary
artifacts and platform-specific libraries. Recheck the archive itself even
if the package version string matches. A text hash cannot authenticate a
publisher or establish redistribution rights.

The first three Pkg runs reported 74 BeforeIT, 44 ABCredit and 65 MacroModelling
package trees, 129 distinct across profiles. Different versions of
DataStructures, OrderedCollections and Parsers appear in different runs.
The original FRBNY resolution adds 278 trees. The proposed headless
CalibrateBeforeIT resolution has 86 package trees, five additional to
that union. The inventory includes a source notice for all 412 distinct
trees, including parent-repository
terms for MPIPreferences. Check the
lock files in this checkout for uncovered packages with the following
command. A successful check establishes lookup coverage only.

```bash
set -euo pipefail
jq -r '.packages[] | [.name,.version,.tree] | @tsv' qualification/julia/*.lock.json |
awk -F '\t' '
  NR == FNR {
    if ($4 != "provenance" && $4 != "notice" && $4 != "declaration")
      reviewed[$1 FS $2 FS $3] = 1
    next
  }
  { count++ }
  !($0 in reviewed) { print "Unreviewed", $0; missing++ }
  END { if (!count || missing) exit 1 }
' qualification/license_economics.tsv -
```

### Optional FRBNY profile

The [source profile](../qualification/julia/frbny-source.tsv) uses
[c09dfe88](https://github.com/FRBNY-DSGE/DSGE.jl/tree/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb).
Its 301 pinned inputs include three HDF5 fixtures. Its LICENSE matches
the release file byte for byte. Preserve FRBNY's attribution and
non-endorsement conditions for the adapted entry point. Keep fixture
redistribution on hold pending rights review of the underlying material.

The [original dependency selection](../qualification/julia/frbny-resolution.tsv)
has 359 source trees including 109 binary wrappers. The [headless
lock](../qualification/julia/frbny.lock.json) selects 247 sources and
27 artifacts. Only claim results for the [adaptation actually
executed](../qualification/julia/README.md#optional-model-1002-execution).
The following findings explain why the full selection must stay out of
release images, downloads and shared artifact caches.

* **Reject the original FFmpeg binary.** The FFMPEG_jll 9.1.0+0
  Linux x86_64 glibc candidate SHA-256 was
  `2123d5e7eb5b46677b115ce4f475229dec48d9a2a442a2059f249bfaeb941ad9`.
  The [pinned recipe](https://github.com/JuliaPackaging/Yggdrasil/blob/6d5ca2f773323f6ff0eabaa5c3a391273cc572ed/F/FFMPEG/FFMPEG/build_tarballs.jl)
  disables ffplay while keeping [the default GPL build](https://github.com/JuliaPackaging/Yggdrasil/blob/6d5ca2f773323f6ff0eabaa5c3a391273cc572ed/F/FFMPEG/common.jl#L86-L91).
  It enables nonfree, GPL, FDK AAC, x264 and x265 together.
  [FFmpeg's license guidance](https://www.ffmpeg.org/doxygen/trunk/md_LICENSE.html)
  identifies this nonfree combination as unredistributable. This finding
  rests on the build recipe. We did not execute the binary to inspect it.
* Ghostscript 10.08.0 would require review under [Artifex's AGPL or
  commercial terms](https://www.ghostscript.com/faq/index.html).
  Check [Qt module licensing](https://doc.qt.io/qt-6/licensing.html)
  independently. The headless lock excludes these components, GR and the
  plotting and codec packages. Keep network fetches disabled so that
  load-time downloads cannot silently reintroduce the excluded binaries.
* **The reduced profile still requires review.** FFTW_jll 3.3.12+0
  wraps [FFTW 3.3.11](https://github.com/JuliaBinaryWrappers/FFTW_jll.jl/blob/5d857dca420f7cffd5682db4c0d4f96bcca06b48/README.md),
  which has [GPL terms](https://www.fftw.org/download.html). PureKLU
  carries LGPL-2.1-or-later obligations. AMD is MPL 2.0. Review Rmath
  and NLopt as above. Preserve [HDF5 COPYING](https://github.com/JuliaPackaging/Yggdrasil/blob/7c2e79d028ba19fa4f83206091f105fde7d47671/H/HDF5/build_tarballs.jl)
  and the selected MPICH, LLVMExtra and LLVM OpenMP notices. Verify
  their actual linked and embedded dependencies and the other native
  payloads per architecture. The retained MKL and IntelOpenMP Julia
  wrappers confer no rights in Intel binaries. Neither binary is selected.
  Require separate review of Intel terms if that changes.
* Compilation and CPU OpenCL support also bring in
  [LLVMGPU](https://github.com/JuliaBinaryWrappers/LLVMGPU_jll.jl/blob/2cee2e210197b406c12adad8aa6eee13a2dc44da/README.md),
  [PoCL and the SPIR-V translator](https://github.com/JuliaBinaryWrappers/pocl_standalone_jll.jl/blob/a78d74d87dc97e8a07397f5625ebd9d14f78145a/README.md),
  [SPIR-V Tools](https://github.com/JuliaBinaryWrappers/SPIRV_Tools_jll.jl/blob/aeaa714ab5b95c41ab7009fc9c022493beb4de1a/README.md)
  and grammar libraries. Match bundled components to build inputs and
  preserve their individual notices. A CPU-only workload does not remove
  this review. The inventory covers Julia wrapper sources. It does not
  certify the contents of these native archives.

### Native components and exceptions

* [Rmath.jl](https://github.com/JuliaStats/Rmath.jl/blob/5eaae76b3fe420ba0347f83b1952c3c7cc3a0bc0/LICENSE.md)
  is an MIT wrapper. The pinned [libRmath-julia source](https://github.com/JuliaStats/Rmath-julia/blob/982eb93bca6b655d8b433af23ee847561694e2b2/COPYING)
  contains GPL v2 text. [One source file](https://github.com/JuliaStats/Rmath-julia/blob/982eb93bca6b655d8b433af23ee847561694e2b2/src/pnorm.c)
  grants v2 or later. Check every included file before concluding that
  GPLv3 is available for a particular combination.
* [NLopt 2.11.0](https://github.com/stevengj/nlopt/blob/88c424d4f458412787df96fcc95218acbca224fd/COPYING)
  includes LGPL-2.1-or-later routines by default. The [build recipe](https://github.com/JuliaPackaging/Yggdrasil/blob/88867b1187e7b14daf1a66ee76cd43f5fcb01724/N/NLopt/build_tarballs.jl)
  does not explicitly exclude them. Verify build flags and linked code.
  BlockTriangularForm also declares LGPL-2.1-or-later. Krylov and JuMP
  declare MPL 2.0. Review file-level source obligations for changes.
* Zstd's BSD notice, OpenSpecFun's Faddeeva and AMOS notices, and
  OpenLibm's mixed terms are recorded separately from the wrappers.
  StaticArrays identifies [Boost-licensed portions](https://github.com/JuliaArrays/StaticArrays.jl/blob/28faf491d936164943c338a220edae38ecb8505c/src/eigen.jl)
  in its eigensolver. CommonMark identifies CC BY-SA 4.0 for the
  test specification. Preserve notices when packaging source trees.

## Agent-based models

* [BeforeIT v0.6.0](https://github.com/bancaditalia/BeforeIT.jl/tree/f1fea1d4e6ab02f9240074895557207392f2a470)
  has an Apache-2.0 LICENSE. Its [release notes](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/NEWS.md)
  record the change from AGPL. Do not extrapolate to older releases.
  [Apache §4](https://www.apache.org/licenses/LICENSE-2.0) requires
  a license copy, marking changed files, retaining relevant notices and
  carrying applicable NOTICE attributions when distributing derivatives.
* **GPL in the actual model path.** [BeforeIT imports WeightVectors](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/BeforeIT.jl)
  and [constructs its market sampling weights](https://github.com/bancaditalia/BeforeIT.jl/blob/f1fea1d4e6ab02f9240074895557207392f2a470/src/markets/search_and_matching.jl)
  with it. Both [0.1.0](https://github.com/LilithHafner/WeightVectors.jl/blob/c7c8f201cb537d215a33ee471543c57e5d746482/LICENSE)
  and [0.1.1](https://github.com/LilithHafner/WeightVectors.jl/blob/076069db782233a9d7aa58a5c1b21a3ab1c62dd3/LICENSE)
  explicitly say GPL-3.0-or-later. Treat the combined work as unresolved
  for distribution even if an SBOM lists Apache for BeforeIT.
* [CalibrateBeforeIT 0.1.0](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/tree/66a442a01763d4b1a860d85441df26e1270ff972)
  has AGPL v3 text. Its BeforeIT compat entry `0` permits multiple versions,
  including 0.6.0.
  [ABCredit 0.1.3](https://github.com/bancaditalia/ABCredit.jl/blob/14d7d5a53c07142234b88812aadcad5464c9d628/LICENSE)
  also carries AGPL v3. Retain the calibration program's revision,
  imputations, input hashes and outputs separately. Running BeforeIT on
  released calibration bundles does not reproduce that preprocessing.

Neither of the first two projects supplies a root Manifest.toml at the
reviewed revision. The inventory covers their direct and weak dependencies
at **reference revisions** chosen using [General](https://github.com/JuliaRegistries/General/tree/a500bcc7f3060921d303a51fcea5039f31f70099).
It does not assert that Pkg selected every row. Dates, LinearAlgebra,
Random and Test are covered at the Julia source level. Downloads and
Statistics have individual upstream pins from Julia 1.10.14.
Plots is optional in BeforeIT but direct in CalibrateBeforeIT. Its
presence alone does not activate the extension requiring StatsPlots.
The MIT grants in DuckDB_jll and p7zip_jll cover wrapper code. Inspect
each binary's own `share/licenses` and the actual linked libraries.
[Julia's third-party inventory](https://github.com/JuliaLang/julia/blob/86ef4a7b91db76b041ced6b34b6a1ebc7f86e381/THIRDPARTY.md)
flags mixed SuiteSparse GPL/LGPL modules, GMP, MPFR and a libgit2
linking exception. PackageCompiler sysimages need their own review.

### Calibration database

The [headless profile](../qualification/julia/calibrate.lock.json) omits
Plots and Revise. Review this adaptation
and the actual network boundary under the calibration program's AGPL
terms before offering it as a service. The additions to the full set of
reviewed package trees are DBInterface 2.8.0, FixedPointDecimals 0.6.5,
QuackIO 0.1.5, DuckDB.jl 1.5.5 and DuckDB_jll 1.5.6+0. Their registry
tree license blobs contain MIT terms for Julia code.

The [Linux x86_64 glibc cxx11 archive](https://github.com/JuliaBinaryWrappers/DuckDB_jll.jl/blob/7ab9f211c04671120bd192b70da45406d3063be1/Artifacts.toml)
is 54,488,387 bytes in the [release metadata](https://api.github.com/repos/JuliaBinaryWrappers/DuckDB_jll.jl/releases/tags/DuckDB-v1.5.6%2B0).
The wrapper and release both declare SHA-256
`3cd72d1ffb14c1c47a1c6155fd11c4e5487342c7fa367a373ee7e6738a8e712f`.
The [build recipe](https://github.com/JuliaPackaging/Yggdrasil/blob/f105352b1dfc11a38327d3104c570e30bfd3e7b8/D/DuckDB/build_tarballs.jl)
uses [DuckDB core under MIT](https://github.com/duckdb/duckdb/blob/069cc9f9b5be802405797faecc284961b07c70ef/LICENSE),
requests Parquet, JSON and the shell, skips jemalloc and enables extension
autoinstall and autoload. Keep qualification offline, verify
[extension controls](https://duckdb.org/docs/stable/operations_manual/securing_duckdb/overview)
and record any extensions separately. Preserve the core and Julia notices.
Resolve the [third-party sources](https://github.com/duckdb/duckdb/tree/069cc9f9b5be802405797faecc284961b07c70ef/third_party)
against the specific build. We checked the declared archive digest and
[inventoried the binaries](../qualification/rights/README.md#separate-julia-calibration-archive).
The archive includes 18 static libraries, the shell and libduckdb.so,
without an identifiable standalone license file. Keep redistribution
on hold pending notice reconciliation and review of embedded code.

## Other engines, scientific models and replication

| Object | Evidence and scope |
| --- | --- |
| [DSGE.jl 1.3.0](https://github.com/FRBNY-DSGE/DSGE.jl/tree/45c26624ec225d6d355219cde71638f6171694ad) | BSD-3-Clause. Preserve the README notice too, including third-party rights and non-endorsement. ModelConstructors, StateSpaceRoutines and SMC have separate BSD-3-Clause notices at the recorded revisions. Check Model 1002 specifications, forecast vintages, priors and external data individually before sharing. |
| [MacroModelling 0.3.1](https://github.com/thorek1/MacroModelling.jl/blob/9dd3026b713609f3e11294c03c306ff2ff6210d0/LICENSE) | MIT for engine source. Retain notice and grant. Imported equations, included scripts, calibration tables and exports need a lineage review. |
| [Smets–Wouters 2007 Dynare implementation](https://github.com/JohannesPfeifer/DSGE_mod/blob/26c21f79e4c6a6b19b18e6330edc5b23489907a4/Smets_Wouters_2007/Smets_Wouters_2007.mod) | GPL-3.0-or-later expressly scoped to this implementation. Input SHA-256 `cd2790c33f253d6b8e6205423935642bf9b103a9217bfa261eb75b55be5de9c8`. Review transformed code and embedded source. The [original replication](https://doi.org/10.1257/aer.97.3.586), data and mode files need separate checks. The DynarePreprocessor 7.0.0+0 binary archive carries GPL v3 COPYING. Dynare.jl has a separate license row. |
| [MMB EA_SW03](https://github.com/IMFS-MMB/mmb-rep/tree/26397a7a5ec97f2e4a63c4590411ccf612c572bf/EA_SW03) | No root redistribution grant established. Keep the scripts, workbook, plots and original matrices external. Compare independently derived equations with identified published statistics and record the [comparison protocol](../plugins/economics/src/galadril_plugins/economics/dsge/README.md). |
| [Snowdrop](https://github.com/gumilevskij/Framework/blob/ec92f70f48f0fd54bbb4089656d75a92b41b393f/LICENSE) | GPL v3 text conflicts with LGPL-3.0-or-later in [1.0.11 metadata](https://github.com/gumilevskij/Framework/blob/ec92f70f48f0fd54bbb4089656d75a92b41b393f/pyproject.toml). The [isolated comparison](../qualification/snowdrop/README.md) uses the upstream BinderPesaran.py pin `6eaab3e95df087945381cb7f5c77e18628b14b95fb7b4031f026ccc8c8eda36d`, verified against the source revision. Resolve terms with the rights holder before redistributing any extracted function. The [JOSS article](https://doi.org/10.21105/joss.08197) has separate CC BY 4.0 terms. |
| [BEAR](https://github.com/european-central-bank/BEAR-toolbox/blob/8401f61f3081c87b205cc287be7b644c53a27896/BEAR%20End%20User%20Licence%20Agreement.pdf) | The ECB EULA §2 restricts execution to private or internal use and requires explicit permission for third-party distribution or transfer. Leave out of distributed and hosted profiles. |
| [JDemetra+](https://github.com/jdemetra/jdplus-main/blob/fd8d0b311830414adfb8a3fa21b202cae839a53e/LICENSE) and [R BVAR 1.0.5](https://github.com/cran/BVAR/blob/aeb14b44b1ab037b3c00aa1d2b0b7035dead11dc/LICENSE) | EUPL 1.2 for jdplus-main. BVAR's LICENSE identifies GPL ≥3 for code and modified ODC-BY 1.0 for FRED-MD/QD. Reconcile package metadata and review database conditions separately. |
| Other references | PyFRB/US, dyno.py, R gEcon, SFC libraries, Octave, MATLAB and their model collections remain unevaluated for redistribution here. Obtain exact revisions and separate evidence before use in a distributed profile. |

PyPI wheel LICENSE checks matched the published SHA-256 values below.
These are comparator observations, outside the base environment.

| Distribution | Observed | Wheel SHA-256 |
| --- | --- | --- |
| [sequence-jacobian 1.0.0](https://pypi.org/project/sequence-jacobian/1.0.0/#files) | MIT | `40715634f6fcf8f695d79687c471bedcecacdeff94522557f5186b630f46ef01` |
| [econpizza 0.6.10](https://pypi.org/project/econpizza/0.6.10/#files) | MIT | `ec1c5013edb1ecd5228819255694d7374c7d5e714e0e09be81c3c819e566475a` |
| [gEconpy 2.5.1](https://pypi.org/project/gEconpy/2.5.1/#files) | GPL v3 text | `48338c56175d176750c8b26a3c847d357f6afefba87371a54ba0a24d84064b34` |
| [black-it 0.3.3](https://pypi.org/project/black-it/0.3.3/#files) | AGPL v3, metadata says or later | `518675f8300637150f1740294487ed5bc89edbd77930bb5cf3ab6280109cbf97` |

### Linux research wheels

The [wheel metadata inventory](../qualification/license_economics_python.tsv)
records 100 distinct package versions across the [gEconpy](../qualification/gecon/requirements.txt)
(63), [household](../qualification/households/requirements.txt) (15) and
[Ray](../qualification/abm/requirements_lock.txt) (17) profiles and the
[DynamicFactorMQ](../qualification/dynamic_factor/requirements.txt) (13)
test environment.
For each version we matched one CPython 3.13 Linux x86_64 compatible
wheel digest listed in PyPI release metadata to an allowed hash in every
named profile. The final two fields identify the separately fetched
Core Metadata bytes. Repeat by comparing the filename and wheel hash
against the PyPI release JSON and hashing the linked metadata file.
Where metadata lacks a precise expression, the label summarizes the
notice or classifier. Determining the installed wheel and the contents
of its native binaries requires separate execution evidence.

* Keep gEconpy in its test environment. Check GPL scope of the worker,
  generated programs and copied example content before distribution.
  Separate research execution does not authorize bundling these files.
* Statsmodels 0.15.0 reports BSD-3-Clause. Inspect the actual numerical
  wheels used in the DynamicFactorMQ comparison alongside pandas 3.1.0
  and Patsy's BSD notices. Record the selected license for dual-licensed
  dependencies such as python-dateutil 2.9.0.post0.
* Preserve MIT notices for Econpizza and Sequence-Jacobian if copied.
  Review JAXlib native dependencies, llvmlite's BSD and Apache terms
  with LLVM exception, and NumPy and SciPy native notices separately.
* The household test profile also supports an energy comparison. We
  verified three pure Python archives against the table hashes and
  inspected their embedded notices. [NumPyro 0.23.0](https://pypi.org/project/numpyro/0.23.0/)
  contains Apache 2.0 in LICENSE.md. Keep its license and any applicable
  notices. [multipledispatch 1.0.0](https://pypi.org/project/multipledispatch/1.0.0/)
  includes a three-clause BSD notice in LICENSE.txt. Preserve it and
  observe non-endorsement. [tqdm 4.70.2](https://pypi.org/project/tqdm/4.70.2/)
  declares `MPL-2.0 AND MIT`. Preserve LICENCE and review covered files,
  modifications and source availability before distributing the environment.
* [Ray 2.59.0](https://pypi.org/project/ray/2.59.0/#files) declares
  Apache 2.0. Inspect the bundled native worker, dashboard assets,
  vendored notices and dependencies before shipping it. Certifi declares
  MPL 2.0. Keep redistribution of Ray images and test environments on
  hold until the exact payloads have been inventoried and approved.

PyPI metadata screening only, without reviewing transitive artifacts,
grouped PyMC 6.5.1, pymc-extras 0.20.0, NumPyro 0.23.0, JAX 0.12.2
and Mesa 3.5.5 under Apache. Statsmodels 0.15.0, Numba 0.68.1, SymPy
1.14.0, Dolo 0.4.9.20 and DoubleML 0.11.5 report BSD-family terms.
PyDSGE 0.2.6, DoWhy 0.14, EconML 0.17.1 and dsgelab 1.0.0 report
MIT. Arch 9.0.0 reports NCSA, OG-Core 0.25.4 CC0 and CasADi 3.8.2
LGPL v3 or later. Recheck each selected build and its solvers.

## Data, vintages and calibrations

Record the provider, original producer, series identifier, geography,
release/vintage, retrieval timestamp, immutable input digest, terms at
acquisition and transformations with each result. Recheck terms for the
intended audience. Keep restricted inputs external and withhold downstream
artifacts that expose them until reviewed. Scores and original analysis
should be labeled separately from official statistics.

| Source | Reuse checks before disclosure |
| --- | --- |
| [Zenodo raw tables](https://doi.org/10.5281/zenodo.18610477) and [BeforeIT country bundles](https://doi.org/10.5281/zenodo.18698434) | Reiter, Hoekstra, Meligrana and Glielmo, *EuroStat Tables for BeforeIT Calibration*, 11 and 19 February 2026 respectively. Both records declare [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit creators, link the exact record and license, preserve notices, identify changes and check upstream exceptions. Check packaged initial states separately. |
| [Eurostat and FIGARO](https://ec.europa.eu/eurostat/help/copyright-notice) | Cite Eurostat and the dataset. Flag modifications and include the Eurostat non-responsibility disclaimer. Check excluded country, trade and third-party data before commercial reuse, especially international input-output tables. A France filter after aggregation need not remove excluded inputs. |
| [ECB Data Portal, RTD and Distributional Wealth Accounts](https://www.ecb.europa.eu/stats/ecb_statistics/governance_and_quality_framework/html/usage_policy.en.html) | Attribute ECB statistics, retain unmodified data and metadata, check specific disclaimers and obtain third-party originator permission. Review transformed series separately. |
| [INSEE](https://www.insee.fr/fr/information/2008466) | Unless otherwise stated, Etalab Open Licence 2.0. Credit Insee, include last update when known and preserve meaning. |
| [Commission, AMECO and demographic projections](https://commission.europa.eu/legal-notice_en) | Check each release and its underlying suppliers. The default CC BY 4.0 notice concerns EU-owned content on the covered site. Preserve attribution and indicate changes. |
| [FRED and ALFRED](https://fred.stlouisfed.org/legal/terms/) | Check API conditions and each series' owner, copyright restrictions and permissions before storing or disclosing data, including vintage extracts. |
| [IMF WEO](https://www.imf.org/en/about/copyright-and-terms) | Cite IMF, database and dataset link, state material transformations and pass terms on to recipients. Request permission for potential commercial reuse. |
| [OECD](https://www.oecd.org/en/about/terms-conditions.html) | Record the dataset-specific license and attribution, third-party indicators and edition. No blanket approval of extracts. |
| [BIS](https://data.bis.org/help/legal) | Credit BIS, identify unofficial translations, avoid implied endorsement and check the prohibition on an additional charge for including its statistics. |

## Distributed dependencies and release evidence

For the [base wheel](../plugins/economics/pyproject.toml), use the exact
[lock](../uv.lock) and artifact hashes. A wheel dependency range alone
does not reproduce the scan. Inspect wheel contents for Julia entry
scripts, including those importing BeforeIT, DSGE or MacroModelling.
Review the scripts and their intended execution context even if the
engines are acquired separately. The PyPI CPython 3.13 Linux x86_64 metadata
review found the following.

* NumPy 2.5.4 declares BSD-3-Clause, 0BSD, MIT, Zlib and CC0-1.0.
  SciPy 1.18.1 declares BSD-family terms and identifies bundled
  libgfortran under GPL-3.0-or-later **with GCC-exception-3.1** and
  libquadmath under LGPL-2.1-or-later. Verify the exception conditions,
  source availability, notices and ability to replace applicable shared
  libraries for each delivered binary. Inspect NumPy's native payload
  independently of its top-level expression.
* Pydantic 2.14.4, pydantic-core 2.50.5, annotated-types, attrs,
  croniter, jsonschema, jsonschema-specifications, PyYAML, referencing,
  rpds-py and typing-inspection identify MIT. python-dateutil identifies
  BSD-3-Clause, typing-extensions PSF-2.0 and tzdata Apache-2.0.
  Local Galadril SDK and pipeline distributions require owner authorization.
  Do not infer a third-party grant from missing metadata.

For any proposal to convey a covered work, examine
[GPL §§1, 4–6 and 13](https://www.gnu.org/licenses/gpl-3.0.html).
Determine whether components form a combined work or an aggregate.
Document actual imports, shared code and data structures, control flow,
linkage, generated source, independent utility and distribution together.
Process, VM, RPC and microservice boundaries cannot decide that question
alone. Preserve notices, mark modifications and provide corresponding
source and build or installation information as applicable. For a modified
network-interactive AGPL program, [§13](https://github.com/ViennaInstitute/CalibrateBeforeIT.jl/blob/66a442a01763d4b1a860d85441df26e1270ff972/LICENSE#L540-L553)
requires a prominent no-charge offer to remote users for the corresponding
source of that version, including covered combined GPLv3 code. Resolve
the scope before enabling that service. Check whether outputs reproduce
protected material independently.

Run the existing [distribution scan](../build/release/scan.sh) for
`economics` and the [image checks](../build/release/images.sh) on each
release architecture. Bind the signed artifact digest, CycloneDX SBOM,
vulnerability and license findings, actual notices, source delivery
mechanism and approval to the same revision. Include embedded binaries,
system libraries and separately delivered archives. The research TSV
cannot replace those controls. This review does not certify complete
transitive or binary coverage, signed releases or production approval.

## Proposal container

The qualification image adds [zlib 1.4](https://www.zlib.net/) from a
SHA-256-pinned source archive for the numerical extensions. The build
uses unmodified C sources and includes the archive's zlib license at
`/usr/share/licenses/zlib/LICENSE`. Preserve the source notice and identify
any future alterations. This layer belongs only to the container. Review
the base and numerical wheel notices separately before any distribution.

### Local distribution scan

On the reviewed macOS arm64 installation (CPython 3.13),
`build/release/scan.sh economics` with Trivy 0.76.2 produced a CycloneDX
inventory of 19 components. The Economics wheel SHA-256 was
`da28a579360fb53f9c22056d938630c23936a4650d3e261849821eb86dd008b7`.
The scan reported zero vulnerability records and **failed** the release
gate on four HIGH license matches. Each of the following files matched
both GPL-3.0 and GPL-3.0-with-GCC-exception.

* `numpy-2.5.4.dist-info/licenses/LICENSE.txt`
* `scipy-1.18.1.dist-info/LICENSE.txt`

Both notices include the GCC runtime section and exception text. The
scanner classifies text in those files. That observation alone does not
resolve the terms of a combined work. Keep the existing threshold, preserve
the notices and obtain a binary-specific review before considering release.
Repeat the scan for each Linux target and container. This result cannot
qualify those distributions or the separate Julia research profiles.

The [binary inventory and independent checks](../qualification/rights/README.md)
cover a later scan of wheel `011bf57fc501f9e12d87c3734ad4cfc4fb90a1cbaa8bee20c0fbb0714a7b0b77`.
All four alerts recurred. The macOS NumPy installation uses Accelerate
without shipping GCC shared libraries. SciPy ships three runtime libraries.
Both Linux x86_64 wheels carry OpenBLAS, libgfortran and libquadmath.
The Linux arm64 wheels carry OpenBLAS and libgfortran. Both include
quadmath notices without a corresponding standalone library or direct
import. Keep all findings open for release review.
