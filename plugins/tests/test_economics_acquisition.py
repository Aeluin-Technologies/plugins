"""Authenticated acquisition from operator-reviewed scientific files."""

from datetime import UTC, datetime
from hashlib import sha256
from importlib.resources import files
from unittest import TestCase, main

from galadril_plugin_sdk import PluginManifest
from galadril_plugins.economics.acquisition import (
    dynare_source,
    rtd_source,
    sdmx_source,
)
from galadril_plugins.economics.sdmx import DataStructure

_TOKEN = "x" * 48
_MODEL = b"var y; model; y=0; end;\n"
_CSV = (
    b"DATAFLOW,LAST UPDATE,freq,unit,s_adj,na_item,geo,TIME_PERIOD,"
    b"OBS_VALUE,OBS_FLAG,CONF_STATUS\r\n"
    b"ESTAT:NAMQ_10_GDP(1.0),23/12/26 11:00:00,Q,CLV20_MEUR,SCA,"
    b"B1GQ,EA21,1995-Q1,100.0,e,\r\n"
)
_HEADER = b"KEY,FREQ,REF_AREA,ADJUSTMENT,RT_ECON_CONCEPT,RT_DENOM,TIME_PERIOD,OBS_VALUE,OBS_STATUS,OBS_CONF,OBS_PRE_BREAK,OBS_COM,TIME_FORMAT,COLLECTION,COMPILING_ORG,DISS_ORG,DOM_SER_IDS,PUBL_MU,PUBL_PUBLIC,UNIT_INDEX_BASE,UNIT_PRICE_BASE,AGG_EQUN,COMPILATION,COVERAGE,DECIMALS,SOURCE_AGENCY,SOURCE_DETAIL,TITLE,TITLE_COMPL,UNIT,UNIT_MULT,ACTION,VALID_FROM,VALID_TO\n"
_PREFIX = b"RTD.Q.S0.S.G_GDPM_TO_C.E,Q,S0,S,G_GDPM_TO_C,E,2019-Q4,"
_FIRST = (
    _PREFIX
    + b"1.50,A,F,,,P3M,S,,,series,,,,,,,,2,,,Title,Title,EUR,6,Replace,2020-03-01T10:00:00Z,\n"
)
_CLOCK = datetime(2026, 12, 30, tzinfo=UTC)


class AcquisitionTest(TestCase):
    """Neither the caller nor the input selects a route or service."""

    def test_manifest_pins_the_adapter(self) -> None:
        root = files("galadril_plugins.economics")
        manifest = PluginManifest.model_validate_json(
            root.joinpath("plugin.json").read_bytes()
        )
        digest = sha256(
            root.joinpath("acquisition", "__init__.py").read_bytes()
        ).hexdigest()
        sources = {item.id: item for item in manifest.acquisition_sources}
        for name in ("dynare-model-source", "sdmx-source", "ecb-rtd-source"):
            source = sources[name]
            self.assertEqual(source.digest, digest)
            self.assertEqual(source.component, "https")
            self.assertEqual(source.adapter, "economics-snapshot")
            self.assertIsNone(source.kamelet)

    def test_exact_bytes(self) -> None:
        replies: list[str] = []

        def start(status: str, headers: list[tuple[str, str]]) -> None:
            replies.append(status)
            self.assertIn(("Cache-Control", "no-store"), headers)

        model = dynare_source(_MODEL, sha256(_MODEL).hexdigest(), _TOKEN)
        series = sdmx_source(
            _CSV, sha256(_CSV).hexdigest(), "y" * 48, acquired_at=_CLOCK
        )
        request = {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/snapshot",
            "HTTP_AUTHORIZATION": "Bearer " + _TOKEN,
        }
        self.assertEqual(model(request, start), (_MODEL,))
        self.assertEqual(series(request, start), ())
        request["HTTP_AUTHORIZATION"] = "Bearer " + "y" * 48
        self.assertEqual(series(request, start), (_CSV,))
        self.assertEqual(replies, ["200 OK", "403 Forbidden", "200 OK"])

    def test_rtd_capture(self) -> None:
        payload = _HEADER + _FIRST
        archive = rtd_source(
            payload, sha256(payload).hexdigest(), _TOKEN, acquired_at=_CLOCK
        )

        def start(status: str, headers: list[tuple[str, str]]) -> None:
            self.assertEqual(status, "200 OK")
            self.assertIn(("Cache-Control", "no-store"), headers)

        request = {
            "REQUEST_METHOD": "GET",
            "PATH_INFO": "/snapshot",
            "HTTP_AUTHORIZATION": "Bearer " + _TOKEN,
        }
        self.assertEqual(archive(request, start), (payload,))
        for invalid in (_CSV, payload + _FIRST):
            with self.assertRaises(ValueError):
                rtd_source(
                    invalid,
                    sha256(invalid).hexdigest(),
                    _TOKEN,
                    acquired_at=_CLOCK,
                )

    def test_refused_inputs(self) -> None:
        with self.assertRaises(ValueError):
            sdmx_source(
                _CSV,
                sha256(_CSV).hexdigest(),
                _TOKEN,
                acquired_at=_CLOCK,
                structure=DataStructure("UNE_RT_M", "1.0", (), (), b""),
            )
        for payload in (b"", b" ", b"\xff", b"y\x00", bytes(8_388_609)):
            with self.assertRaises(ValueError):
                dynare_source(payload, sha256(payload).hexdigest(), _TOKEN)
        with self.assertRaises(ValueError):
            dynare_source(_MODEL, sha256(_CSV).hexdigest(), _TOKEN)
        with self.assertRaises(ValueError):
            sdmx_source(
                _MODEL, sha256(_MODEL).hexdigest(), _TOKEN, acquired_at=_CLOCK
            )
        with self.assertRaises(ValueError):
            sdmx_source(
                _CSV,
                sha256(_CSV).hexdigest(),
                _TOKEN,
                acquired_at=_CLOCK.replace(tzinfo=None),
            )


if __name__ == "__main__":
    main()
