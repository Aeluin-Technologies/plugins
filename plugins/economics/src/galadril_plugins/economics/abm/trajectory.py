"""Validate the aggregate-only native worker protocol."""

import math
import re
from dataclasses import dataclass

from .scenarios import Simulation

_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?")


@dataclass(frozen=True, slots=True)
class Observation:
    """End-of-quarter flows, concentrations and five signed ledger discrepancies."""

    real_gdp: float
    deflator: float
    firms: int
    employment_hhi: float
    intermediate_hhi: float
    insolvent_share: float
    rationed_share: float
    changed_firms: int
    desired_investment: float
    income_gap: float
    nominal_gap: float
    real_gap: float
    central_bank_gap: float
    commercial_bank_gap: float

    def __post_init__(self) -> None:
        if not (
            0 < self.real_gdp < math.inf
            and 0 < self.deflator < math.inf
            and 0 <= self.desired_investment < math.inf
        ):
            raise ValueError("invalid level")
        if self.firms < 62 or not 0 <= self.changed_firms <= self.firms:
            raise ValueError("invalid population")
        if not (
            0 < self.employment_hhi <= 1
            and 0 < self.intermediate_hhi <= 1
            and 0 <= self.insolvent_share <= 1
            and 0 <= self.rationed_share <= 1
        ):
            raise ValueError("invalid population share")
        for gap in (
            self.income_gap,
            self.nominal_gap,
            self.real_gap,
            self.central_bank_gap,
            self.commercial_bank_gap,
        ):
            if not abs(gap) <= 1e-7:
                raise ValueError("quarterly ledger failed to reconcile")


def _quarter(index: int, row: str) -> Observation:
    cells = row.split("\t")
    if (
        len(cells) != 15
        or cells[0] != str(index)
        or not all(len(x) <= 32 and _NUMBER.fullmatch(x) for x in cells)
    ):
        raise ValueError("invalid quarterly row")
    return Observation(
        float(cells[1]),
        float(cells[2]),
        int(cells[3]),
        float(cells[4]),
        float(cells[5]),
        float(cells[6]),
        float(cells[7]),
        int(cells[8]),
        float(cells[9]),
        float(cells[10]),
        float(cells[11]),
        float(cells[12]),
        float(cells[13]),
        float(cells[14]),
    )


def read_path(job: Simulation, payload: str) -> tuple[Observation, ...]:
    """Read exact scenario echo plus a complete trajectory, including origin."""
    if len(payload) > 8192 or not payload.isascii():
        raise ValueError("invalid worker output size or encoding")
    lines = payload.removesuffix("\n").split("\n")
    header = "\t".join(("BeforeIT/0.6.0", *job.arguments()))
    if len(lines) != job.quarters + 2 or lines[0] != header:
        raise ValueError("scenario or horizon mismatch")
    path = tuple(_quarter(index, line) for index, line in enumerate(lines[1:]))
    if any(
        row.firms != path[0].firms
        or (row.changed_firms and (not job.response_bps or not index))
        for index, row in enumerate(path)
    ):
        raise ValueError("inconsistent agent population or intervention")
    return path
