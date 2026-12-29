#!/usr/bin/env bash
# Prepare a release directory only after checking the version and complete inventory.
set -euo pipefail
plugin=${1:?distribution}
version=${2:?version}
out=dist/release
mkdir -p dist
mkdir "$out"
uv build --wheel --no-sources --out-dir "$out" "plugins/$plugin"
.venv/bin/python build/quality/distribution.py verify "$plugin" "$out" "$version"
bash build/release/scan.sh "$plugin" "$out"
bash build/release/images.sh "$plugin" "$out" prepare
if [[ -d plugins/$plugin/deploy ]]; then
    git archive --format=tar.gz --output="$out/$plugin-deployment.tar.gz" HEAD "plugins/$plugin/deploy" "plugins/$plugin/src"
fi
printf '%s\n' "$GITHUB_SHA" > "$out/source-revision.txt"
(cd "$out" && sha256sum -- * > ../SHA256SUMS)
mv dist/SHA256SUMS "$out/"
