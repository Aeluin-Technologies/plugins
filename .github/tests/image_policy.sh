#!/usr/bin/env bash
# Exercise the exact three OS license findings and deny any change of scope.
set -euo pipefail
filter=build/release/image-policy.jq
fixture=$(jq -n --slurpfile pins build/release/runtime.json '{
  Metadata:{OS:{Family:"wolfi"},ImageConfig:{architecture:"amd64"},DiffIDs:$pins[0].amd64},
  Results:[
    {Class:"os-pkgs",Type:"wolfi"},
    {Class:"license",Target:"OS Packages",Licenses:(
      ["glibc-2.44","glibc-2.44-locale-posix","ld-linux-2.44"] |
      map({PkgName:.,Name:"LGPL-2.1-or-later",FilePath:"",Severity:"HIGH",Category:"restricted"})
    )}]}')
check() {
    jq -e --arg arch amd64 --slurpfile pins build/release/runtime.json -f "$filter" >/dev/null
}
check <<< "$fixture"
for mutation in \
    '.Metadata.DiffIDs[1]="foreign"' \
    '.Metadata.ImageConfig.architecture="arm64"' \
    '.Results[0].Vulnerabilities=[{Severity:"HIGH"}]' \
    '.Results[1].Licenses[0].PkgName="other"' \
    '.Results[1].Licenses[0].Name="GPL-3.0"' \
    '.Results[1].Licenses[0].Severity="CRITICAL"' \
    '.Results[1].Target="Python Packages"' \
    '.Results[1].Class="license-file"' \
    '.Results[1].Licenses += [.Results[1].Licenses[0]]' \
    '.Results=[]'; do
    if jq "$mutation" <<< "$fixture" | check 2>/dev/null; then
        echo "Unexpected acceptance of $mutation" >&2
        exit 1
    fi
done
