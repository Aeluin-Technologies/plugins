"""Pinned scientific qualification inputs. Only the executor expands archives."""

load("@bazel_tools//tools/build_defs/repo:http.bzl", "http_file")

load(":frbny.bzl", "frbny_inputs")
load(":profiles.bzl", "profile")

def _julia(_ctx):
    http_file(
        name = "julia_linux_x86_64",
        urls = ["https://julialang-s3.julialang.org/bin/linux/x64/1.10/julia-1.10.14-linux-x86_64.tar.gz"],
        sha256 = "6fd79bad660a4e34205da931bdd3afc6d86613a8189b76acecb26e6f06a67386",
    )
    http_file(
        name = "julia_general",
        urls = ["https://codeload.github.com/JuliaRegistries/General/tar.gz/a500bcc7f3060921d303a51fcea5039f31f70099"],
        sha256 = "a74eef70f1921218d662da3c1fff905fa1098f53c78c6d3a1d9fad081e7f0c5b",
    )
    http_file(
        name = "julia_frbny_project",
        urls = ["https://raw.githubusercontent.com/FRBNY-DSGE/DSGE.jl/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb/Project.toml"],
        sha256 = "f5f5fd56a71e0ffe67d2a1623dd5fb48e7ea085b04574b42e112fdf099737873",
    )
    source = "https://raw.githubusercontent.com/FRBNY-DSGE/DSGE.jl/c09dfe881f8809f65b8c0f08a761ec6cc456a6fb/"
    fixtures = "test/models/representative/m1002/"
    for name, path, digest in [
        ("license", "LICENSE", "13d55c9058b478a6cec98e88922ba86cb16c33dc7fa7a9a306e7ed6c1d7c60e7"),
        ("gensys", "src/solve/gensys.jl", "a8bba403c557dd27176b9045cb4b236998c55fd4a5fd36cbb5a58fe9b85aba1b"),
        ("eqcond", fixtures + "eqcond.h5", "0dd4edae56f7aa0e25cb3482feb9a925d973e95eade7dd3d567e55e8bd5580b8"),
        ("transition", fixtures + "transition.h5", "a41d1c73722e4ff6b38d54fdf7c1ea2d26b5c0fe8fe480047ec0096c043a4bc8"),
    ]:
        http_file(
            name = "frbny_dev_" + name,
            urls = [source + path],
            sha256 = digest,
        )
    frbny_inputs(
        name = "frbny_dev_sources",
        inventory = Label("//qualification/julia:frbny-source.tsv"),
    )
    for engine in ("beforeit", "abcredit", "macro", "frbny", "calibrate"):
        profile(
            name = "julia_" + engine,
            lock = Label("//qualification/julia:" + engine + ".lock.json"),
        )
    profile(
        name = "julia_eu25",
        lock = Label("//qualification/abm:eu25.json"),
    )
    return _ctx.extension_metadata(reproducible = True)

julia = module_extension(implementation = _julia)
