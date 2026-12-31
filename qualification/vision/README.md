# Installed worker and Vision boundary

This operator-only test consumes the sibling
[execution adapter](https://github.com/Aeluin-Technologies/Galadril/tree/daea8a2cc09253ace09d9f6b018cc97b39ad0e37/platform/vision/execution_adapter)
and the installed Economics distribution. Neither distribution depends on
the other's private implementation. No service is contacted. Use an isolated
review machine with trusted code and no credentials. From the plugins root,
use a clean checkout of the specified host and the independently admitted
[Eurostat files](../economics/receipts.csv) in a private directory.

```bash
set -euo pipefail
test "$(git -C ../Galadril rev-parse HEAD)" = daea8a2cc09253ace09d9f6b018cc97b39ad0e37
test -z "$(git -C ../Galadril status --porcelain)"
uv sync --locked --group quality --no-editable --reinstall-package galadril-plugin-economics
export ECONOMICS_CAPTURES="${CAPTURES:?absolute path to the four CSV files}"
export PYTHONPATH="$PWD/../Galadril/platform/vision/execution_adapter:$PWD/qualification/economics"
OPENBLAS_NUM_THREADS=1 .venv/bin/python -B qualification/vision/test_worker.py
(cd qualification/vision && ../../.venv/bin/basedpyright --pythonpath ../../.venv/bin/python)
```

The Python 3.13 macOS arm64 replay used the release-candidate wheel
`011bf57fc501f9e12d87c3734ad4cfc4fb90a1cbaa8bee20c0fbb0714a7b0b77`.
The [supervisor](worker.py) checks the installed tree and manifest against
two different commitments at startup and for each authorization. This
trusted test uses those two digests as stand-ins for deployment bindings.
It assumes a private immutable environment, trusted interpreter and SDK,
and preauthorized test data. Checking the tree after Python imports is
unsuitable for admitting untrusted code. The resource fields are declarations.
The test grants no real credentials and enforces no VM isolation or CPU quota.

Each of the 18 invocations starts a fresh worker with isolated Python
imports and no inherited credentials. The [15 accepted receipts](receipts.csv)
bind the exact input and sorted JSON result. Every receipt required two
admissions and one release after process exit. One reserved artifact field
was rejected before admission, one revocation stopped execution after startup
and a final refusal withheld a valid response. None of the three denials
produced a receipt. The behavior candidate passes from one real factory to
the next. Its six simulation arguments are checked before any Julia run.

The second replay matched every receipt for all eight factories, including
both French and euro-area projection pairs. Numerical and serialization
differences on another platform require investigation. Do not refresh
receipts automatically. No model selection, live entitlement or publication
follows from reproducing these calls.
