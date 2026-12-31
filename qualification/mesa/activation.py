"""Research-only comparison of Mesa activation on French interindustry orders."""

import csv
import sys
from dataclasses import dataclass
from enum import StrEnum
from importlib.metadata import version
from typing import override

from galadril_plugins.economics.networks import france_table
from mesa import Agent, Model
from mesa.experimental.scenarios import Scenario

type Plans = tuple[int, ...]
_ROUNDS = 16
_TABLE = france_table()
_CODES = _TABLE.sectors


class Activation(StrEnum):
    """Fixed registration order or shuffled decisions with optional barriers."""

    FORWARD = "forward"
    REVERSE = "reverse"
    SHUFFLED = "shuffled"
    IMMEDIATE = "immediate"
    IMMEDIATE_REVERSE = "immediate_reverse"


@dataclass(frozen=True, slots=True)
class Round:
    """Observed Mesa activation order and plans indexed by NACE section."""

    decisions: str
    updates: str
    plans: Plans


@dataclass(frozen=True, slots=True)
class Errors:
    """Absolute errors in euros and first one-based differing round."""

    maximum: int
    mismatches: int
    first: int | None


def reference() -> tuple[Plans, ...]:
    """Independently distribute each customer's orders from the previous round."""
    plans = (0,) * 20
    history: list[Plans] = []
    for _ in range(_ROUNDS):
        totals = [0] * 20
        totals[_CODES.index("D")] = 1_000_000
        for j, amount in enumerate(plans):
            gross = round(_TABLE.output[j] * 1000)
            for i, row in enumerate(_TABLE.flows):
                euros, remainder = divmod(amount * round(row[j] * 1000), gross)
                totals[i] += euros + int(2 * remainder >= gross)
        plans = tuple(totals)
        history.append(plans)
    return tuple(history)


class _Firm(Agent["_Market"]):
    def __init__(self, model: "_Market", index: int) -> None:
        super().__init__(model)
        self.index = index
        self.code = _CODES[index]
        self.pending = 0
        self.sales = tuple(round(v * 1000) for v in _TABLE.flows[index])

    def decide(self) -> None:
        """Read customers' current plans and provision the next production plan."""
        self.model.decisions.append(self.code)
        self.pending = 1_000_000 if self.code == "D" else 0
        for plan, sales, gross in zip(
            self.model.plans, self.sales, self.model.gross, strict=True
        ):
            self.pending += (2 * plan * sales + gross) // (2 * gross)

    def commit(self) -> None:
        """Expose a pending plan to the other firms."""
        self.model.updates.append(self.code)
        self.model.plans[self.index] = self.pending

    def immediate(self) -> None:
        """Intentionally leak the revised plan to later decision makers."""
        self.decide()
        self.commit()


class _Market(Model[_Firm, Scenario["_Market"]]):
    def __init__(self, mode: Activation, seed: int) -> None:
        super().__init__(rng=seed)
        self.mode = mode
        self.decisions: list[str] = []
        self.updates: list[str] = []
        self.plans = [0] * len(_CODES)
        self.gross = tuple(round(v * 1000) for v in _TABLE.output)
        order = tuple(range(len(_CODES)))
        if mode in (Activation.REVERSE, Activation.IMMEDIATE_REVERSE):
            order = order[::-1]
        for i in order:
            _Firm(self, i)

    @override
    def step(self) -> None:
        """Execute the actual Mesa AgentSet activation for one round."""
        self.decisions.clear()
        self.updates.clear()
        if self.mode in (Activation.IMMEDIATE, Activation.IMMEDIATE_REVERSE):
            self.agents.do(_Firm.immediate)
            return
        if self.mode == Activation.SHUFFLED:
            self.agents.shuffle_do(_Firm.decide)
        else:
            self.agents.do(_Firm.decide)
        self.agents.do(_Firm.commit)


def simulate(mode: Activation, seed: int) -> tuple[Round, ...]:
    """Run sixteen Mesa rounds with a bounded seed and check actual activations."""
    if (
        version("mesa") != "3.5.5"
        or type(seed) is not int
        or not 0 <= seed <= 2**32 - 1
    ):
        raise ValueError("Unsupported Mesa version or seed")
    model = _Market(mode, seed)
    result: list[Round] = []
    for k in range(_ROUNDS):
        model.step()
        if (
            model.steps != k + 1
            or sorted(model.decisions) != list(_CODES)
            or sorted(model.updates) != list(_CODES)
        ):
            raise ValueError("Incomplete activation")
        result.append(
            Round(
                "".join(model.decisions),
                "".join(model.updates),
                tuple(model.plans),
            )
        )
    return tuple(result)


def compare(expected: tuple[Plans, ...], observed: tuple[Round, ...]) -> Errors:
    """Compare every agent at every round, including transient deviations."""
    if len(expected) != _ROUNDS:
        raise ValueError("Incomplete reference")
    differences = [
        (k, abs(x - y))
        for k, (plans, event) in enumerate(
            zip(expected, observed, strict=True), 1
        )
        for x, y in zip(plans, event.plans, strict=True)
        if x != y
    ]
    return Errors(
        max((error for _, error in differences), default=0),
        len(differences),
        differences[0][0] if differences else None,
    )


def main() -> None:
    """Emit the full schedule and firm-level traces to stdout, scores to stderr."""
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        ("policy", "seed", "round", "decisions", "updates", *_CODES)
    )
    target = reference()
    traces: dict[Activation, tuple[Round, ...]] = {}
    for mode, seed in [
        *((m, 17) for m in Activation),
        (Activation.SHUFFLED, 9026),
    ]:
        trace = simulate(mode, seed)
        if trace != simulate(mode, seed):
            raise ValueError("Seed replay changed")
        traces[mode] = trace
        scores = compare(target, trace)
        print(mode, seed, scores, sum(trace[-1].plans), file=sys.stderr)
        for k, r in enumerate(trace, 1):
            writer.writerow(
                (mode.value, seed, k, r.decisions, r.updates, *r.plans)
            )
        immediate = mode in (Activation.IMMEDIATE, Activation.IMMEDIATE_REVERSE)
        if (scores.mismatches > 0) != immediate:
            raise ValueError("Activation failed the predeclared comparison")
    if all(
        f.plans == r.plans
        for f, r in zip(
            traces[Activation.IMMEDIATE],
            traces[Activation.IMMEDIATE_REVERSE],
            strict=True,
        )
    ):
        raise ValueError("No registration-order effect")


if __name__ == "__main__":
    main()
