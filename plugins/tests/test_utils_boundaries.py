"""Bound the message parser, directory sessions and account-local search."""

import unittest
from unittest.mock import patch

from galadril_plugins.utils.connectors.mime import parse_message
from galadril_plugins.utils.directory import contacts
from galadril_plugins.utils.errors import MailError
from galadril_plugins.utils.models import Credentials
from galadril_plugins.utils.outgoing.signature import SignatureParser
from galadril_plugins.utils.related_mail import (
    SearchableMail,
    rank_related_mail,
)


class MailBoundaries(unittest.TestCase):
    def test_unlabelled_binary_is_not_message_text(self) -> None:
        message = parse_message(
            b"Content-Type: application/octet-stream\r\n\r\nprivate"
        )
        self.assertEqual(message.body, "")

    def test_decoded_bytes_must_match_parser_contract_and_quota(self) -> None:
        for payload, reason in (
            ("text", "Invalid MIME"),
            (b"x" * 17, "Decoded message"),
        ):
            with (
                patch(
                    "galadril_plugins.utils.connectors.mime.MAX_MESSAGE_BYTES",
                    16,
                ),
                patch(
                    "email.message.EmailMessage.get_payload",
                    return_value=payload,
                ),
                self.assertRaisesRegex(MailError, reason),
            ):
                parse_message(b"\r\nmsg")

    def test_expansion_needs_two_terms_and_threads_do_not_escape_scope(
        self,
    ) -> None:
        messages = {
            "direct": SearchableMail("alpha bravo", "same"),
            "reply": SearchableMail("nothing", "same"),
            "related": SearchableMail("charlie delta", "other"),
            "insufficient": SearchableMail("charlie", ""),
            "silent": SearchableMail("no", "unmatched"),
            "other": SearchableMail("no", "unmatched"),
        }
        library = {"reference": "alpha bravo charlie delta no new"}
        for query in ("", "  "):
            self.assertEqual(
                rank_related_mail(messages, library, query, threads=True), []
            )
        self.assertEqual(
            rank_related_mail({}, library, "alpha", threads=True), []
        )
        for docs in ({}, {"unrelated": "charlie delta"}):
            self.assertEqual(
                rank_related_mail(messages, docs, "alpha bravo", threads=False),
                ["direct"],
            )
        self.assertEqual(
            rank_related_mail(messages, library, "alpha bravo", threads=False),
            ["direct", "related"],
        )
        self.assertCountEqual(
            rank_related_mail(messages, library, "alpha bravo", threads=True),
            ["direct", "reply", "related"],
        )
        self.assertEqual(
            rank_related_mail(messages, {}, "delta", threads=True), ["related"]
        )

    def test_mime_rejects_oversize_and_wide_trees_before_delivery(self) -> None:
        with patch(
            "galadril_plugins.utils.connectors.mime.MAX_MESSAGE_BYTES", 12
        ):
            with self.assertRaisesRegex(MailError, "exceeds size limit"):
                parse_message(b"x" * 13)
        with self.assertRaisesRegex(MailError, "text exceeds"):
            parse_message(b"\r\n" + b"x" * (1024 * 1024 + 1))
        for count, disposition, expected in (
            (129, b"inline", "complexity"),
            (33, b"attachment", "Attachment count"),
        ):
            part = (
                b"--part\r\nContent-Disposition: "
                + disposition
                + b"\r\n\r\na\r\n"
            )
            raw = (
                b"Content-Type: multipart/mixed; boundary=part\r\n\r\n"
                + part * count
                + b"--part--\r\n"
            )
            with self.assertRaisesRegex(MailError, expected):
                parse_message(raw)

    def test_signature_navigation_cannot_inject_attributes(self) -> None:
        parser = SignatureParser()
        parser.feed(
            '<a href="javascript:bad">X</a><a href="mailto:test@example.org">Y</a>'
            '<ol start="002"><li>A</li></ol><ol start="-2"><li>B</li></ol>'
        )
        parser.close()
        rendered = "".join(parser.parts)
        self.assertNotIn("javascript", rendered)
        self.assertIn('rel="noreferrer noopener"', rendered)
        self.assertIn('<ol start="2">', rendered)
        self.assertNotIn('start="-2"', rendered)

    def test_ephemeral_directory_session_is_closed_even_on_failure(
        self,
    ) -> None:
        directory = contacts.ZimbraDirectory(
            providers={"example.org": "directory.example.org"}
        )
        credentials = Credentials.model_validate(
            {"username": "user", "password": "fixture"}
        )
        address = "user@example.org"
        with self.assertRaisesRegex(MailError, "CONTACTS_UNAVAILABLE"):
            directory.search("user@unknown.example", credentials, "query")
        for invalid in ("a", "hello\nworld"):
            with self.assertRaisesRegex(MailError, "Invalid contact query"):
                directory.search(address, credentials, invalid)
        auth = b'<AuthResponse xmlns="urn:zimbraAccount"><authToken>fixture</authToken></AuthResponse>'
        result = b'<AutoCompleteResponse xmlns="urn:zimbraMail"><match email="user@example.org"/></AutoCompleteResponse>'
        for success in (True, False):
            with (
                patch.object(contacts.DirectoryHTTPS, "close") as connection,
                patch.object(
                    contacts,
                    "_call",
                    side_effect=[auth, result if success else OSError(), b""],
                ) as calls,
            ):
                if success:
                    page = directory.search(address, credentials, "query")
                    self.assertEqual(
                        [item.email for item in page.items], [address]
                    )
                else:
                    with self.assertRaisesRegex(
                        MailError, "CONTACTS_UNAVAILABLE"
                    ):
                        directory.search(address, credentials, "query")
                self.assertEqual(calls.call_count, 3)
                connection.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
