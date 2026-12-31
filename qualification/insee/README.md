# France GDP release replay

Protocol before evaluating the replay. Extract the quarterly GDP row from
each INSEE chained-volume, seasonally and working-day adjusted percent
table. Require one matching row per page, the exact quarter labels and
publication date, and agreement with the 2026-Q1 headline to one decimal.
Exclude annual growth and carry-over. Compare each common quarter to the
December Eurostat FR quarterly growth computed from consecutive CLV20_MEUR
SCA B1GQ levels. Report all mismatches after rounding to one decimal
(half away from zero). The two historical bulletins measure revisions,
while the later snapshot is only a comparison and never a historical input.

## Results

Source: Insee. The two official publications for 2026-Q1 provide overlapping
quarterly observations. “First” means the first 2026-Q1 bulletin, including
its published historical estimates. It does not identify the first release
of every reported quarter. Growth is quarter-on-quarter in percent, with
no annualisation. Differences are percentage points.

| Reference period | 30 Apr first | 29 May detailed | Revision | Eurostat Dec | Dec minus detailed |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2025-Q2 | 0.4 | 0.3 | −0.1 | 0.2 | −0.1 |
| 2025-Q3 | 0.6 | 0.4 | −0.2 | 0.5 | +0.1 |
| 2025-Q4 | 0.2 | 0.2 | 0.0 | 0.2 | 0.0 |
| 2026-Q1 | 0.0 | −0.1 | −0.1 | −0.2 | −0.1 |

Both 2026-Q1 estimates matched the respective headline. The detailed
bulletin explicitly describes a 0.1 point downward revision, consistent
with the table calculation. INSEE references updated information and
annual-account benchmarking. Three of four reported quarterly growth
rates changed between bulletins. Only one detailed estimate matches the
December comparison after rounding. The mismatch cannot establish that
either source is erroneous. These series share the country, chained
volume, seasonal and working-day adjustments but have different information
dates. The December comparison uses the plugin's [SDMX decoder](../../plugins/economics/src/galadril_plugins/economics/sdmx/README.md)
and computes 100 times the change in consecutive levels divided by the
prior level. Its December levels may include later revisions.

## Availability and receipts

The release selector uses publication dates strictly before the simulated
decision day in the French calendar. It does not assign an unverified time
of publication. On 1 May it selects only the 30 April bulletin. On 30 May
it selects the 29 May bulletin. These decisions reconstruct published
information from dated pages retrieved later. They cannot establish local
availability in April or May, or prove that the rendered HTML was unchanged
since publication. The two INSEE figures are genuine published estimates.
The December capture is only eligible under its actual acquisition clock.
No vintage is fabricated from the Eurostat dataset update.

UTC completion times below use the local download modification time on
30 December 2026. Hashes identify the exact bytes replayed. The HTML
includes mutable navigation and publication schedules, so a later download
can fail the pin despite unchanged economic values. Preserve originals
outside this repository. A mismatch requires independent requalification.

| Local filename and official source | Publication | UTC completion | SHA-256 |
| --- | --- | --- | --- |
| [8986227.html](https://www.insee.fr/fr/statistiques/8986227) | INSEE Informations rapides 106, 30 April 2026 | 23:27:35.986098 | `35b702abdfb7329e16182eedcd784f148171f95ca52fe54d96f0f84fd99d755e` |
| [8999175.html](https://www.insee.fr/fr/statistiques/8999175) | INSEE Informations rapides 133, 29 May 2026 | 23:27:36.198947 | `e467b0487db228aec39b7ea4d48e57f46115d0ed169b1614f5cb5514d01d704f` |
| [gdp21.csv](https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/namq_10_gdp/Q.CLV20_MEUR.SCA.B1GQ.FR+EA21?format=SDMX-CSV) | Eurostat NAMQ_10_GDP snapshot, publication unknown | 22:46:05.552558 | `7188d18a1dde6240a50dccd30cfce9901b494e5faf95e78a088cea38de6d288b` |

## Reproduce

From the plugins repository root, with the three named inputs in a
read-only directory identified by `INSEE_RECEIPTS`, use the pinned Python
3.13 environment. No network fetches, external page execution, installation
or production intake are performed by the script.

```sh
export PYTHONPATH=plugins/economics/src
uv run --no-project --python 3.13 python -m unittest qualification.insee.test_replay
uv run --no-project --python 3.13 python -m qualification.insee.replay "$INSEE_RECEIPTS"
```

The synthetic controls check publication-day ambiguity, order-independent
release selection, duplicated tables, changed definitions, missing French
quarters, invalid levels, numeric precision, malformed growth, and changed
payloads. The parser is scoped to these publications and does not provide
a general INSEE feed or production connector.

[INSEE reuse terms](https://www.insee.fr/fr/information/2008466) apply
the Etalab Open Licence 2.0 to public information unless otherwise specified.
Retain attribution and known data-update dates, preserve meaning and avoid
claims of endorsement. The December calculation uses
[Eurostat statistics](https://ec.europa.eu/eurostat/help/copyright-notice).
The growth comparison and revision arithmetic are our own. No source pages,
logos, raw statistical files or navigation content are distributed.
