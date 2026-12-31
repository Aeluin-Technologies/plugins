"""Plan changes across public distribution dependencies and enforce CRAP."""

from collections.abc import Iterable
from pathlib import PurePosixPath

from check import Finding

DEPENDENCIES = {
    "law": frozenset[str](),
    "contentieux_administratif": frozenset({"law"}),
    "contentieux_judiciaire": frozenset({"law"}),
    "utils": frozenset[str](),
    "economics": frozenset[str](),
}


def affected(changes: Iterable[str]) -> set[str]:
    """Include reverse dependencies first, then all required providers."""
    selected: set[str] = set()
    for change in changes:
        path = PurePosixPath(change)
        match path.parts:
            case ("plugins", name, *_) if name in DEPENDENCIES:
                selected.add(name)
            case _:
                return set(DEPENDENCIES)
    if not selected:
        return set(DEPENDENCIES)
    while True:
        consumers = {
            plugin for plugin, deps in DEPENDENCIES.items() if deps & selected
        }
        if consumers <= selected:
            break
        selected.update(consumers)
    pending = list(selected)
    while pending:
        for dependency in DEPENDENCIES[pending.pop()] - selected:
            selected.add(dependency)
            pending.append(dependency)
    return selected


def blockers(findings: Iterable[Finding]) -> list[Finding]:
    """Reject missing executable measurements and scores strictly above 30."""
    return [finding for finding in findings if finding.rule != "crap-target"]


def plan(base: str | None) -> list[str]:
    """Fail closed for unregistered distributions and diff both sides of renames."""
    from pathlib import Path
    from subprocess import check_output

    projects = {p.parent.name for p in Path("plugins").glob("*/pyproject.toml")}
    if projects != DEPENDENCIES.keys():
        raise ValueError(
            f"Unregistered or missing distribution: {projects ^ DEPENDENCIES.keys()}"
        )
    if not base:
        return sorted(projects)
    if len(base) != 40 or not set(base) <= set("0123456789abcdef"):
        raise ValueError("Invalid change base")
    changes = check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", base, "HEAD", "--"]
    )
    return sorted(affected(changes.decode("utf-8").rstrip("\0").split("\0")))


if __name__ == "__main__":
    import os

    print(" ".join(plan(os.environ.get("BASE_SHA"))))
