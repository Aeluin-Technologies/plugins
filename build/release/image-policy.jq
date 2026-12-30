# Trivy emits only HIGH and CRITICAL findings. Never exempt a vulnerability.
# Bind the three approved OS license records to all five uncompressed base layers.
def runtime_license:
  .Severity == "HIGH" and .Name == "LGPL-2.1-or-later" and
  .Category == "restricted" and .FilePath == "";

($pins[0][$arch]) as $base |
($base | length) == 5 and
.Metadata.ImageConfig.architecture == $arch and
.Metadata.OS.Family == "wolfi" and
.Metadata.DiffIDs[:5] == $base and
any(.Results[]; .Class == "os-pkgs" and .Type == "wolfi") and
all(.Results[]; (.Vulnerabilities // [] | length) == 0) and
([.Results[] | . as $result | .Licenses[]? |
    if $result.Class == "license" and $result.Target == "OS Packages" and runtime_license
    then .PkgName else error("Unapproved license finding: \(.)") end
  ] | sort) == ["glibc-2.44","glibc-2.44-locale-posix","ld-linux-2.44"]
