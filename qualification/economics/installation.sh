#!/usr/bin/env bash
# Qualify a local wheel in a fresh environment without any other plugin.
set -euo pipefail
umask 077
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
shasum -a 256 -c sdk/SHA256SUMS
for build in first second; do
    uv build --offline --wheel --no-sources --out-dir "$dir/$build" plugins/economics
    .venv/bin/python build/quality/distribution.py verify economics "$dir/$build"
    .venv/bin/python qualification/economics/review_archive.py "$dir/$build"/*.whl "$dir/$build.zip"
done
cmp "$dir"/first/*.whl "$dir"/second/*.whl
cmp "$dir/first.zip" "$dir/second.zip"
shasum -a 256 "$dir"/first/*.whl
host="$dir/host/bin/python"
UV_PROJECT_ENVIRONMENT="$dir/host" uv sync --offline --locked --no-install-workspace --no-dev
export GALADRIL_PLUGIN_ALLOWLIST=economics
absent() {
    "$host" -I - <<'PY'
from importlib.util import find_spec
from galadril_plugin_runtime import PluginRegistry
if find_spec("galadril_plugins") and find_spec("galadril_plugins.economics"):
    raise RuntimeError("Package unexpectedly importable")
try:
    PluginRegistry.discover()
except ValueError as exc:
    if "allowlist" not in str(exc):
        raise
else:
    raise RuntimeError("Discovery admitted a missing distribution")
PY
}
absent
uv pip install --offline --no-deps --python "$host" "$dir"/first/*.whl
uv pip check --python "$host"
"$host" -I - <<'PY'
from galadril_plugin_runtime import PluginRegistry
from galadril_plugin_sdk.science import scientific_providers
registry = PluginRegistry.discover()
providers = scientific_providers(registry.catalog)
if len(providers) != 8 or len(registry.skills()) != 1 or len(registry.ontology_packages()) != 1:
    raise RuntimeError("Incomplete distribution")
for provider in providers:
    registry.proposal_contract(provider.capability.id, "0.1.0").load_factory()
PY
uv pip uninstall --python "$host" galadril-plugin-economics
absent
uv pip check --python "$host"
