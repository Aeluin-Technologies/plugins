"""Small pinned subset of an FRBNY checkout containing multi-gigabyte test data."""

_REVISION = "c09dfe881f8809f65b8c0f08a761ec6cc456a6fb"

def _frbny_inputs(ctx):
    files = []
    waiting = []
    for line in ctx.read(ctx.attr.inventory).splitlines():
        path, blob, digest, size = line.split("\t")
        if len(blob) != 40 or len(digest) != 64 or int(size) <= 0:
            fail("invalid FRBNY blob identity")
        if ".." in path or not (path.startswith("src/") and path.endswith(".jl") or
                                path in ["LICENSE", "Project.toml", "README.md"] or
                                path.startswith("test/models/representative/m1002/") and path.endswith(".h5")):
            fail("unapproved FRBNY input path")
        files.append("DSGE/" + path)
        waiting.append(ctx.download(
            url = "https://raw.githubusercontent.com/FRBNY-DSGE/DSGE.jl/" + _REVISION + "/" + path,
            output = "DSGE/" + path,
            sha256 = digest,
            block = False,
        ))
        if len(waiting) >= 12:
            for request in waiting:
                request.wait()
            waiting = []
    for request in waiting:
        request.wait()
    ctx.file("BUILD.bazel", """
exports_files(["DSGE/Project.toml"])
filegroup(
    name = "sources",
    testonly = True,
    srcs = %s,
    visibility = ["//visibility:public"],
)
""" % repr(files))

frbny_inputs = repository_rule(
    implementation = _frbny_inputs,
    attrs = {"inventory": attr.label(mandatory = True, allow_single_file = True)},
)
