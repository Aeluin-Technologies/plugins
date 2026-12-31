"""Shared bilingual release labels."""

from galadril_plugin_sdk.frontend import StudyText


def pair(en: str, fr: str) -> StudyText:
    """Keep translated claims together for review."""
    return StudyText(en=en, fr=fr)


def literal(value: str) -> StudyText:
    """Retain a technical identifier or formula across locales."""
    return pair(value, value)


FR = literal("France")
EA = pair("Euro area · EA21", "Zone euro · EA21")
GDP = pair(
    "Real GDP growth, % quarter on quarter",
    "Croissance du PIB réel, % sur un trimestre",
)
QUARTERS = tuple(f"Q{i}" for i in range(1, 13))
