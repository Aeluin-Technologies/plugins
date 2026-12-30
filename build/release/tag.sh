#!/usr/bin/env bash
# Dispatch data is untrusted. Resolve the reviewed tag to the exact running main commit.
set -euo pipefail
[[ $GITHUB_REF == refs/heads/main && $GITHUB_EVENT_NAME == repository_dispatch ]]
[[ $GITHUB_REPOSITORY_ID == 1509385407 ]]
tag=${REQUESTED_TAG:?}
selection=$(uv run --no-sync python build/quality/distribution.py tag "$tag")
object=$(gh api "repos/$GITHUB_REPOSITORY/git/ref/tags/$tag" --jq '.object | select(.type == "tag") | .sha')
[[ $object =~ ^[0-9a-f]{40}$ ]]
gh api "repos/$GITHUB_REPOSITORY/git/tags/$object" |
    jq -e --arg sha "$GITHUB_SHA" --arg tag "$tag" \
        '.verification.verified and .tag == $tag and .object.type == "commit" and .object.sha == $sha'
[[ $(gh api "repos/$GITHUB_REPOSITORY/commits/main" --jq .sha) == "$GITHUB_SHA" ]]
printf '%s\n' "$selection" | sed -e 's/^plugin=/PLUGIN=/' -e 's/^version=/VERSION=/' >> "$GITHUB_ENV"
