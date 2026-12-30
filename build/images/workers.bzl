"""Ship each worker with its own immutable image and inventory tests."""

load("@bazel_lib//lib:transitions.bzl", "platform_transition_filegroup")
load("@rules_oci//oci:defs.bzl", "oci_image", "oci_image_index", "oci_push")
load("@rules_python//python:defs.bzl", "py_test")
load("//:build/images/layer.bzl", "worker_layer")

_ADMIN = "contentieux_administratif"
_PIP = ["croniter", "jsonschema", "opentelemetry_api", "pydantic", "pyyaml", "structlog"]
_TELEMETRY = ["opentelemetry_exporter_otlp_proto_grpc", "opentelemetry_sdk", "httpx", "cryptography"]
_PACKAGES = ["galadril_plugin_sdk", "galadril_plugin_runtime", "galadril_pipeline"]
_PROPOSAL = {
    _ADMIN: ["litigation/__init__.py", "litigation/dossier.py", "litigation/evidence.py", "pipelines/evidence.py"],
    "law": ["pipelines/cases.py"],
    "utils": ["pipelines/proposals.py"],
}

def _sources(plugin, profile):
    files = []
    for package in ([plugin, "law"] if plugin == _ADMIN else [plugin]):
        prefix = "plugins/{}/src/galadril_plugins/{}/".format(package, package)
        if profile == "proposal":
            paths = ["plugin.json", "__init__.py"]
            if package == plugin:
                paths.extend(["pipelines/__init__.py"] + _PROPOSAL[plugin])
            files.extend([prefix + path for path in paths])
        else:
            files.extend(native.glob([prefix + "**/*"], exclude = ["**/__pycache__/**", "**/*.pyc"]))
    return files

def _package(package):
    matches = native.glob(["sdk/" + package + "-*.whl"], allow_empty = False)
    if len(matches) != 1:
        fail("Expected one SDK wheel for " + package)
    return matches[0]

def worker(name, plugin, profile, repository):
    """Select the smallest SDK, locked dependencies and plugin sources for a role."""
    packages = list(_PACKAGES)
    pip = list(_PIP)
    if profile == "proposal":
        packages.append("galadril_proposal_worker")
    else:
        pip.extend(_TELEMETRY + ["uvicorn"])
        packages.append("galadril_plugin_clients")
        if profile == "service":
            pip.extend(["dnspython", "fastapi", "markdown_it_py"])
        elif profile == "mcp":
            packages.extend(["galadril_mcp_core", "galadril_mcp_service"])
            pip.extend(["httpx2", "mcp", "pyjwt", "starlette", "pydantic_ai_slim"])

    worker_layer(
        name = name + "_layer",
        deps = ["@pip//" + package for package in pip],
        profile = profile,
        srcs = _sources(plugin, profile),
        wheels = [_package(package) for package in packages],
    )
    oci_image(
        name = name + "_linux",
        base = "@glibc_dynamic",
        labels = {"org.opencontainers.image.source": "https://github.com/Aeluin-Technologies/plugins"},
        entrypoint = ["/app"],
        tars = [":" + name + "_layer"],
        user = "1000:1000" if profile == "service" else "65532:65532",
    )
    images = []
    for arch in ["amd64", "arm64"]:
        target = name + "_" + arch
        platform_transition_filegroup(
            name = target,
            srcs = [":" + name + "_linux"],
            target_platform = "//:linux_" + arch,
        )
        images.append(":" + target)
        py_test(
            name = target + "_inventory_test",
            srcs = ["build/images/test_inventory.py"],
            main = "build/images/test_inventory.py",
            args = ["$(location :" + target + ")", plugin, profile, arch],
            data = [":" + target],
            deps = ["@pip//pydantic"],
        )
    oci_image_index(name = name + "_images", images = images)
    oci_push(
        name = "push_" + name,
        image = ":" + name + "_images",
        repository = "ghcr.io/aeluin-technologies/" + repository,
    )
