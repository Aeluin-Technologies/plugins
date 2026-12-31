"""Pinned headless inputs. Never install packages or run maintainer scripts."""

def _fetch(ctx):
    packages = json.decode(ctx.read(ctx.attr.lock))
    pending = []
    inputs = []
    for name, entry in packages.items():
        path = entry["path"]
        if not path.startswith("pool/main/") or ".." in path or not path.endswith(".deb"):
            fail("Invalid Debian archive path")
        if not path.split("/")[-1].startswith(name + "_") or len(entry["sha256"]) != 64:
            fail("Invalid headless package identity")
        target = name + ".deb"
        pending.append(ctx.download(
            url = [
                "https://deb.debian.org/debian/" + path,
                "https://snapshot.debian.org/archive/debian/20260712T000000Z/" + path,
            ],
            output = target,
            sha256 = entry["sha256"],
            block = False,
        ))
        inputs.append(target)
    for result in pending:
        result.wait()
    ctx.file("BUILD.bazel", """
filegroup(
    name = "archives",
    srcs = %s,
    testonly = True,
    visibility = ["//visibility:public"],
)
""" % repr(inputs))

octave_reference = repository_rule(
    implementation = _fetch,
    attrs = {
        "lock": attr.label(
            default = Label("//qualification/dynare:runtime.lock.json"),
            allow_single_file = True,
        ),
    },
)
