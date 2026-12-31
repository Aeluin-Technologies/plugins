"""Exercise the path from an SDMX capture to untrusted GOL proposals."""

import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from galadril_plugins.economics.ontologies.proposals import (
    propose_availability,
    propose_eurostat,
)
from galadril_plugins.economics.sdmx import parse_eurostat

_DATE = datetime(2026, 12, 30, 12, 5, 33, 900, UTC)
_CSV = (
    b"DATAFLOW,LAST UPDATE,freq,unit,s_adj,na_item,geo,TIME_PERIOD,OBS_VALUE,OBS_FLAG,CONF_STATUS\r\n"
    b"ESTAT:NAMQ_10_GDP(1.0),23/12/26 11:00:00,Q,CLV20_MEUR,SCA,B1GQ,FR,2025-Q4,12.30,e,\r\n"
)
_PUBLICATION = "10000000-0000-4000-8000-000000000001"
_CAPTURE = "10000000-0000-4000-8000-000000000002"
_SERIES = "10000000-0000-4000-8000-000000000003"


class Projection(unittest.TestCase):
    """No clock or release identifier may be inferred by the adapter."""

    def test_availability_does_not_infer_archive_from_current_capture(
        self,
    ) -> None:
        (obs,) = parse_eurostat(_CSV, acquired_at=_DATE)
        snapshot = propose_availability(obs, cutoff=_DATE)
        self.assertEqual(snapshot.symbol, "AvailabilityEvidence")
        self.assertEqual(
            snapshot.body.fields["observations"],
            '[{"predicate":"AcquiredByCutoff","arguments":["Vintage"],"refuted":false}]',
        )
        candidate = replace(
            obs, published_at=_DATE - timedelta(days=1), vintage="survey-2"
        )
        before = propose_availability(
            candidate, cutoff=_DATE - timedelta(microseconds=1)
        )
        self.assertEqual(
            before.body.fields["observations"],
            '[{"predicate":"AcquiredByCutoff","arguments":["Vintage"],"refuted":true},'
            '{"predicate":"PublishedByCutoff","arguments":["Vintage"],"refuted":false},'
            '{"predicate":"ArchivedEdition","arguments":["Vintage"],"refuted":false}]',
        )
        with self.assertRaises(ValueError):
            propose_availability(obs, cutoff=_DATE.replace(tzinfo=None))

    def test_exact_capture_and_optional_release(self) -> None:
        (obs,) = parse_eurostat(_CSV, acquired_at=_DATE)
        publication, capture, observation = propose_eurostat(
            obs, publication=_PUBLICATION, capture=_CAPTURE, series=_SERIES
        )
        self.assertEqual(publication.symbol, "Publication")
        self.assertIsNone(publication.body.fields["published_at_unix_us"])
        self.assertIsNone(publication.body.fields["vintage"])
        self.assertEqual(capture.symbol, "Capture")
        self.assertEqual(capture.body.fields["publication"], _PUBLICATION)
        self.assertEqual(
            capture.body.fields["payload_sha256"], obs.payload_sha256
        )
        self.assertEqual(
            capture.body.fields["acquired_at_unix_us"], "1798632333000900"
        )
        self.assertEqual(observation.symbol, "Observation")
        self.assertEqual(observation.body.fields["series"], _SERIES)
        self.assertEqual(observation.body.fields["capture"], _CAPTURE)
        self.assertEqual(observation.body.fields["value"], "12.30")
        self.assertEqual(observation.body.fields["flag"], "e")

    def test_missing_is_not_zero_and_metadata_is_retained(self) -> None:
        (obs,) = parse_eurostat(_CSV.replace(b"12.30", b":"), acquired_at=_DATE)
        archived = replace(
            obs,
            published_at=_DATE - timedelta(days=1),
            vintage="survey-2",
            revision="r1",
            structure_sha256="b" * 64,
        )
        publication, capture, observation = propose_eurostat(
            archived, publication=_PUBLICATION, capture=_CAPTURE, series=_SERIES
        )
        self.assertEqual(publication.body.fields["vintage"], "survey-2")
        self.assertEqual(
            publication.body.fields["published_at_unix_us"],
            "1798545933000900",
        )
        self.assertEqual(capture.body.fields["structure_sha256"], "b" * 64)
        self.assertIsNone(observation.body.fields["value"])
        self.assertEqual(observation.body.fields["status"], "missing")
        self.assertEqual(observation.body.fields["source_revision"], "r1")

    def test_deny_ambiguous_references_and_non_public_source(self) -> None:
        (obs,) = parse_eurostat(_CSV, acquired_at=_DATE)
        for candidate, series in [
            (obs, _PUBLICATION),
            (obs, "nil"),
            (replace(obs, confidentiality="C"), _SERIES),
            (replace(obs, dataflow="other"), _SERIES),
        ]:
            with self.assertRaises(ValueError):
                propose_eurostat(
                    candidate,
                    publication=_PUBLICATION,
                    capture=_CAPTURE,
                    series=series,
                )


if __name__ == "__main__":
    unittest.main()
