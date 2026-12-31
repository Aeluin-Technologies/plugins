"""Pinned sources and artifacts for isolated research test inputs."""

# The retired FRBNY candidate included non-redistributable media inputs.
# Reject them before any repository downloads, including cache resolution.
_EXCLUDED_TREES = [
    "93c474fff1cd9b5352d19c46056e49c0d08d8ae9",
    "8b64f0924e8da0e0c395828a944a90ae4df38329",
]

def _check_inputs(lock):
    if "calibrate_beforeit" in lock and len(lock["calibrate_beforeit"]) != 64:
        fail("missing or malformed CalibrateBeforeIT pin")
    for country, digest in lock["calibration"].items():
        if len(country) != 2 or not country.isalpha() or not country.isupper() or len(digest) != 64:
            fail("invalid calibration input")
    for entry in lock["packages"] + lock["artifacts"]:
        if len(entry["sha256"]) != 64 or len(entry["tree"]) != 40:
            fail("missing or malformed dependency pin")
        if entry["tree"] in _EXCLUDED_TREES or entry["name"] in ("Ghostscript_jll", "FFMPEG_jll"):
            fail("excluded media component")

def _install(ctx):
    lock = json.decode(ctx.read(ctx.attr.lock))
    _check_inputs(lock)
    downloads = []
    for package in lock["packages"]:
        downloads.append(ctx.download(
            url = "https://storage.julialang.net/package/{}/{}".format(package["uuid"], package["tree"]),
            output = package["name"] + ".tar.gz",
            sha256 = package["sha256"],
            block = False,
        ))
    for artifact in lock["artifacts"]:
        url = artifact.get("url", "https://storage.julialang.net/artifact/" + artifact["tree"])
        if not (url.startswith("https://storage.julialang.net/artifact/") or
                url.startswith("https://github.com/JuliaBinaryWrappers/") or
                url.startswith("https://github.com/JuliaTime/TZJData.jl/releases/")):
            fail("unapproved binary source")
        downloads.append(ctx.download(
            url = url,
            output = artifact["tree"] + ".tar.gz",
            sha256 = artifact["sha256"],
            block = False,
        ))
    for country, digest in lock["calibration"].items():
        downloads.append(ctx.download(
            url = "https://zenodo.org/api/records/18698434/files/{}_calibration_object.jld2/content".format(country),
            output = country + ".jld2",
            sha256 = digest,
            block = False,
        ))
    if "calibrate_beforeit" in lock:
        downloads.append(ctx.download(
            url = "https://codeload.github.com/ViennaInstitute/CalibrateBeforeIT.jl/tar.gz/66a442a01763d4b1a860d85441df26e1270ff972",
            output = "CalibrateBeforeIT.tar.gz",
            sha256 = lock["calibrate_beforeit"],
            block = False,
        ))
    for download in downloads:
        download.wait()
    names = [package["name"] + ".tar.gz" for package in lock["packages"]]
    names.extend([artifact["tree"] + ".tar.gz" for artifact in lock["artifacts"]])
    names.extend([country + ".jld2" for country in lock["calibration"]])
    if "calibrate_beforeit" in lock:
        names.append("CalibrateBeforeIT.tar.gz")
        rows = [
            "\t".join(["CalibrateBeforeIT", item["name"], item["uuid"], item["version"], item["tree"]])
            for item in lock["packages"]
        ]
        ctx.file("selection.tsv", "\n".join(rows) + "\n", executable = False)
    ctx.file("BUILD.bazel", """
filegroup(
    name = "archives",
    testonly = True,
    srcs = %s,
    visibility = ["//visibility:public"],
)
""" % repr(names) + ('exports_files(["selection.tsv"])\n' if "calibrate_beforeit" in lock else ""))

profile = repository_rule(
    implementation = _install,
    attrs = {"lock": attr.label(mandatory = True, allow_single_file = True)},
)
