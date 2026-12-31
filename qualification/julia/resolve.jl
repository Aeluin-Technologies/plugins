"""Resolve a single registered reference without installing or evaluating its code."""
function resolve(name, uuid, version)
    project = mktempdir()
    write(joinpath(project, "Project.toml"),
          "[deps]\n$name = \"$uuid\"\n[compat]\n$name = \"=$version\"\n")
    select_dependencies(name, project)
end

"""Read only the exact runtime requirements of a separate upstream checkout."""
function source_project(path, expected)
    metadata = TOML.parsefile(path)
    metadata["uuid"] == "6cf23378-2c47-544c-b0c3-6efefe57ca11" || error("incorrect project")
    project = mktempdir()
    open(joinpath(project, "Project.toml"), "w") do out
        TOML.print(out, Dict(key => metadata[key] for key in ("deps", "compat")))
    end
    selected = select_dependencies("DSGE-c09dfe88", project)
    selected == readlines(expected) || error("FRBNY source resolution drift")
end

"""Emit selected external package identities without downloading any source."""
function select_dependencies(name, project)
    Pkg.activate(project)
    ctx = Pkg.Types.Context()
    # Internal API of the pinned 1.10.14 toolchain. Stop before download_source.
    packages, _ = Pkg.Operations.targeted_resolve(
        ctx.env, ctx.registries, Pkg.Types.PackageSpec[], Pkg.PRESERVE_NONE, VERSION)
    selected = String[]
    for package in sort(packages; by=p -> p.name)
        isnothing(package.tree_hash) && continue
        row = join((name, package.name, package.uuid, package.version, package.tree_hash), '\t')
        push!(selected, row)
        println(row)
    end
    return selected
end

using Pkg, TOML
# Pkg.offline(true) limits the solver to installed trees. Only consult the local registry.
Pkg.offline(false)
if ARGS == ["dsge"]
    resolve("DSGE", "6cf23378-2c47-544c-b0c3-6efefe57ca11", "1.3.0")
elseif length(ARGS) == 3 && first(ARGS) == "frbny"
    source_project(ARGS[2], ARGS[3])
elseif length(ARGS) == 2 && first(ARGS) == "calibrate"
    # CalibrateBeforeIT at 66a442a01763d4b1a860d85441df26e1270ff972.
    # Run only core imports, without developer, test or plotting packages.
    project = mktempdir()
    write(joinpath(project, "Project.toml"), """
    [deps]
    BeforeIT = "ca9fcad7-41d0-4f76-b1e5-366c28bce52e"
    CSV = "336ed68f-0bac-5ca0-87d4-7b16caf5d00b"
    DataFrames = "a93c6f00-e57d-5684-b7b6-d8193f3e46c0"
    DuckDB = "d2f5444f-75bc-4fdf-ac35-56f514c445e1"
    DuckDB_jll = "2cbbab25-fc8b-58cf-88d4-687a02676033"
    Interpolations = "a98d9a8b-a2ab-59e6-89dd-64a1c18fca59"
    JLD2 = "033835bb-8acc-5ee8-8aae-3f567f8a3819"
    QuackIO = "7b8617ff-c43a-4c37-a28b-ad5a1791f8ae"
    StatsBase = "2913bbd2-ae8a-5f71-8c99-4fb6c76f3a91"
    Tables = "bd369af6-aec1-5ad0-b16a-f7cc5008161c"
    [compat]
    BeforeIT = "=0.6.0"
    CSV = ">= 0.10.15"
    DataFrames = "1.7.0"
    DuckDB = "1.3.0"
    DuckDB_jll = "1.3.0"
    Interpolations = "0.16.1"
    JLD2 = "0"
    QuackIO = "0.1.5"
    StatsBase = "0.34.5"
    Tables = "1.12.0"
    """)
    selected = select_dependencies("CalibrateBeforeIT", project)
    selected == readlines(ARGS[2]) || error("CalibrateBeforeIT resolution drift")
elseif isempty(ARGS)
    resolve("BeforeIT", "ca9fcad7-41d0-4f76-b1e5-366c28bce52e", "0.6.0")
    resolve("ABCredit", "91b5283e-3ff1-4617-8122-130c88cb8aba", "0.1.3")
    resolve("MacroModelling", "687ffad2-3618-405e-ac50-e0f7b9c75e44", "0.3.1")
else
    error("unrecognized resolution profile")
end
