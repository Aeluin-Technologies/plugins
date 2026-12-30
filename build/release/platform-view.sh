#!/usr/bin/env bash
# Keep each single-platform view separate. Bazel outputs can be read-only.
set -euo pipefail
layout=$(cd "${1:?layout}" && pwd -P)
list=${2:?manifest list}
arch=${3:?architecture}
view=$(mktemp -d "${4:?private directory}/view.XXXXXXXX")
cp "$layout/oci-layout" "$view/"
ln -s "$layout/blobs" "$view/blobs"
jq -e --arg arch "$arch" '.manifests |= map(select(.platform.architecture == $arch)) |
    select((.manifests|length) == 1)' "$list" > "$view/index.json"
printf '%s\n' "$view"
