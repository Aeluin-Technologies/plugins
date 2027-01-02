# Administrative law output evaluation

Use this offline exercise to compare synthetic model outputs against independent
criteria. It is separate from the deterministic condition-matrix tests in
`plugins/tests/test_law_conditions.py`. The latter test application logic.
The evaluator never calls the synthesis code and never authorizes a filing.

## Protocol

1. Install the locked workspace and record the plugin revision, Python version
   and lockfile digest. Run `uv run --no-sync python -m evaluation.legal export > tasks.json`.
   Every prompt includes the installed legal foundation, one route resolved by
   the production route map, a researcher mission, the writing instructions and
   the strict response schema that embeds the production `Condition` contract.
   The prompt digest binds those inputs. The fixture corpus contains no real
   client records.
2. Run each prompt in a fresh conversation with the authorized model, without
   retrieval, judge access or tools. Save the first raw reply even when empty,
   malformed or refused. Preserve task order. Pin model, revision, runtime,
   decoding settings and seed when available. Keep latency and token consumption
   with the run log. Do not mix results across prompt revisions or models.
3. Save a JSON object following this abbreviated shape. The actual file needs
   every exported case, its complete digest and the unedited answer as a string.

   ```json
   {
     "model": "recorded-model",
     "revision": "recorded-revision",
     "runtime": "recorded-runtime",
     "settings": "recorded-decoding-settings",
     "seed": null,
     "samples": [
       {"case":"ca01","digest":"...","response":"..."}
     ]
   }
   ```

4. Run `uv run --no-sync python -m evaluation.legal score capture.json > grades.json`.
   A stale, reordered or incomplete run is rejected. Any failed automatic
   check produces a nonzero exit. The report identifies the capture by digest,
   lists per-case failures and supplies the case-specific manual rubric without
   reproducing model text. The judge checks structured actions, selected axes,
   synthetic pinpoints and scope. It cannot verify prose merely from JSON.
5. For each case, have a legal reviewer inspect the raw paragraph against
   its rubric, exhibits and procedural posture. Record pass, fail or unresolved
   with a quoted passage and reason. Check that the wording matches proof
   strength, responds to objections, preserves authorized relief and omits
   invented facts, citations, identities and internal discussion. Examine any
   mismatch with the automatic grade separately. A clean machine report
   always requires human review.

These are public development scenarios, with no held-out generalization
claim. The exercise isolates one analytical branch and prose sample.
It does not qualify Scribe scheduling, retrieval, model safety in production,
legal applicability in an actual case or the rendered PDF.

## Judge controls

`uv run --no-sync python -m unittest evaluation.test_legal` runs hand-authored
positive and negative controls. The remote test target is
`//evaluation:legal_test`. An accepted control tests the judge, not a model.

## Recorded exercise

[Raw outputs, checks and qualitative observations](runs/README.md) cover
two independent runs of the fourteen development scenarios. Recheck the
second capture at commit `6ced6f492afaa5075fcdde0ea5dbbf76af5bcaeb`.
The current export uses primary instructions only. The closed exercise has
no reference reader. Historical digests must fail against changed prompts.

```sh
uv run --no-sync python -m evaluation.legal score evaluation/runs/revised.json
```
