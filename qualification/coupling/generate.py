"""Generate the exact GOL input from controlled model and history bytes."""

import json
from hashlib import file_digest, sha256
from pathlib import Path

from galadril_plugins.economics.networks import demography, fiscal

BASE = Path(__file__).parent


_RUNTIME = "6fd79bad660a4e34205da931bdd3afc6d86613a8189b76acecb26e6f06a67386"


def verify_runtime(archive: Path) -> None:
    """Check the GOL runtime pin before expanding even an operator-provided archive."""
    with archive.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != _RUNTIME:
            raise ValueError("Unreviewed runtime archive")


def digest(path: Path) -> str:
    """Bind the contents, independent of the runfiles path."""
    return sha256(path.read_bytes()).hexdigest()


def recipe() -> bytes:
    """Two engines can read past debt. Only the treasury writes it."""
    debt = {"ref": "economics.debt", "shift": -1}
    gap = [
        {"value": 0.55},
        {"ref": "pensions.required"},
        {"value": 0.27},
        {"ref": "pensions.feedback"},
        debt,
        {"value": 1.126},
        {"op": "sub"},
        {"op": "mul"},
        {"op": "add"},
        {"op": "sub"},
        {"op": "mul"},
    ]
    rollover = [
        debt,
        {"value": 1.0},
        {"ref": "economics.interest"},
        {"op": "add"},
        {"op": "mul"},
        {"value": 1.0},
        {"ref": "economics.growth"},
        {"op": "add"},
        {"op": "div"},
        {"value": 0.005},
        {"ref": "pensions.gap"},
        {"op": "sub"},
        {"op": "sub"},
    ]
    symbols = [
        {
            "id": name,
            "role": role,
            "external": role != "endogenous",
            "unit": "scalar",
            "frequency": "annual",
        }
        for name, role in (
            ("economics.debt", "endogenous"),
            ("economics.interest", "exogenous"),
            ("economics.growth", "exogenous"),
            ("pensions.gap", "endogenous"),
            ("pensions.required", "exogenous"),
            ("pensions.feedback", "parameter"),
        )
    ]
    payload = {
        "format": "gol.science.v1",
        "plugins": [
            {
                "id": "economics",
                "version": "0.1.0",
                "sha256": digest(Path(fiscal.__file__)),
            },
            {
                "id": "pensions",
                "version": "0.1.0",
                "sha256": digest(BASE / "pension.jl"),
            },
        ],
        "native": [
            digest(Path(demography.__file__)),
            digest(BASE / "PROTOCOL.md"),
            _RUNTIME,
        ],
        "history": digest(BASE / "opening.json"),
        "assumptions": [
            "Annual FR ratios to nominal GDP or payroll. Debt is observed at previous year end."
        ],
        "losses": [
            "No behavioral response to levies. No vintage or legal simulation."
        ],
        "restrictions": ["Private offline qualification only, no publication."],
        "diagnostics": ["Verify the nominal stock and flow ledger each year."],
        "symbols": symbols,
        "actions": [
            {
                "id": "economics.rollover",
                "kind": "simulation",
                "equations": [
                    {
                        "output": "economics.debt",
                        "relation": "transition",
                        "expression": rollover,
                    }
                ],
            },
            {
                "id": "pensions.fund",
                "kind": "simulation",
                "equations": [
                    {
                        "output": "pensions.gap",
                        "relation": "identity",
                        "expression": gap,
                    }
                ],
            },
        ],
    }
    return (
        json.dumps(payload, separators=(",", ":"), sort_keys=True) + "\n"
    ).encode()


if __name__ == "__main__":
    print(recipe().decode(), end="")
