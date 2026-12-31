# Mesa activation and simultaneous orders

**All 1,280 firm plans from the four two-phase schedules matched the
integer reference.** Both immediate-update schedules diverged in round
one. The difference is material early in the run even though final
aggregate plans differ by only one or two euros.

This is an isolated research comparator for Mesa 3.5.5. The original
experiment checks how information passes between agents under a specified
activation policy. It supplies no calibration or validation of a national
firm population or BeforeIT and is absent from the economics wheel.
The [pre-execution protocol](PROTOCOL.md) had SHA-256
`8fd944c3762c21cd889cbb73c4b5369c988df08b2ae9eb187fbed0630a35b2fa`.

## Decision rule

One representative firm per French section A–T uses the
[frozen FIGARO France table](../../plugins/economics/src/galadril_plugins/economics/networks/README.md).
The source is Eurostat naio_10_fcp_ii4, annual 2023 current basic prices,
original response SHA-256
`283d2922dd003f749dad215159ddc8149b3c2713761370e0d3f67821499ce47b`.
The [Eurostat conditions](https://ec.europa.eu/eurostat/help/copyright-notice)
apply to the underlying statistics. The logged incremental plans are
derived scenario outcomes. No individual firms were observed.

Convert transaction Zᵢⱼ and buyer output Xⱼ from millions to integer
thousands of euros, their original precision. For each firm i let dᵢ
be one million euros for energy D and zero elsewhere. From zero plans
compute 16 iterations of

```text
planᵢ(t+1) = dᵢ + Σⱼ floor((2 × planⱼ(t) × Zᵢⱼ + Xⱼ) / (2 × Xⱼ))
```

This rounds each requested input to the nearest euro with ties upward.
The scalar reference instead loops over buyers, starts from a frozen
vector, and distributes integer amounts by quotient and remainder.
This checks exact scheduler semantics for the specified common coefficients.
Plans change across iterations. They are neither observed quarterly flows
nor independent new spending in each iteration.

[Mesa's agent model](https://mesa.readthedocs.io/stable/overview.html)
registers agents and invokes the model step. The experiment uses actual
`AgentSet.do` or `shuffle_do` calls. Each decision writes only the firm's
pending value. A second activation installs all pending values. The negative
control installs each plan immediately so later firms can react to revised
plans within the same round. This is a legitimate different timing rule,
unsuitable for the simultaneous interpretation.

## Evidence

Each run checks 320 decisions, 320 installations, schedule membership,
step count and an exact repeat with the same seed. In [traces.csv](traces.csv)
the two character sequences record observed decision order and installation
order. In the immediate cases these two events alternate within each firm.
Columns A–T give the resulting plan vector in euros after each step.

| Activation | Seed | First mismatch | Plans differing | Largest error EUR | Round 16 total EUR |
| --- | ---: | ---: | ---: | ---: | ---: |
| Forward barrier | 17 | none | 0 | 0 | 1,960,747 |
| Reverse barrier | 17 | none | 0 | 0 | 1,960,747 |
| Shuffled barrier | 17 | none | 0 | 0 | 1,960,747 |
| Shuffled barrier | 9026 | none | 0 | 0 | 1,960,747 |
| Forward immediate | 17 | 1 | 253 | 11,100 | 1,960,749 |
| Reverse immediate | 17 | 1 | 239 | 18,384 | 1,960,748 |

For example, C precedes D in forward registration. With immediate reverse
activation C already sees the new D demand and adds EUR 18,384 in round
one. The reference keeps C at zero until round two. A comparison only
at the final aggregate would conceal the timing error. No particular
activation policy is claimed to describe real-world firms.

## Restricted replay environment and reuse

The [PyPI distribution](https://pypi.org/project/Mesa/3.5.5/) used here was
`mesa-3.5.5-py3-none-any.whl`, 294,864 bytes, SHA-256
`2abc8012bba4dd86eb06e9f4ab5e1f40e89b3132caa10c1f47d578f18f29c011`.
The [overlay pin](requirements.txt) covers only that wheel. The reviewed
wheel includes Apache 2.0 LICENSE
(`cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`)
and NOTICE
(`19bb16a0ad105afd49c99ff17abdacfa336296fd11b5697ed14aed94900d1cf8`),
Copyright 2014–2024 Core Mesa Team and contributors. Retain applicable
license and attribution notices upon redistribution. No third-party model,
example, visualization, dependency wheel or vendor implementation is bundled.

The local research base was CPython 3.13.15 on macOS with NumPy 2.5.4
(BSD-3-Clause, 0BSD, MIT, Zlib, CC0-1.0 per metadata), pandas 3.1.0
(BSD-3-Clause), SciPy 1.18.1 (BSD-family with additional bundled notices),
tqdm 4.70.1 (MPL-2.0 and MIT) and Pydantic 2.14.1 (MIT).
Mesa's metadata additionally declares Pythran ≥0.17.0 on Darwin. The
existing base lacked it. Only the Mesa wheel was installed into a temporary
target. Import, the tested calls and all traces succeeded without Pythran.
This leaves the complete macOS dependency profile unqualified. No compiled
acceleration, graphical extras, redistribution approval, transitive SBOM,
Linux parity, supply-chain attestation or performance claim follows.

With the reviewed scientific base, approved local wheel directory and
empty temporary output directory set as below, run from the plugins
repository. Keep the optional target outside the source tree.

```sh
uv pip install --python "$PYTHON" --offline --no-build --no-deps --no-index \
  --find-links "$WHEELS" --target "$OUTPUT/mesa-lib" --require-hashes \
  -r qualification/mesa/requirements.txt
export PYTHONPATH="$OUTPUT/mesa-lib:$PWD/plugins/economics/src"
uv run --no-project --python "$PYTHON" python qualification/mesa/test_activation.py
uv run --no-project --python "$PYTHON" python qualification/mesa/activation.py > "$OUTPUT/traces.csv"
cmp qualification/mesa/traces.csv "$OUTPUT/traces.csv"
basedpyright --project qualification/mesa/pyrightconfig.json --pythonpath "$PYTHON" qualification/mesa
```

The measured trace SHA-256 is
`d9c2cec3a5c4530f239cd803db002aa5e8a80969a187ad31f935118eabc2ebd9`.
Mesa 3.5.5 has no py.typed marker. The [local interface declarations](typings/mesa/__init__.pyi)
describe the signatures used from agent.py, agentset.py, model.py and
experimental/scenarios/scenario.py. They apply only to static checking.
The local configuration inherits the repository's strict checks.
