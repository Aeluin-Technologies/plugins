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
elseif isempty(ARGS)
    resolve("BeforeIT", "ca9fcad7-41d0-4f76-b1e5-366c28bce52e", "0.6.0")
    resolve("ABCredit", "91b5283e-3ff1-4617-8122-130c88cb8aba", "0.1.3")
    resolve("MacroModelling", "687ffad2-3618-405e-ac50-e0f7b9c75e44", "0.3.1")
else
    error("unrecognized resolution profile")
end
