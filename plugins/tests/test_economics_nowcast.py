"""Approved four-capture worker proposals and strict release boundaries."""

import random
import unittest
from hashlib import sha256

from galadril_plugins.economics.nowcast import Nowcast, nowcast
from galadril_plugins.economics.sdmx import PROFILES
from pydantic import JsonValue


def capture(
    series: str,
    last: int,
    *,
    geo: str = "FR",
    skip: int = -1,
    invalid: int = -1,
) -> dict[str, JsonValue]:
    """Build snapshots in the same dimension order as the accepted profiles."""
    profile = next(p for p in PROFILES if p.identifier == series)
    rng = random.Random(series)
    quarterly = profile.dimensions[0][1] == "Q"
    lines = [",".join(profile.header)]
    for i in range(last + 1):
        if i == skip:
            continue
        period = (
            f"{2000 + i // 4}-Q{i % 4 + 1}"
            if quarterly
            else f"{2000 + i // 12}-{i % 12 + 1:02d}"
        )
        value = round(
            rng.uniform(6.0, 9.0)
            if series == "UNE_RT_M"
            else rng.uniform(98.0, 102.0),
            4,
        )
        lines.append(
            ",".join(
                (
                    profile.dataflow,
                    "01/03/15 00:00:00",
                    *(v for _, v in profile.dimensions),
                    geo,
                    period,
                    str(value if i != invalid else -1),
                    "",
                    "",
                )
            )
        )
    raw = "\n".join(lines) + "\n"
    return {
        "snapshot": raw,
        "sha256": sha256(raw.encode()).hexdigest(),
        "acquired_at": "2015-03-08T00:00:00Z",
    }


def request() -> dict[str, JsonValue]:
    """Return one full historical panel plus a two-month common prefix."""
    return {
        "area": "FR",
        "as_of": "2015-03-15T00:00:00Z",
        "gdp": capture("NAMQ_10_GDP", 59),
        "industry": capture("STS_INPR_M", 181),
        "prices": capture("PRC_HICP_MINR", 181),
        "unemployment": capture("UNE_RT_M", 181),
    }


class NowcastTests(unittest.IsolatedAsyncioTestCase):
    async def test_proposal(self) -> None:
        """A deterministic proposal includes all four receipts without raw rows."""
        spec = request()
        result = await nowcast(spec, {})
        self.assertEqual(result, await nowcast(spec, {}))
        self.assertEqual(result["origin"], "2014-Q4")
        self.assertEqual(result["target"], "2015-Q1")
        self.assertEqual(result["months"], 2)
        self.assertNotIn("DATAFLOW", str(result))
        self.assertEqual(
            len(Nowcast.model_validate(result).sources.model_dump()), 4
        )
        for key in ("dfm", "bridge", "mf_bvar", "midas"):
            self.assertIsInstance(result[key], float)
            with self.assertRaises(ValueError):
                Nowcast.model_validate(result | {key: -100.0})
        partial = spec.copy()
        partial["prices"] = capture("PRC_HICP_MINR", 180)
        point = await nowcast(partial, {})
        self.assertEqual(point["months"], 1)

    async def test_invalid_inputs(self) -> None:
        """Refuse mismatched metadata, impossible history and missing current news."""
        spec = request()
        gdp = capture("NAMQ_10_GDP", 59)
        cases: tuple[tuple[str, JsonValue], ...] = (
            ("url", "file:///"),
            ("area", "EA20"),
            ("industry", spec["prices"]),
            ("industry", capture("STS_INPR_M", 181, geo="EA21")),
            ("industry", capture("STS_INPR_M", 179)),
            ("industry", capture("STS_INPR_M", 182)),
            ("industry", capture("STS_INPR_M", 181, skip=42)),
            ("unemployment", capture("UNE_RT_M", 181, invalid=180)),
            ("gdp", gdp | {"sha256": "f" * 64}),
            ("gdp", gdp | {"acquired_at": "2015-03-16T00:00:00Z"}),
            ("gdp", gdp | {"acquired_at": "2015-02-28T00:00:00Z"}),
            ("gdp", capture("NAMQ_10_GDP", 60)),
            ("gdp", capture("NAMQ_10_GDP", 58)),
            ("gdp", capture("NAMQ_10_GDP", 59, invalid=57)),
            ("as_of", "2015-03-14"),
            ("as_of", "2015-04-04T00:00:00Z"),
        )
        for field, value in cases:
            with self.subTest(field=field), self.assertRaises(ValueError):
                invalid = spec.copy()
                invalid[field] = value
                await nowcast(invalid, {})
        with self.assertRaises(ValueError):
            await nowcast(spec, {"method": "dfm"})


if __name__ == "__main__":
    unittest.main()
