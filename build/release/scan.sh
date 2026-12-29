#!/usr/bin/env bash
# Resolve one non-editable installation. Never scan an unrelated workspace venv.
set -euo pipefail
plugin=${1:?distribution}
out=${2:?output directory}
mkdir -p "$out"
private=$(mktemp -d)
trap 'rm -rf "$private"' EXIT
wheel=$(.venv/bin/python build/quality/distribution.py verify "$plugin" "$out")
name="galadril-plugin-${plugin//_/-}"
UV_PROJECT_ENVIRONMENT="$private/env" uv sync --locked --package "$name" --no-dev --no-editable
uv pip install --offline --no-deps --reinstall --python "$private/env/bin/python" "$wheel"
uv pip check --python "$private/env/bin/python"
if [[ $plugin == utils ]]; then
    mkdir "$private/rust"
    cp Cargo.lock "$private/rust/"
    trivy fs --format cyclonedx --output "$out/tracker.cdx.json" "$private/rust"
    jq -e '.components | length > 0' "$out/tracker.cdx.json" >/dev/null
    trivy fs --scanners vuln,license --severity HIGH,CRITICAL --exit-code 1 "$private/rust"
fi
trivy rootfs --format cyclonedx --output "$out/$plugin.cdx.json" "$private/env"
jq -e --arg name "$name" 'any(.components[]; .name == $name)' "$out/$plugin.cdx.json" >/dev/null
trivy rootfs --scanners vuln,license --license-full --format json --output "$out/$plugin.audit.json" "$private/env"
jq -e '[.Results[] | (.Vulnerabilities[]?, .Licenses[]?) | select(.Severity == "CRITICAL" or .Severity == "HIGH")] | length == 0' "$out/$plugin.audit.json" >/dev/null
