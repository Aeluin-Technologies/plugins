"""Activate the offline image through the normal isolated proposal entrypoint."""

import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, JsonValue, TypeAdapter
from test_inventory import Index, inspect_image
from test_proposal_image import (
    check_economics_imports,
    check_loaded,
    run_checked,
    run_economics,
    verify_layout,
)

_OBJECT = TypeAdapter(dict[str, JsonValue])


class _Reply(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: Literal[1]
    id: int
    outcome: dict[str, JsonValue]


def invocation(digest: str) -> tuple[tuple[str, ...], str]:
    """Exercise a wrong binding and an approved numerical calculation."""
    binding = {
        "capability_id": "economics.monetary",
        "capability_version": "0.1.0",
        "publication_sha256": "a" * 64,
        "artifact_sha256": digest,
    }
    arguments = ["--profile", "qualification", "--entrypoint", "monetary"]
    for key, value in binding.items():
        arguments.extend(("--" + key.replace("_", "-"), value))
    resources: dict[str, JsonValue] = {
        "cpu_millis": 500,
        "memory_bytes": 268435456,
        "gpu_millis": 0,
        "vram_bytes": 0,
    }
    operations: list[dict[str, JsonValue]] = [
        {"type": "start", "profile": "qualification", "resources": resources},
        {"type": "load", "model": "no-model"},
    ]
    for pin in ("0" * 64, digest):
        operations.append(
            {
                "type": "execute",
                "entrypoint": "monetary",
                "input": {
                    "plugin_binding": {**binding, "artifact_sha256": pin},
                    "parameters": {},
                    "data": {"model": "sw03", "shock_bp": 25, "quarters": 8},
                },
            }
        )
    operations.append({"type": "destroy"})
    frames = "".join(
        json.dumps(
            {"version": 1, "id": i, "operation": {"worker": "probe", **op}}
        )
        + "\n"
        for i, op in enumerate(operations, 1)
    )
    return tuple(arguments), frames


def check_response(raw: str) -> None:
    """Require a refusal, a numerical projection and a clean drain."""
    replies = [_Reply.model_validate_json(line) for line in raw.splitlines()]
    assert [reply.id for reply in replies] == [1, 2, 3, 4, 5]
    start, load, denied, result, destroy = (reply.outcome for reply in replies)
    assert start == load == destroy == {"type": "ack"}
    assert denied == {"type": "error", "code": "invalid_request"}
    assert result["type"] == "result", result.get("code")
    completed = _OBJECT.validate_python(result["output"])
    assert completed["type"] == "completed"
    payload = _OBJECT.validate_python(completed["output"])
    proposal = _OBJECT.validate_python(payload["proposal"])
    assert proposal["model"] == "sw03" and proposal["shock_bp"] == 25
    gaps = TypeAdapter(list[float]).validate_python(
        proposal["output_gap_pct"], strict=True
    )
    assert len(gaps) == 8 and abs(gaps[0] + 0.14844173334) < 1e-7


def qualify(root: Path) -> None:
    """Check all layers before import and execute the exact loaded config ID."""
    layout = root / "economics_proposal_linux"
    inspect_image(layout, "economics", "proposal", "amd64")
    (descriptor,) = Index.model_validate_json(
        (layout / "index.json").read_bytes()
    ).manifests
    verified, config = verify_layout(layout, descriptor.digest)
    run_checked(
        "/bin/bash", str(root / "load_economics_proposal.sh"), timeout=120
    )
    check_loaded(verified, config, "local/economics_proposal:qualification")
    check_economics_imports(verified)
    arguments, frames = invocation(verified.manifest.removeprefix("sha256:"))
    check_response(run_economics(verified, arguments, frames))


if __name__ == "__main__":
    qualify(Path(os.environ["TEST_SRCDIR"]) / os.environ["TEST_WORKSPACE"])
