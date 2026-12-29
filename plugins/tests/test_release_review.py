"""Approval artifacts are repeatable and reject malformed operator input."""

import unittest
from io import BytesIO

from pydantic import JsonValue, TypeAdapter

from plugins.law.deploy.approval import approval as law
from plugins.recours_contentieux_administratif.deploy.approval import (
    approval as administrative,
)
from plugins.tests.json_assertions import json_at
from plugins.utils.deploy.approval import approval as mail
from plugins.utils.deploy.ingestion import mailbox_source


class ReleaseReview(unittest.TestCase):
    def test_merge_is_idempotent_and_rejects_an_invalid_catalog(self) -> None:
        for generate in (law, administrative, mail):
            digest = "sha256:" + "a" * 64
            with self.subTest(distribution=generate.__module__):
                catalog = generate(digest, None)
                self.assertEqual(
                    generate(digest, BytesIO(catalog.encode())), catalog
                )
                with self.assertRaises(ValueError):
                    generate(digest, BytesIO(b"[]"))
                with self.assertRaises(ValueError):
                    generate("latest", None)

    def test_approval_and_collection_publish_the_same_wire_schema(self) -> None:
        source = mailbox_source("a" * 32, "message")
        catalog = TypeAdapter(JsonValue).validate_json(
            mail("sha256:" + "a" * 64, None)
        )
        capabilities = json_at(catalog, "capabilities")
        if not isinstance(capabilities, list):
            self.fail("Expected an approval catalog")
        (binding,) = (
            json_at(item, "source_binding")
            for item in capabilities
            if json_at(item, "capability_id") == source.capability_id
        )
        self.assertEqual(source.schema_path, "schemas/avro/email.avsc")
        self.assertEqual(json_at(binding, "schema_path"), source.schema_path)
        self.assertEqual(json_at(binding, "parser"), source.parser)
        self.assertEqual(json_at(binding, "source_kind"), source.source_kind)

    def test_mail_proposals_have_their_own_digest(self) -> None:
        image = "sha256:" + "a" * 64
        proposals = "sha256:" + "b" * 64
        catalog = mail(image, None, proposals)
        self.assertEqual(
            mail(image, BytesIO(catalog.encode()), proposals), catalog
        )
        with self.assertRaises(ValueError):
            mail(image, BytesIO(b"[]"), proposals)
        with self.assertRaises(ValueError):
            mailbox_source(".*", "message")


if __name__ == "__main__":
    unittest.main()
