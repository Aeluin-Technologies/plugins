#!/usr/bin/env bash
# Prepare every OCI index and inspect both architectures before the first push.
set -euo pipefail
umask 077
plugin=${1:?distribution}
out=${2:?output directory}
mode=${3:?prepare or publish}
[[ $mode == prepare || $mode == publish ]]
private=$(mktemp -d)
trap 'rm -rf "$private"' EXIT
printf 'build --remote_header=x-buildbuddy-api-key=%s\n' "${BUILDBUDDY_API_KEY:?}" > "$private/ci.bazelrc"
unset BUILDBUDDY_API_KEY
remote_bazel() { bazel --bazelrc="$private/ci.bazelrc" "$1" --config=ci --noannounce_rc --remote_download_toplevel "${@:2}"; }
mkdir -p "$out"
case "$plugin" in
    law) roles=(law_proposal) ;;
    recours_contentieux_administratif) roles=(administrative_proposal administrative_mcp) ;;
    contentieux_judiciaire) roles=() ;;
    utils) roles=(utils_proposal utils_service tracker) ;;
    *) exit 1 ;;
esac
declare -A repositories=(
    [law_proposal]=galadril-plugin-law-proposal
    [administrative_proposal]=galadril-plugin-recours-contentieux-administratif-proposal
    [administrative_mcp]=galadril-plugin-recours-contentieux-administratif-mcp
    [utils_proposal]=galadril-plugin-utils-proposal
    [utils_service]=galadril-plugin-utils
    [tracker]=galadril-utils-email-tracker
)
inventory="$out/images.tsv"
if [[ $mode == prepare ]]; then
    printf 'role\timage\n' > "$inventory"
fi
for role in "${roles[@]}"; do
    target="//:${role}_images"
    layout="bazel-bin/${role}_images"
    push="//:push_$role"
    if [[ $role == tracker ]]; then
        target=//plugins/utils/tracker:images
        layout=bazel-bin/plugins/utils/tracker/images
        push=//plugins/utils/tracker:push
        if [[ $mode == prepare ]]; then
            remote_bazel build //plugins/utils/tracker:tracker
            cp bazel-bin/plugins/utils/tracker/tracker "$out/tracker-linux-amd64"
        fi
    fi
    remote_bazel build "$target"
    digest=$(jq -er 'select((.manifests|length)==1) | .manifests[0].digest' "$layout/index.json")
    [[ $digest =~ ^sha256:[a-f0-9]{64}$ ]]
    list="$layout/blobs/sha256/${digest#sha256:}"
    printf '%s  %s\n' "${digest#sha256:}" "$list" | sha256sum --check
    jq -e '[.manifests[].platform | .os + "/" + .architecture] | sort == ["linux/amd64","linux/arm64"]' "$list" >/dev/null
    reference="ghcr.io/aeluin-technologies/${repositories[$role]}@$digest"
    if [[ $mode == prepare ]]; then
        printf '%s\t%s\n' "$role" "$reference" >> "$inventory"
        for arch in amd64 arm64; do
            trivy image --platform "linux/$arch" --input "$layout" --format cyclonedx --output "$out/$role-$arch.cdx.json"
            jq -e '.components | length > 0' "$out/$role-$arch.cdx.json" >/dev/null
            trivy image --platform "linux/$arch" --input "$layout" --scanners vuln,license --license-full --severity HIGH,CRITICAL --exit-code 1
        done
    else
        grep -Fxq "$(printf '%s\t%s' "$role" "$reference")" "$inventory"
        remote_bazel run "$push"
        cosign sign --yes "$reference"
        cosign verify --certificate-identity "$GITHUB_SERVER_URL/$GITHUB_WORKFLOW_REF" --certificate-oidc-issuer https://token.actions.githubusercontent.com "$reference" >/dev/null
    fi
done
