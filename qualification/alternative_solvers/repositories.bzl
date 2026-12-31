"""Pinned numerical excerpts only, without package installers or examples."""

_DOLO = "EconForge/dolo/d782336b92e510d2b025878159f852e08f3c96a5/"
_DSGELAB = "GustavoHM/dsgelab/eefaf9e4e94d070bc05642526f0f8987389787fd/"
_DYNO = "EconForge/dyno.py/a089b0e9e8c01d1976d1a5b43d28f49e5f44fd1c/"
_PYDSGE = "gboehl/pydsge/eae6d6d977e890ace13058961f731251b3376484/"

def _sources(ctx):
    blocks = []
    for name, repo, path, digest, license_sha, spans in [
        ("dsgelab", _DSGELAB, "src/dsgelab/klein.py", "7384da3d9f1dff96a383ab4164cec5d6acc7a9c596b9c47ebcb3c92964cef5a1", "e7e60092bcd54742e8f8c3a609d803315ed211d3a8ca5a41355786454d2acfe1", [(1, 183), (209, 277)]),
        ("dyno", _DYNO, "src/dyno/solver.py", "1fc0277362fbf18528628ba6cf779ff372865831c6f7cd5d2e77ccf051d0ecfc", "304afcd86549ccb37d1af3e768601fcba3af3cab3f8b695f69f9d25dcb9a6619", [(5, 5), (253, 311)]),
        ("dolo", _DOLO, "dolo/numeric/extern/qz.py", "6dda5a895607937e1322ee9e779d3258cdd301a7ccd8b20977c4bdae1dce8ad4", "4ed98c5ec9ec0785f8b14c2a9af9bb4e7f8f5f5191ba6a071d9acdc919331393", [(3, 5), (8, 20)]),
        ("pydsge", _PYDSGE, "pydsge/engine.py", "8b096010ddff4b3ae20a7e30e5e9d24dca04db8be8d201171fda502a19c81a50", "d10a4474f99f4b46ec471160d1cc3a34f51231b4dfe31d44a72ace4cb22656c8", [(268, 308), (312, 330), (334, 336)]),
    ]:
        root = "https://raw.githubusercontent.com/" + repo
        ctx.download(url = root + path, output = name + ".source", sha256 = digest)
        ctx.download(url = root + "LICENSE", output = name + ".license", sha256 = license_sha)
        blocks.append("# " + repo + path)
        blocks.extend(["# " + line for line in ctx.read(name + ".license").split("\n")])
        lines = ctx.read(name + ".source").split("\n")
        for start, end in spans:
            blocks.append("\n".join(lines[start - 1:end]))
    ctx.file("reviewed_dsge_kernels.py", "\n".join(blocks) + "\n", executable = False)
    ctx.file("BUILD.bazel", 'exports_files(["reviewed_dsge_kernels.py"])\n')

_reviewed = repository_rule(implementation = _sources)

def _alternatives(ctx):
    _reviewed(name = "reviewed_alternatives")
    return ctx.extension_metadata(reproducible = True)

alternatives = module_extension(implementation = _alternatives)
