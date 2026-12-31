"""Offline qualification of four narrowly reviewed numerical excerpts."""

import sys
import tempfile
from hashlib import sha256
from importlib import import_module
from importlib.util import find_spec
from pathlib import Path
from typing import Protocol, runtime_checkable
from unittest.mock import patch

import numpy as np
from galadril_plugins.economics import dsge, dynare
from galadril_plugins.economics.dynare import guest
from numpy.typing import NDArray

type Array = NDArray[np.float64]
_KERNEL = "c7fec092ef4fa1925a0a241325cec9fae51c9ac6e227f43b685e2956e1fdec0c"
_MODEL = "cd2790c33f253d6b8e6205423935642bf9b103a9217bfa261eb75b55be5de9c8"
_OUTPUTS = (
    "c6b0dc74d7b26390c089794d6d49e09a1527dc0a3d688e95cd38f959f2ed2fa8",
    "b66f61f2fa81c98ee3213e86bc5b1d67927332d416896285f0e256c473dfcae8",
    "665d24177d96713397a2d7298666f633fd42581e9c63700f584f451acd756fa2",
)


class _Klein(Protocol):
    F: Array
    P: Array
    Q: Array | None


@runtime_checkable
class _Solvers(Protocol):
    BlanchardKahnError: type[RuntimeError]

    def klein(
        self, a: Array, b: Array, n: int, c: Array | None = None, /
    ) -> _Klein: ...
    def solve_ti(
        self, a: Array, b: Array, c: Array, t: int, tolerance: float, /
    ) -> tuple[Array, None]: ...
    def qzordered(self, a: Array, b: Array, /) -> list[Array]: ...
    def find_lk(
        self, b: Array, c: Array, floor: float, state: Array, /
    ) -> tuple[int, int, int]: ...


def verify(payload: bytes) -> None:
    """Reject substitutions before importing the generated private test module."""
    if len(payload) != 21162 or sha256(payload).hexdigest() != _KERNEL:
        raise ValueError("unapproved numerical kernel")


def _load() -> _Solvers:
    spec = find_spec("verified_alternatives")
    if spec is None or spec.origin is None:
        raise ValueError("missing reviewed kernels")
    with Path(spec.origin).open("rb") as stream:
        verify(stream.read(21163))
    module = import_module("verified_alternatives")
    if not isinstance(module, _Solvers):
        raise ValueError("incomplete reviewed kernels")
    return module


def maximum(actual: Array, expected: Array) -> float:
    """Return max absolute error after rejecting broadcasting and nonfinite values."""
    if actual.shape != expected.shape or not actual.size:
        raise ValueError("invalid result shape")
    errors: Array = np.asarray(np.abs(actual - expected), dtype=np.float64)
    result: float = errors.item(errors.argmax())
    if not result < 1e-8:
        raise ValueError(f"excessive error {result}")
    return result


def _demand(solvers: _Solvers, cost: float) -> None:
    a = np.diag([1.0, 0.6])
    b = np.array([[0.8, 0.0], [-1.0, 1.0 + cost]])
    exogenous = np.array([[0.01], [0.0]])
    solution = solvers.klein(a, b, 1, exogenous)
    if solution.Q is None:
        raise ValueError("missing Klein shock loading")
    _, _, _, vectors, _ = solvers.qzordered(a, b)
    dolo = vectors.item(1, 0) / vectors.item(0, 0)
    lag = ((-0.8, 0.0), (0.0, 0.0))
    now = ((1.0, 0.0), (-1.0, 1.0 + cost))
    lead = ((0.0, 0.0), (0.0, -0.6))
    system = dsge.solve(lag, now, lead, ((-0.01,), (0.0,)))
    transition, _ = solvers.solve_ti(
        np.asarray(lead), np.asarray(now), np.asarray(lag), 4096, 1e-13
    )
    maximum(transition, np.asarray(system.transition))
    horizon = np.arange(20)
    expected = 0.01 * 0.8**horizon / (1 + cost - 0.48)
    policy = system.impact[1][0] * system.transition[0][0] ** horizon
    klein = (
        solution.F.item(0) * solution.Q.item(0) * solution.P.item(0) ** horizon
    )
    dyno = 0.01 * transition.item(1, 0) * 0.8 ** (horizon - 1)
    errors = [
        maximum(
            np.asarray(path, dtype=np.float64),
            np.asarray(expected, dtype=np.float64),
        )
        for path in (policy, klein, dyno, 0.01 * dolo * 0.8**horizon)
    ]
    print(
        "demand cost, max errors plugin, Klein, time iteration, Dolo",
        cost,
        errors,
    )


def _negative_checks(solvers: _Solvers) -> None:
    try:
        solvers.klein(np.eye(2), np.diag([1.0, 2.0]), 1)
    except solvers.BlanchardKahnError:
        pass
    else:
        raise ValueError("unexpected Klein unit-root admission")
    rotation = np.array([[0.0, -0.8], [0.8, 0.0]])
    reported = solvers.qzordered(rotation, np.eye(2))[-1]
    print("Dolo rotation moduli, expected 0.8 twice", reported)


def _constraint(solvers: _Solvers) -> None:
    # Each candidate (delay, duration) tests five shadow-rate inequalities.
    matrices = np.empty((5, 4, 9, 1))
    terms = np.ones((5, 4, 9))
    for delay in range(4):
        for duration in range(9):
            end = delay + duration
            for row, t in enumerate((0, delay - 1, delay, end - 1, end)):
                matrices[row, delay, duration, 0] = 0.8**t
    for shock in (0.5, -0.4, -1.05, -1.9, -4.0, -10.0):
        delay, duration, flag = solvers.find_lk(
            matrices, terms, 0.0, np.array([shock])
        )
        expected = next(t for t in range(100) if 1 + shock * 0.8**t > 0)
        if expected > 8:
            if flag != 2:
                raise ValueError("missing PyDSGE horizon rejection")
        elif (delay, duration, flag) != (0, expected, 0):
            raise ValueError("incorrect PyDSGE spell")
        print(
            "shadow shock, exact duration, duration, status",
            shock,
            expected,
            duration,
            flag,
        )


def _workspace(*, dir: str) -> tempfile.TemporaryDirectory[str]:
    if dir != "/work":
        raise ValueError("unexpected preprocessor mount")
    return tempfile.TemporaryDirectory()


def _capture(binary: Path, source: Path) -> dynare.Policy:
    data = source.read_bytes()
    if sha256(data).hexdigest() != _MODEL:
        raise ValueError("unexpected SW input")
    with (
        patch.object(guest, "_BINARY", binary.resolve(strict=True)),
        patch.object(guest, "TemporaryDirectory", _workspace),
    ):
        evidence = guest.preprocess(dynare.Acquisition.capture(data))
    if evidence.pins[2:] != _OUTPUTS:
        raise ValueError("unexpected Dynare derivatives")
    model = dynare.import_model(evidence, sw2007_initial=True)
    if len(model.variables) != 40 or len(model.shocks) != 7:
        raise ValueError("unexpected SW dimensions")
    return dynare.solve(model)


def _sw(policy: dynare.Policy, solvers: _Solvers) -> None:
    model = policy.model

    def block(names: tuple[str, ...], shift: int) -> Array:
        return np.array(
            [
                [dict(terms).get((key, shift), 0.0) for key in names]
                for _, terms in model.rows
            ],
            dtype=np.float64,
        )

    lag, now, lead = (block(model.variables, t) for t in (-1, 0, 1))
    surprises = block(model.shocks, 0)
    identity = np.eye(len(model.variables))
    zero = np.zeros_like(identity)
    a = np.block([[identity, zero], [zero, lead]])
    b = np.block([[zero, identity], [-lag, -now]])
    solution = solvers.klein(a, b, len(model.variables))
    maximum(solution.P, solution.F)
    iterative, _ = solvers.solve_ti(lead, now, lag, 4096, 1e-13)
    for name, p in (("Klein", solution.F), ("dyno", iterative)):
        transition_error = maximum(p, np.asarray(policy.transition))
        if not np.max(np.abs(np.linalg.eigvals(p))) < 1.0:
            raise ValueError(f"{name} produced a nonstationary transition")
        impact = np.linalg.solve(now + lead @ p, -surprises)
        impact_error = maximum(impact, np.asarray(policy.impact))
        irf_error = 0.0
        for j, shock in enumerate(model.shocks):
            state = impact[:, j] * model.deviations[j]
            for target in policy.irf(shock, 8):
                irf_error = max(irf_error, maximum(state, np.asarray(target)))
                state = p @ state
        print(
            name,
            "SW07 transition, impact and IRF errors",
            transition_error,
            impact_error,
            irf_error,
        )


def main() -> None:
    """Run fixed synthetic checks and the digest-bound official Dynare input."""
    solvers = _load()
    for cost in (0.0, 0.25):
        _demand(solvers, cost)
    _negative_checks(solvers)
    _constraint(solvers)
    _sw(_capture(Path(sys.argv[1]), Path(sys.argv[2])), solvers)


if __name__ == "__main__":
    main()
