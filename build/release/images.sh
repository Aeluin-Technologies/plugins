#!/usr/bin/env bash
# Stage once without registry credentials. Publishers only consume this run's layouts.
set -euo pipefail
mode=${1:?stage, publish, collect or promote}
root=dist/oci
audit="$root/audit"
sha=${GITHUB_SHA:?}
[[ ${GITHUB_REPOSITORY_ID:-} == 1509385407 && ${GITHUB_REF:-} == refs/heads/main ]]
[[ $sha =~ ^[0-9a-f]{40}$ ]]
[[ ${GITHUB_WORKFLOW_REF:-} == Aeluin-Technologies/plugins/.github/workflows/validate.yml@refs/heads/main ]]
case "$mode" in
    stage)
        mkdir -p "$audit"
        cp bazel-bin/plugins/utils/tracker/tracker "$root/tracker-linux-amd64"
        printf '%s\n' "$sha" > "$audit/source-revision.txt"
        ;;
    publish)
        [[ $GITHUB_EVENT_NAME == push ]]
        ;;
    collect|promote)
        [[ $GITHUB_EVENT_NAME == repository_dispatch ]]
        [[ ${VERSION:?} =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
        [[ ${PLUGIN:?}/v$VERSION == "${REQUESTED_TAG:?}" ]]
        case "$PLUGIN" in
            law|contentieux_administratif|contentieux_judiciaire|utils) ;;
            *) exit 1 ;;
        esac
        ;;
    *) exit 2 ;;
esac

roles=(law_proposal administrative_proposal administrative_mcp utils_proposal utils_service tracker)
declare -A owner=(
    [law_proposal]=law [administrative_proposal]=contentieux_administratif
    [administrative_mcp]=contentieux_administratif [utils_proposal]=utils
    [utils_service]=utils [tracker]=utils
)
declare -A repositories=(
    [law_proposal]=galadril-plugin-law-proposal
    [administrative_proposal]=galadril-plugin-contentieux-administratif-proposal
    [administrative_mcp]=galadril-plugin-contentieux-administratif-mcp
    [utils_proposal]=galadril-plugin-utils-proposal
    [utils_service]=galadril-plugin-utils
    [tracker]=galadril-utils-email-tracker
)
private=$(mktemp -d)
trap 'rm -rf "$private"' EXIT
if [[ $mode != stage ]]; then
    (cd "$root" && sha256sum --quiet --strict -c SHA256SUMS)
    [[ $(cat "$audit/source-revision.txt") == "$sha" ]]
fi

# Give Trivy exactly one platform manifest even with a nested multi-platform index.
scan() {
    local arch=$1 view="$private/view" report
    mkdir -p "$view"
    cp "$layout/oci-layout" "$view/"
    ln -sfn "$PWD/$layout/blobs" "$view/blobs"
    jq -e --arg arch "$arch" '.manifests |= map(select(.platform.architecture == $arch)) |
        select((.manifests|length) == 1)' "$list" > "$view/index.json"
    report="$audit/$role-$arch"
    trivy image --platform "linux/$arch" --input "$view" --format cyclonedx --output "$report.cdx.json"
    jq -e '.components | length > 0' "$report.cdx.json" >/dev/null
    trivy image --platform "linux/$arch" --input "$view" --scanners vuln,license \
        --license-full --severity HIGH,CRITICAL --format json --output "$report.audit.json"
    jq -c '.Results[] | (.Vulnerabilities[]? | [.PkgName,.Severity,.VulnerabilityID]),
        (.Licenses[]? | [.PkgName,.Severity,.Name,.FilePath])' "$report.audit.json"
    jq -e --arg arch "$arch" --slurpfile pins build/release/runtime.json \
        -f build/release/image-policy.jq "$report.audit.json"
}

tag_exact() {
    local tag=$1 tags
    tags=$(crane ls "$repository")
    if ! grep -Fxq "$tag" <<< "$tags"; then
        crane tag "$reference" "$tag"
    fi
    [[ $(crane digest "$repository:$tag") == "$digest" ]]
}

verify_signature() {
    cosign verify --certificate-identity "$GITHUB_SERVER_URL/$GITHUB_WORKFLOW_REF" \
        --certificate-github-workflow-sha "$sha" --certificate-github-workflow-trigger push \
        --certificate-oidc-issuer https://token.actions.githubusercontent.com "$reference" >/dev/null
}

printf 'role\timage\n' > "$private/images.tsv"
for role in "${roles[@]}"; do
    layout="$root/$role"
    if [[ $mode == stage ]]; then
        source_layout="bazel-bin/${role}_images"
        if [[ $role == tracker ]]; then source_layout=bazel-bin/plugins/utils/tracker/images; fi
        cp -RL "$source_layout" "$layout"
    fi
    digest=$(jq -er 'select((.manifests|length)==1) | .manifests[0].digest' "$layout/index.json")
    [[ $digest =~ ^sha256:[a-f0-9]{64}$ ]]
    list="$layout/blobs/sha256/${digest#sha256:}"
    printf '%s  %s\n' "${digest#sha256:}" "$list" | sha256sum --check
    jq -e '[.manifests[].platform | .os + "/" + .architecture] | sort == ["linux/amd64","linux/arm64"]' "$list" >/dev/null
    repository="ghcr.io/aeluin-technologies/${repositories[$role]}"
    reference="$repository@$digest"
    if [[ $mode == stage ]]; then
        scan amd64
        scan arm64
    else
        grep -Fxq "$(printf '%s\t%s' "$role" "$reference")" "$audit/images.tsv"
        if [[ $mode == publish ]]; then
            crane push "$layout" "$reference"
            cosign sign --yes "$reference"
            verify_signature
            tag_exact "$sha"
        else
            [[ ${owner[$role]} == "$PLUGIN" ]] || continue
            [[ $(crane digest "$repository:$sha") == "$digest" ]]
            verify_signature
            if [[ $mode == collect ]]; then
                cp "$audit/$role-"{amd64,arm64}.{cdx,audit}.json dist/release/
            else
                grep -Fxq "$(printf '%s\t%s' "$role" "$reference")" dist/release/images.tsv
                tag_exact "v$VERSION"
            fi
        fi
    fi
    printf '%s\t%s\n' "$role" "$reference" >> "$private/images.tsv"
done
if [[ $mode == stage ]]; then
    cp "$private/images.tsv" "$audit/"
    (cd "$root" && find . -type f -print0 | sort -z | xargs -0 sha256sum > "$private/checksums")
    mv "$private/checksums" "$root/SHA256SUMS"
elif [[ $mode == collect ]]; then
    cp "$private/images.tsv" dist/release/
    if [[ $PLUGIN == utils ]]; then cp "$root/tracker-linux-amd64" dist/release/; fi
fi
