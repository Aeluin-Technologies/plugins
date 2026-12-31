#!/usr/bin/env bash
# Each phase runs on a separate clean main checkout.
set -euo pipefail
umask 077
[[ ${GITHUB_REPOSITORY_ID:-} == 1509385407 && ${GITHUB_REF:-} == refs/heads/main ]]
[[ ${GITHUB_EVENT_NAME:-} == push || ${GITHUB_EVENT_NAME:-} == repository_dispatch ]]
phase=${1:?qualification phase}
private=$(mktemp -d)
trap 'rm -rf "$private"' EXIT
if [[ $phase != security ]]; then
    printf 'build --remote_header=x-buildbuddy-api-key=%s\n' "${BUILDBUDDY_API_KEY:?}" > "$private/ci.bazelrc"
    unset BUILDBUDDY_API_KEY
    export BAZEL_STARTUP="--bazelrc=$private/ci.bazelrc"
fi
remote_bazel() { bazel "$BAZEL_STARTUP" "$1" --config=ci --noannounce_rc "${@:2}"; }

for fixture in sdk/SHA256SUMS qualification/v*/SHA256SUMS; do
    if [[ $fixture == sdk/* ]]; then
        sha256sum --check "$fixture"
    else
        (cd "$(dirname "$fixture")" && sha256sum --check SHA256SUMS)
    fi
done
uv sync --locked --group quality --no-editable
export PATH="$PWD/.venv/bin:$PATH"
mkdir -p dist/quality
selection=$(python build/quality/gate.py)
read -r -a projects <<< "$selection"
printf '%s\n' "${projects[@]}" > dist/quality/selection.txt

link_crapper() {
    remote_bazel build @crapper//:crapper
    local root
    root=$(bazel info output_base)
    ln -sfn "$root/external/+http_archive+crapper/src" .venv/crapper-src
}
quality_report() { PYTHONPATH=.venv/crapper-src python build/quality/report.py "$@"; }

case "$phase" in
    lint)
        ruff check plugins build .github/tests
        ruff format --check plugins build .github/tests
        shellcheck build/quality/*.sh build/release/*.sh
        remote_bazel build --config=engineering-rust //plugins/utils/tracker:{tracker,tracker_test,engineering_docs}
        ;;
    types)
        link_crapper
        basedpyright plugins build
        ;;
    tests)
        remote_bazel test //...
        python -m unittest discover -s plugins/tests
        ;;
    sdk)
        python .github/tests/workflow_policy.py
        bash .github/tests/image_policy.sh
        bash .github/tests/platform_view.sh
        remote_bazel test //:test_public_boundary //:test_wire_schema //:test_ontologies \
            //:test_release_review //:test_utils_packaging //build/quality:test_distribution
        ;;
    coverage)
        link_crapper
        before=$(quality_report fingerprint)
        tests=(//plugins/utils/tracker:tracker_test)
        for path in plugins/tests/test_*.py; do
            tests+=("//:$(basename "$path" .py)")
        done
        remote_bazel coverage --combined_report=lcov --instrumentation_filter=//... \
            --instrument_test_targets --build_event_json_file="$private/events.json" "${tests[@]}"
        execution_root=$(bazel info execution_root)
        quality_report capture "$before" bazel-out/_coverage/_coverage_report.dat \
            "$private/events.json" dist/quality "$execution_root"
        quality_report report dist/quality
        ;;
    mutations)
        python build/quality/mutation.py dist/quality/mutations "${projects[@]}"
        ;;
    security)
        status=0
        for plugin in "${projects[@]}"; do
            uv build --wheel --no-sources --out-dir dist "plugins/$plugin"
            bash build/release/scan.sh "$plugin" dist || status=1
        done
        sha256sum dist/*.whl
        exit "$status"
        ;;
    oci)
        remote_bazel test //:proposal_image_test //:service_image_test //:economics_proposal_image_test
        remote_bazel build --remote_download_toplevel //:law_proposal_images \
            //:administrative_proposal_images //:administrative_mcp_images \
            //:utils_proposal_images //:utils_service_images //plugins/utils/tracker:{images,tracker}
        bash build/release/images.sh stage
        ;;
    *) exit 2 ;;
esac
