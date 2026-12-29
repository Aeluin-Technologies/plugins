"""Language inventory and findings for distribution sources."""

from dataclasses import dataclass

LANGUAGES = {".py": "python", ".rs": "rust", ".ts": "typescript"}


@dataclass(frozen=True, slots=True)
class Finding:
    """Identify a failing rule at a stable source location."""

    path: str
    line: int
    rule: str
    detail: str


def script_sources(path: str, source: str) -> list[str]:
    """Distribution sources are standalone compilation units."""
    return [source]
