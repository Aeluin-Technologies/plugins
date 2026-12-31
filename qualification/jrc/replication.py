"""Offline recovery of French GM3-EMU responses and QUEST III equilibrium checks."""

import re
import sys
import zlib
from hashlib import sha256
from math import hypot, isclose, isfinite, log, pow
from pathlib import Path

_PAPER = "20153f672f9c3c5358b2bf74a8179ce67290ad3843aa7e727231d134beda7a02"
_QUEST = "5f60ba54b7789e29f0332c136c594ada2e438ac9c5cdb0f4b6172756376fc16b"
_GM = "50f4c45290f184b7175925bded460f3882e16b2cd8d6de2d7035327f115e04ec"
_FR = b"0.851563 0.324951 0.0979004 RG\n"

type Figure = tuple[tuple[float, ...], ...]


def _decode(compressed: bytes, size: int, *, raw: bool = False) -> bytes:
    reader = zlib.decompressobj(-15 if raw else 15)
    payload = reader.decompress(compressed, size + 1)
    if len(payload) != size or not reader.eof:
        raise ValueError("Unexpected deflate range")
    return payload


def verify_gm_edition(prefix: bytes) -> None:
    """Check which geographic edition is actually present in COVIDest/gemc.mod."""
    if len(prefix) != 1854899 or sha256(prefix).hexdigest() != _GM:
        raise ValueError("Wrong GM COVID model prefix")
    model = _decode(prefix[1663012:], 1273895, raw=True)
    if not all(
        re.search(suffix, model)
        for suffix in (rb"_EA\b", rb"_US\b", rb"_RoW\b")
    ) or re.search(rb"_FR\b", model):
        raise ValueError("Unexpected model geography")


def verified_prefix(payload: bytes) -> str:
    """Read the fixed diagnostic log within the certified first 72,101 bytes."""
    if len(payload) != 72101 or sha256(payload).hexdigest() != _QUEST:
        raise ValueError("Wrong QUEST distribution prefix")
    return _decode(payload[8879:13450], 19125, raw=True).decode("latin1")


def quest_steady() -> dict[str, float]:
    """Reconstruct a subset of quarterly balanced-growth quantities independently."""
    beta, inflation, growth = 0.996, 0.005, 0.003
    population, exports = 0.00113377677398, 0.00738619107021
    labor, public = 0.52, 0.9
    debt = 2.4
    inertia = 0.8795
    natural = 1 / beta - 1
    nominal = natural + inflation
    target = inertia * nominal + (1 - inertia) * (natural + inflation)
    if max(abs(target - nominal), abs(nominal - inflation - natural)) > 1e-12:
        raise ValueError("Policy fixed point mismatch")
    return {
        "E_INOM": nominal,
        "E_R": natural,
        "E_PHI": inflation,
        "E_ZPHIT": inflation,
        "E_LYGAP": 0.0,
        "E_BGYN": debt,
        "E_LBGYN": log(debt),
        "E_GY": growth,
        "E_GC": growth,
        "E_GCL": growth + population,
        "E_GEXL": growth + population + exports,
        "E_GTAX": growth + inflation,
        "E_GTFP": growth * (labor + public - 1) / labor,
    }


def check_log(text: str, expected: dict[str, float]) -> float:
    """Compare every requested quantity exactly once at the published precision."""
    maximum = 0.0
    for key, value in expected.items():
        matches = tuple(
            re.finditer(
                r"^"
                + re.escape(key)
                + r"[ \t]+(-?[0-9]+(?:\.[0-9]+)?)[ \t]*\r?$",
                text,
                re.MULTILINE,
            )
        )
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous quantity {key}")
        printed = matches[0].group(1)
        digits = len(printed.partition(".")[2])
        tolerance = max(1e-12, min(5e-7, 0.5 * pow(10.0, -digits)))
        difference = abs(value - float(printed))
        if not difference <= tolerance:
            raise ValueError(f"Equilibrium mismatch in {key}")
        maximum = max(maximum, difference)
    return maximum


def _figure(stream: bytes, axes: tuple[tuple[float, float], ...]) -> Figure:
    if b"(FR)Tj\nET\nQ\n" + _FR not in stream or stream.count(_FR) != 10:
        raise ValueError("Unexpected French series legend")
    series: list[tuple[float, ...]] = []
    for panel, (curve, (low, high)) in enumerate(
        zip(stream.split(_FR)[1:-1], axes, strict=True)
    ):
        start = (217.5, 1395.0, 2572.5)[panel % 3]
        width = (885.0, 885.0, 892.5)[panel % 3]
        bottom = (2215.0, 1270.0, 325.0)[panel // 3]
        points = curve.partition(b"\nS")[0].splitlines()
        if len(points) != 40:
            raise ValueError("Expected forty plotted quarters")
        path: list[float] = []
        for date, point in enumerate(points, 1):
            x, y, command = point.split()
            if (
                command != (b"m" if date == 1 else b"l")
                or abs(float(x) - start - date * width / 40) > 0.01
                or not bottom <= float(y) <= bottom + 630
            ):
                raise ValueError("Invalid plotted coordinate")
            path.append(low + (high - low) * (float(y) - bottom) / 630)
        series.append(tuple(path))
    return tuple(series)


def french_responses(paper: bytes) -> tuple[Figure, Figure]:
    """Recover published chart coordinates, with their original plotting precision."""
    if len(paper) != 2862328 or sha256(paper).hexdigest() != _PAPER:
        raise ValueError("Wrong GM3-EMU paper")
    fiscal = _figure(
        _decode(paper[535488:546272], 35502),
        (
            (-1.0, 1.0),
            (-1.0, 0.0),
            (-1.0, 0.0),
            (0.0, 1.0),
            (-0.2, 0.2),
            (-0.1, 0.1),
            (-0.1, 0.1),
            (-0.5, 0.5),
            (-0.5, 0.5),
        ),
    )
    easing = _figure(
        _decode(paper[546272:556707], 35475),
        (
            (0.0, 0.4),
            (-0.5, 0.5),
            (0.0, 2.0),
            (-0.5, 0.5),
            (-0.1, 0.1),
            (-0.5, 0.5),
            (-0.1, 0.1),
            (-1.0, 1.0),
            (-0.1, 0.1),
        ),
    )
    if not (0 < fiscal[0][0] < 1 and fiscal[1][0] < 0 and fiscal[2][0] < 0):
        raise ValueError("Fiscal impact disagrees with section 4.3")
    if not (
        all(path[0] > 0 for path in easing[:4])
        and easing[5][0] < 0
        and easing[8][0] < 0
    ):
        raise ValueError("Monetary impact disagrees with section 4.3")
    return fiscal, easing


type Year = tuple[float, float, float, float]


def area_rate(
    previous: float,
    prices: Year,
    prior_prices: Year,
    output: Year,
    potential: Year,
    inflation_target: float,
    innovation: float,
) -> float:
    """Apply GM equation 15 to annual log price growth and lagged output.

    Price windows end at t and t−4 and exclude VAT changes. Output and
    potential windows end at t−1. Rates and innovations are quarterly fractions.
    """
    for window in (prices, prior_prices, output, potential):
        if len(window) != 4 or not all(0 < x < 1e15 for x in window):
            raise ValueError("Four positive bounded levels required")
    if not all(isfinite(x) for x in (previous, inflation_target, innovation)):
        raise ValueError("Invalid policy inputs")
    inflation = log(sum(prices) / sum(prior_prices))
    gap = log(sum(output) / sum(potential))
    target = 1.548 * (inflation - inflation_target) / 4 + 0.086 * gap
    return 0.005 + 0.838 * (previous - 0.005) + 0.162 * target + innovation


def check_roots(text: str) -> tuple[int, int, int]:
    """Recount the rounded printed spectrum, treating infinite roots explicitly."""
    table = text.partition("Imaginary")[2].partition("There are")[0]
    radii: list[float] = []
    infinite = 0
    for line in table.splitlines():
        if not line.strip():
            continue
        if line.split() == ["Inf", "Inf", "0"]:
            infinite += 1
            continue
        modulus, real, imaginary = map(float, line.split())
        radius = hypot(real, imaginary)
        if (
            not isfinite(radius)
            or not isclose(modulus, radius, rel_tol=0.001)
            or abs(radius - 1) < 1e-5
        ):
            raise ValueError("Invalid archived eigenvalue")
        radii.append(radius)
    stable = sum(radius < 1 for radius in radii)
    unstable = len(radii) - stable
    if (
        unstable + infinite != 13
        or "for 13 forward-looking variable(s)" not in text
    ):
        raise ValueError("Wrong number of unstable modes")
    return stable, unstable, infinite


def _read(filename: str, limit: int) -> bytes:
    with Path(filename).open("rb") as stream:
        return stream.read(limit)


if __name__ == "__main__":
    verify_gm_edition(_read(sys.argv[1], 1854899))
    values = quest_steady()
    archive = verified_prefix(_read(sys.argv[2], 72101))
    print("QUEST roots", check_roots(archive))
    print(
        "QUEST",
        len(values),
        check_log(archive, values),
    )
    for label, figure in zip(
        ("Purchases", "Easing"),
        french_responses(_read(sys.argv[3], 2862329)),
        strict=True,
    ):
        for t in (0, 3):
            print(label, t + 1, tuple(round(path[t], 5) for path in figure))
