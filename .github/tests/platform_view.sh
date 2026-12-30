#!/usr/bin/env bash
# A read-only Bazel layout must be usable across all twelve independent scans.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/blobs"
printf '%s\n' '{"imageLayoutVersion":"1.0.0"}' > "$tmp/oci-layout"
chmod 0444 "$tmp/oci-layout"
printf '%s\n' '{"manifests":[{"platform":{"architecture":"amd64"}},{"platform":{"architecture":"arm64"}}]}' > "$tmp/list"
for role in {1..6}; do
    for arch in amd64 arm64; do
        directory=$(bash build/release/platform-view.sh "$tmp" "$tmp/list" "$arch" "$tmp")
        test -f "$directory/oci-layout"
        test -d "$directory/blobs"
        jq -e --arg arch "$arch" '[.manifests[].platform.architecture] == [$arch]' "$directory/index.json" >/dev/null
        printf '%s\t%s\t%s\n' "$directory" "$role" "$arch" >> "$tmp/views"
    done
done
[[ $(cut -f1 "$tmp/views" | sort -u | wc -l) -eq 12 ]]
