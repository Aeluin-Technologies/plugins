"""SDMX snapshot replay and structure validation."""

import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from hashlib import sha256
from itertools import permutations

from galadril_plugins.economics.sdmx import (
    SeriesProfile,
    as_of,
    data_structure,
    parse_eurostat,
)

_DATE = datetime(2026, 12, 30, tzinfo=UTC)
_HEADER = b"DATAFLOW,LAST UPDATE,freq,unit,s_adj,na_item,geo,TIME_PERIOD,OBS_VALUE,OBS_FLAG,CONF_STATUS\r\n"
_ROW = b"ESTAT:NAMQ_10_GDP(1.0),23/12/26 11:00:00,Q,CLV20_MEUR,SCA,B1GQ,FR,2025-Q4,12.30,e,\r\n"
_CSV = _HEADER + _ROW


class TestSnapshots(unittest.TestCase):
    """Use synthetic observations only."""

    def test_exact_value_and_no_invented_release(self) -> None:
        (obs,) = parse_eurostat(_CSV, acquired_at=_DATE)
        self.assertEqual(obs.value, Decimal("12.30"))
        self.assertEqual(obs.geo, "FR")
        self.assertEqual(obs.flag, "e")
        self.assertIsNone(obs.vintage)
        self.assertIsNone(obs.revision)
        self.assertIsNone(obs.published_at)
        self.assertEqual(as_of([obs], _DATE - timedelta(seconds=1)), ())

    def test_missing_replacement_and_replay_order(self) -> None:
        history = [
            parse_eurostat(
                _CSV.replace(b"12.30", value),
                acquired_at=_DATE + timedelta(days=i),
            )[0]
            for i, value in enumerate((b"1", b"2", b"", b"4"))
        ]
        for order in permutations(history):
            for i, expected in enumerate(history):
                self.assertEqual(
                    as_of(order, _DATE + timedelta(days=i)), (expected,)
                )
        self.assertIsNone(history[2].value)

    def test_denials(self) -> None:
        for payload in (
            _CSV + _ROW,
            _CSV.replace(b"12.30", b"NaN"),
            _CSV.replace(b"Q4", b"Q5"),
            _CSV.replace(b"SCA", b"NSA"),
            _CSV.replace(b"FR", b"ZZ"),
            _CSV.replace(b"geo", b"unit"),
        ):
            with self.assertRaises(ValueError):
                parse_eurostat(payload, acquired_at=_DATE)
        with self.assertRaises(ValueError):
            data_structure(b'<!DOCTYPE x [<!ENTITY a "a">]><x/>')


def _structure() -> bytes:
    fields = (
        ("freq", "Q"),
        ("unit", "CLV20_MEUR"),
        ("s_adj", "SCA"),
        ("na_item", "B1GQ"),
        ("geo", "FR"),
        ("OBS_FLAG", "e"),
        ("CONF_STATUS", "C"),
    )
    lists: list[str] = []
    dimensions: list[str] = []
    attributes: list[str] = []
    for index, (name, value) in enumerate(fields, 1):
        reference = f'agencyID="ESTAT" id="{name}" version="2.1"'
        lists.append(
            f'<s:Codelist {reference}><s:Code id="{value}"/></s:Codelist>'
        )
        inner = f'<s:LocalRepresentation><s:Enumeration><Ref class="Codelist" {reference}/></s:Enumeration></s:LocalRepresentation>'
        if index <= 5:
            dimensions.append(
                f'<s:Dimension id="{name}" position="{index}">{inner}</s:Dimension>'
            )
        else:
            attributes.append(f'<s:Attribute id="{name}">{inner}</s:Attribute>')
    return f"""<m:Structure xmlns:m="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message"
        xmlns:s="http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure">
        <m:Structures>
        <s:Codelists>{"".join(lists)}</s:Codelists>
        <s:DataStructures><s:DataStructure id="NAMQ_10_GDP" agencyID="ESTAT" version="9.0">
        <s:DataStructureComponents><s:DimensionList>{"".join(dimensions)}
        <s:TimeDimension id="TIME_PERIOD" position="6"/></s:DimensionList>
        <s:AttributeList>{"".join(attributes)}</s:AttributeList>
        <s:MeasureList><s:PrimaryMeasure id="OBS_VALUE"/></s:MeasureList>
        </s:DataStructureComponents></s:DataStructure></s:DataStructures>
        </m:Structures></m:Structure>""".encode()


class TestStructure(unittest.TestCase):
    """Resolve each codelist by agency, identifier and version."""

    def test_exact_metadata(self) -> None:
        payload = _structure()
        definition = data_structure(payload)
        self.assertEqual(definition.payload, payload)
        self.assertEqual(definition.version, "9.0")
        self.assertEqual(
            definition.dimensions[1][1].codes, frozenset({"CLV20_MEUR"})
        )
        self.assertEqual(definition.attributes[0][1].version, "2.1")
        (obs,) = parse_eurostat(_CSV, acquired_at=_DATE, structure=definition)
        self.assertEqual(obs.structure_sha256, sha256(payload).hexdigest())
        self.assertEqual(obs.payload_sha256, sha256(_CSV).hexdigest())
        for source in (
            _CSV.replace(b"FR", b"EA21"),
            _CSV.replace(b",e,", b",p,"),
            _CSV.replace(b",e,", b",e,C"),
        ):
            with self.assertRaises(ValueError):
                parse_eurostat(source, acquired_at=_DATE, structure=definition)

    def test_structure_drift(self) -> None:
        xml = _structure()
        for bad in (
            b"",
            b"\x00",
            b"<root/>",
            xml[:-3],
            b"<!DOCTYPE m:Structure>" + xml,
            xml.replace(b'id="freq"', b'id=""', 1),
            xml.replace(b"s:MeasureList", b"s:WrongList"),
            b"<z>" * 40 + b"</z>" * 40,
            xml.replace(b"ESTAT", b"OTHER", 1),
            xml.replace(b'position="1"', b'position="2"'),
            xml.replace(b"2.1", b"9.0", 1),
            xml.replace(b"OBS_VALUE", b"VALUE"),
            xml.replace(b'<s:Code id="FR"/>', b'<s:Code id="FR"/>' * 2),
        ):
            with self.assertRaises(ValueError):
                data_structure(bad)
        with self.assertRaises(ValueError):
            parse_eurostat(
                _CSV,
                acquired_at=_DATE,
                structure=data_structure(
                    xml.replace(b"NAMQ_10_GDP", b"UNE_RT_M")
                ),
            )

    def test_other_plugins_can_constrain_an_annual_series(self) -> None:
        profile = SeriesProfile("TEST", (("freq", "A"), ("unit", "T")), ("DE",))
        source = (
            b"DATAFLOW,LAST UPDATE,freq,unit,geo,TIME_PERIOD,OBS_VALUE,OBS_FLAG,CONF_STATUS\n"
            b"ESTAT:TEST(1.0),01/01/26 00:00:00,A,T,DE,2024,-0.01,,\n"
        )
        (obs,) = parse_eurostat(source, acquired_at=_DATE, profile=profile)
        self.assertEqual(obs.value, Decimal("-0.01"))
        with self.assertRaises(ValueError):
            parse_eurostat(source, acquired_at=_DATE)
        for dims in (
            (("freq", "A"),),
            (("freq", "Q"), ("unit", "T"), ("unit", "X")),
        ):
            with self.assertRaises(ValueError):
                SeriesProfile("TEST", dims, ("DE",))

    def test_missing_units_and_invalid_identifiers(self) -> None:
        (obs,) = parse_eurostat(_CSV, acquired_at=_DATE)
        with self.assertRaises(ValueError):
            replace(obs, value=Decimal("NaN"))
        with self.assertRaises(ValueError):
            replace(obs, dimensions=(("geo", "FR"),))
        for areas in ((), ("FR", "FR"), ("FR+EA21",)):
            with self.assertRaises(ValueError):
                SeriesProfile("TEST", (("unit", "T"), ("freq", "A")), areas)

    def test_dates_and_revision_conflicts(self) -> None:
        (obs,) = parse_eurostat(_CSV, acquired_at=_DATE)
        day = timedelta(days=1)
        old = replace(
            obs,
            published_at=_DATE - day,
            acquired_at=_DATE + day,
            vintage="v1",
            revision="r1",
        )
        current = replace(obs, published_at=_DATE, vintage="v2", revision="r2")
        self.assertEqual(as_of([old], _DATE), ())
        self.assertEqual(as_of([old, current], _DATE + day), (current,))
        self.assertEqual(
            as_of([replace(obs, published_at=_DATE + day)], _DATE), ()
        )
        for pair in (
            (old, obs),
            (obs, replace(obs, value=None)),
            (current, replace(current, revision="r3")),
        ):
            with self.assertRaises(ValueError):
                as_of(pair, _DATE + day)
        for invalid in ("", "00", "x" * 64):
            with self.assertRaises(ValueError):
                replace(obs, payload_sha256=invalid)
        with self.assertRaises(ValueError):
            replace(obs, vintage="unattested")
        with self.assertRaises(ValueError):
            as_of([obs], _DATE.replace(tzinfo=None))

    def test_boundary_inputs(self) -> None:
        for bad in (
            b"",
            b"x" * (8 * 1024 * 1024 + 1),
            _HEADER,
            _CSV + b'"unclosed',
            _CSV + b"\x00",
            _CSV + _ROW.replace(b"23/12", b"24/12"),
            _CSV.replace(b",e,", b",e,C"),
            _CSV.replace(b"ESTAT", b"OTHER"),
            _CSV.replace(b"12.30", b"1e10"),
        ):
            with self.assertRaises(ValueError):
                parse_eurostat(bad, acquired_at=_DATE)


if __name__ == "__main__":
    unittest.main()
