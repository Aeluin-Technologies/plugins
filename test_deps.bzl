"""Define the distribution inventory required by each host qualification."""

_ALL = [":law", ":contentieux_administratif", ":contentieux_judiciaire", ":utils", ":economics"]

def distribution_deps(source):
    """Include cross-plugin resources only where a test exercises them."""
    name = source.split("/")[-1][:-3]
    if name.startswith("test_economics_"):
        return [":economics"]
    if name in ["test_utils_deployment", "test_mcp_deployment"]:
        return ["@pip//pyyaml", ":utils" if name == "test_utils_deployment" else ":contentieux_administratif"]
    if name in ["test_law_mcp", "test_workspace", "test_multi_provider"]:
        return [":mcp_test_host", ":contentieux_administratif"]
    if name in ["test_law_generation", "test_inventory", "test_ontologies", "test_release_review", "test_public_boundary", "test_wire_schema"]:
        return _ALL
    if name == "test_utils_packaging":
        return [":utils", ":law"]
    if name.startswith("test_utils_"):
        return [":utils"]
    if name in ["test_judicial_contexts", "test_law_activation"]:
        return [":contentieux_judiciaire"]
    if name == "test_law_foundation":
        return [":law"]
    if name in ["test_connector_contract", "test_host_lifecycle"]:
        return []
    return [":contentieux_administratif"]
