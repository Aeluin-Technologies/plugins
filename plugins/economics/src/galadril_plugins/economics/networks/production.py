"""Open Leontief model at fixed basic prices and input proportions."""

from dataclasses import dataclass
from math import fsum, isfinite

type Vector = tuple[float, ...]


def _check(values: Vector, size: int) -> None:
    if (
        type(values) is not tuple
        or len(values) != size
        or any(
            type(x) not in (int, float) or not isfinite(x) or abs(x) > 1e15
            for x in values
        )
    ):
        raise ValueError("Expected bounded finite sector amounts")


@dataclass(frozen=True, slots=True)
class InputOutput:
    """Domestic sales from row to column and total gross output in M EUR.

    Positive column leakage is sufficient for a productive technology.
    """

    sectors: tuple[str, ...]
    flows: tuple[Vector, ...]
    output: Vector

    def __post_init__(self) -> None:
        n = len(self.sectors)
        if (
            type(self.sectors) is not tuple
            or not 1 <= n <= 128
            or any(not code or len(code) > 32 for code in self.sectors)
            or len(set(self.sectors)) != n
            or type(self.flows) is not tuple
            or len(self.flows) != n
        ):
            raise ValueError("Expected a square table with unique sector codes")
        _check(self.output, n)
        for row in self.flows:
            _check(row, n)
            if min(row) < 0 or fsum(row) > 1e16:
                raise ValueError("Invalid intermediate flows")
        for j, gross in enumerate(self.output):
            if gross <= 0 or fsum(row[j] for row in self.flows) >= gross:
                raise ValueError(
                    "Expected positive gross output and positive leakage"
                )


@dataclass(frozen=True, slots=True)
class DemandResponse:
    """Additive demand, total output and upstream effects in M EUR."""

    direct: Vector
    output_change: Vector
    indirect: Vector
    residual: float


def _solve(rows: list[list[float]]) -> Vector:
    """Solve an augmented system with partial pivoting and back substitution."""
    n = len(rows)
    for j in range(n):
        pivot = max(range(j, n), key=lambda i: abs(rows[i][j]))
        rows[j], rows[pivot] = rows[pivot], rows[j]
        if abs(rows[j][j]) < 1e-12:
            raise ValueError("Insufficient numerical pivot")
        for i in range(j + 1, n):
            factor = rows[i][j] / rows[j][j]
            for k in range(j + 1, n + 1):
                rows[i][k] -= factor * rows[j][k]
    x = [0.0] * n
    for i in reversed(range(n)):
        rhs = rows[i][n] - fsum(rows[i][k] * x[k] for k in range(i + 1, n))
        x[i] = rhs / rows[i][i]
    return tuple(x)


def propagate(table: InputOutput, demand: Vector) -> DemandResponse:
    """Solve (I-A)x = demand for signed final-demand changes in sector order."""
    n = len(table.sectors)
    _check(demand, n)
    rows = [
        [float(i == j) - value / table.output[j] for j, value in enumerate(row)]
        + [demand[i]]
        for i, row in enumerate(table.flows)
    ]
    x = _solve(rows)
    _check(x, n)
    indirect = tuple(
        fsum(v * x[j] / table.output[j] for j, v in enumerate(row))
        for row in table.flows
    )
    residual = max(abs(x[i] - indirect[i] - demand[i]) for i in range(n))
    if residual >= 1e-10 * max(1.0, *map(abs, demand)):
        raise ValueError("Leontief residual exceeds tolerance")
    return DemandResponse(demand, x, indirect, residual)
