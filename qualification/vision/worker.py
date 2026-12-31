"""One trusted offline proposal process per invocation, never an activation service."""

import asyncio
import json
import sys
from dataclasses import dataclass
from enum import Enum, auto
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from galadril_execution_adapter.qualification import QualificationSession, Scope
from galadril_execution_adapter.wire import Resources
from galadril_plugins.economics import handlers
from galadril_proposal_worker import ProposalBinding
from pydantic import BaseModel, JsonValue

ARTIFACT = "994a1ac0d426e17f3099ae9b9dc6bf915e13cd0e0d6720cd992d0af60036b216"
_MANIFEST = "891538c4fc055c60b493d39ac818890af8cb20c653cc0a7839e99b36a9e9f516"


def digest(data: bytes) -> str:
    """Commit to the exact input or canonical result bytes."""
    return sha256(data).hexdigest()


def _installed() -> bool:
    root = Path(handlers.__file__).parent
    records = {
        str(path.relative_to(root)): digest(path.read_bytes())
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }
    return (
        digest(json.dumps(records, sort_keys=True).encode()) == ARTIFACT
        and records.get("plugin.json") == _MANIFEST
    )


@dataclass(frozen=True)
class Receipt:
    """Private replay identifiers. They grant no rights."""

    capability: str
    input_sha256: str
    result_sha256: str


class Decision(Enum):
    """Test decisions made by the host at the two independent boundaries."""

    ALLOW = auto()
    REVOKE_BEFORE_EXECUTION = auto()
    WITHHOLD = auto()


@dataclass
class _Authority:
    reservation: Scope
    payload: bytes
    process: asyncio.subprocess.Process
    schema: type[BaseModel]
    decision: Decision
    admissions: int = 0
    releases: int = 0

    async def admit(self, scope: Scope, data: bytes) -> bool:
        """Simulate a revoked grant on the second authorization."""
        self.admissions += 1
        if (
            self.admissions == 2
            and self.decision == Decision.REVOKE_BEFORE_EXECUTION
        ):
            return False
        return (
            scope == self.reservation
            and data == self.payload
            and await asyncio.to_thread(_installed)
        )

    async def release(self, scope: Scope, proposal: bytes) -> bool:
        """Allow validated results only after physical exit and a fresh decision."""
        self.releases += 1
        self.schema.model_validate_json(proposal)
        return (
            scope == self.reservation
            and await self.process.wait() == 0
            and await asyncio.to_thread(_installed)
            and self.decision == Decision.ALLOW
        )


class Supervisor:
    """Retain aggregate receipts only after successful release."""

    def __init__(self) -> None:
        self.receipts: list[Receipt] = []
        self.decisions: list[tuple[int, int]] = []

    async def invoke[T: BaseModel](
        self,
        name: str,
        data: dict[str, JsonValue],
        schema: type[T],
        decision: Decision = Decision.ALLOW,
    ) -> T:
        """Run an installed factory and reap its one-use process on every exit path."""
        if not await asyncio.to_thread(_installed):
            raise ValueError("Unreviewed installation")
        payload = json.dumps(data, allow_nan=False).encode()
        binding = ProposalBinding(
            capability_id=f"economics.{name}",
            capability_version="0.1.0",
            publication_sha256=_MANIFEST,
            artifact_sha256=ARTIFACT,
        )
        scope = Scope(
            generation=str(uuid4()),
            tenant="test_a",
            profile="economics-check",
            entrypoint=name,
            binding=binding,
            resources=Resources(
                cpu_millis=1000,
                memory_bytes=1073741824,
                gpu_millis=0,
                vram_bytes=0,
            ),
            input_sha256=digest(payload),
            deadline=asyncio.get_running_loop().time() + 45,
        )
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-I",
            "-B",
            "-m",
            "galadril_proposal_worker",
            "--profile",
            scope.profile,
            "--entrypoint",
            name,
            "--capability-id",
            binding.capability_id,
            "--capability-version",
            binding.capability_version,
            "--publication-sha256",
            binding.publication_sha256,
            "--artifact-sha256",
            binding.artifact_sha256,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            env={
                "GALADRIL_PLUGIN_ALLOWLIST": "economics",
                "OPENBLAS_NUM_THREADS": "1",
            },
            limit=1024**2,
        )
        authority = _Authority(scope, payload, process, schema, decision)
        try:
            if process.stdin is None or process.stdout is None:
                raise RuntimeError("Unprovisioned worker")
            result = await QualificationSession(
                scope, process.stdout, process.stdin, authority
            ).invoke(payload)
            body = json.dumps(result, sort_keys=True, allow_nan=False).encode()
            validated = schema.model_validate_json(body)
            self.receipts.append(
                Receipt(binding.capability_id, scope.input_sha256, digest(body))
            )
            return validated
        finally:
            self.decisions.append((authority.admissions, authority.releases))
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                await process.wait()
