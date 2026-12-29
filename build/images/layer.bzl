"""Build a closed Linux runtime using the selected target Python toolchain."""

def _layer_impl(ctx):
    runtime = ctx.toolchains["@rules_python//python:toolchain_type"].py3_runtime
    files = []
    entries = []
    for src in runtime.files.to_list():
        path = src.short_path.split("/", 2)[-1]
        if path == "bin/python3.13" or (path.startswith("lib/") and "/site-packages/" not in path and "/ensurepip/" not in path):
            files.append(src)
            entries.append("usr/" + path + "\t" + src.path)
    dependencies = depset(transitive = [
        dep[DefaultInfo].default_runfiles.files
        for dep in ctx.attr.deps
    ])
    for src in dependencies.to_list():
        path = src.short_path.partition("/site-packages/")[-1]
        if path:
            files.append(src)
            entries.append("site-packages/" + path + "\t" + src.path)
    for src in ctx.files.srcs:
        if "/src/galadril_plugins/" not in src.short_path:
            fail("Invalid distribution path " + src.short_path)
        files.append(src)
        entries.append("site-packages/" + src.short_path.partition("/src/")[-1] + "\t" + src.path)
    for whl in ctx.files.wheels:
        files.append(whl)
        entries.append("wheel/" + whl.basename + "\t" + whl.path)
    manifest = ctx.actions.declare_file(ctx.label.name + ".tsv")
    layer = ctx.actions.declare_file(ctx.label.name + ".tar")
    ctx.actions.write(manifest, "\n".join(entries))
    ctx.actions.run(
        executable = ctx.executable._pack,
        arguments = [ctx.attr.profile, manifest.path, layer.path],
        inputs = files + [manifest],
        outputs = [layer],
        mnemonic = "PackPythonWorker",
    )
    return [DefaultInfo(files = depset([layer]))]

worker_layer = rule(
    implementation = _layer_impl,
    attrs = {
        "_pack": attr.label(default = "//:pack_layer", executable = True, cfg = "exec"),
        "deps": attr.label_list(),
        "profile": attr.string(mandatory = True, values = ["proposal", "service", "mcp"]),
        "srcs": attr.label_list(allow_files = True),
        "wheels": attr.label_list(allow_files = [".whl"]),
    },
    toolchains = ["@rules_python//python:toolchain_type"],
)
