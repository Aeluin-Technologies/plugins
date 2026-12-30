#!/usr/bin/env bash
# Keep the publishing job independent of Bazel and its remote execution key.
set -euo pipefail
[[ $GITHUB_REF == refs/heads/main && $GITHUB_REPOSITORY_ID == 1509385407 ]]
cd "$RUNNER_TEMP"
curl --fail --silent --show-error --location --retry 3 \
    https://github.com/google/go-containerregistry/releases/download/v0.22.1/go-containerregistry_Linux_x86_64.tar.gz \
    -o crane.tar.gz
echo '0ab7a1d6932a213aed964ce97666c3077fe691c8606413674a8b3e0b9ec4cda0  crane.tar.gz' | sha256sum -c -
mkdir -p registry-tools
tar -xzf crane.tar.gz -C registry-tools crane
echo "$RUNNER_TEMP/registry-tools" >> "$GITHUB_PATH"
printf '%s' "$GH_TOKEN" | docker login ghcr.io -u "$GITHUB_ACTOR" --password-stdin
