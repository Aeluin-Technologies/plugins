#!/usr/bin/env bash
# Run from the repository root in an isolated CI checkout.
set -euo pipefail
umask 077
private=$(mktemp -d)
trap 'rm -rf "$private"' EXIT
: "${BUILDBUDDY_API_KEY:?BuildBuddy credentials are required}"
printf 'build --remote_header=x-buildbuddy-api-key=%s\n' "$BUILDBUDDY_API_KEY" > "$private/ci.bazelrc"
unset BUILDBUDDY_API_KEY
export BAZEL_STARTUP="--bazelrc=$private/ci.bazelrc"
remote_bazel() { bazel "$BAZEL_STARTUP" "$1" --config=ci --noannounce_rc "${@:2}"; }

sha256sum --check sdk/SHA256SUMS
for fixture in qualification/v*/SHA256SUMS; do
  (cd "$(dirname "$fixture")" && sha256sum --check SHA256SUMS)
done
uv sync --locked --group quality --no-editable
export PATH="$PWD/.venv/bin:$PATH"
selection=$(python build/quality/gate.py)
read -r -a projects <<< "$selection"
mkdir -p dist/quality
printf '%s\n' "${projects[@]}" > dist/quality/selection.txt

# The host contract, image isolation and coverage inventory always run in full.
remote_bazel test //... //:proposal_image_test //:service_image_test
remote_bazel build --config=engineering-rust //plugins/utils/tracker:{tracker,tracker_test,engineering_docs}
root=$(bazel info output_base)
ln -sfn "$root/external/+http_archive+crapper/src" .venv/crapper-src
ruff check plugins build
ruff format --check plugins build
basedpyright plugins build
python -m unittest discover -s plugins/tests

quality_report() { PYTHONPATH=.venv/crapper-src python build/quality/report.py "$@"; }
before=$(quality_report fingerprint)
tests=(//plugins/utils/tracker:tracker_test)
for path in plugins/tests/test_*.py; do
  tests+=("//:$(basename "$path" .py)")
done
remote_bazel coverage --combined_report=lcov --instrumentation_filter=//... \
  --instrument_test_targets --build_event_json_file="$private/events.json" "${tests[@]}"
quality_report capture "$before" bazel-out/_coverage/_coverage_report.dat \
  "$private/events.json" dist/quality "$(bazel info execution_root)"
quality_report report dist/quality
python build/quality/mutation.py dist/quality/mutations "${projects[@]}"
