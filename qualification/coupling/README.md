# Annual pension and treasury co-simulation

Two private processes exchanged 31 annual decisions in each of eight
French scenarios and then repeated the entire experiment. A pinned
Julia 1.10.14 rule computes the financing gap. Python's existing
`project_debt` advances the treasury. In the baseline population scenario
with 3% nominal interest, the 2055 gross debt ratio was 195.16% of GDP
at a constant levy and 176.89% with feedback from debt. These are
conditional accounting paths. Neither path establishes a sustainable
levy or an actual forecast for France.

## Contract

The [protocol](PROTOCOL.md) was fixed at SHA-256
`dd7abeb20256f8b89aebb091eaef92c9cbde3613322dd97e501c24660d6906b8`
before the experiment. [The GOL recipe](scenario.json) binds the
demographic inputs, starting history, Python fiscal source, native
Julia function and runtime archive. The two plugin identities are
research roles. Only the Economics wheel is a packaged plugin.
No second plugin was granted tenant access.

Let d be gross debt divided by nominal GDP. Let r be the payroll share
that would balance all promised benefits. Both ratios use fractions.

1. At year t, the pension process sets the actual levy to
   0.27 + feedback × (d[t−1] − 1.126). It asks the treasury to fund
   0.55 × (r[t] − levy) of current GDP. The levy does not change
   population, wages, labor supply or productivity in this experiment.
2. The treasury computes d[t] = d[t−1] × (1 + interest) / (1 + growth)
   − (0.005 − gap[t]). Both terms in parentheses in the primary
   balance are fractions of current GDP. The assumed pension gap
   enters once. Nominal growth compounds the change in the real output
   index with the assumed deflator after the first year.
3. Before accepting a new stock, an independent calculation uses
   nominal wages, contributor and retiree proportions, gross interest,
   levies and pension outlays in levels with 40 decimal digits. Its
   GDP deflator compounds from the original base. The maximum absolute
   discrepancy over both ratios was below 3.22e-15. Both calculations
   share the projected population series and policy assumptions.

The [effective plan](plan.json) has the unique order `pensions.fund`,
then `economics.rollover`. The two-step adapter accepts only the reviewed
bytes and their exact native dependencies. Its hand-coded execution
specializes this one plan. It does not interpret arbitrary expressions.
A receipt commits to the previous accepted step, scenario, year, model
and projected inputs. The worker must return that identifier and year.
The annual ledger is local and immutable. A failure discards the run.
Removing either component invalidates both actions. A past receipt cannot
grant access, authenticate a remote worker or replace Registry approval.

## Results

[Terminal balances, numerical errors and chained receipts](results.csv)
include all scenarios. CSV rates and ratios use fractions. The table
expresses the final two columns in percent of 2055 GDP.

| Population | Nominal interest | Feedback | Gross debt | Pension transfer |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 3% | 0 | 195.16 | 5.13 |
| Baseline | 3% | 0.05 | 176.89 | 3.45 |
| Baseline | 4% | 0 | 243.64 | 5.13 |
| Baseline | 4% | 0.05 | 209.47 | 2.59 |
| No migration | 3% | 0 | 214.04 | 5.65 |
| No migration | 3% | 0.05 | 190.70 | 3.60 |
| No migration | 4% | 0 | 266.18 | 5.65 |
| No migration | 4% | 0.05 | 225.58 | 2.67 |

Higher rates can coincide with lower final transfers under the feedback
rule because a larger debt stock raises payroll contributions. A lower
transfer shifts the financing burden to workers. The experiment contains
no welfare measure, price response, stochastic uncertainty or revenue
behavior and cannot rank the policies.

## Replay

Use the signed [GOL compiler](https://github.com/Aeluin-Technologies/GOL/commit/615ddd2f99bf76baa701cb89a7366b8d6f3de1ff)
built using the [composition instructions](../composition/README.md).
From the plugins repository in the pinned environment, run

```sh
PYTHONPATH=plugins/economics/src uv run --no-sync python qualification/coupling/recompile.py "$compiler"
```

The native compiler reproduced the archive, rejected replacing the
pension rule's lag with current debt as a cycle, and rejected missing
history, invalid versions and incompatible frequencies. The BuildBuddy
targets are `//qualification/coupling:test_link` and the explicit
`//qualification/coupling:native` on Linux x86-64. The latter runs
the original Julia source offline. The numerical receipt comparison
requires this exact profile. Review any change in compiler, data,
floating-point environment or rule before accepting new bytes.

An independent reconstruction from the two raw Eurostat JSON-stat
files using 60 decimal digits agreed on all 248 annual observations
within 2.73e-15. All eight final receipts also matched a separate
Python implementation of the pension calculation. The archive digest
is checked by Bazel. Use the approved BuildBuddy test for native replay.
