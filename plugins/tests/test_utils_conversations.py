"""Exercise related conversation retrieval through the actual encrypted store."""

import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path

from galadril_plugins.utils.connectors.mime import parse_message
from galadril_plugins.utils.models import (
    ConnectionInput,
    Credentials,
    MailMessage,
    Principal,
)
from galadril_plugins.utils.store import MailError, MailStore
from pydantic import JsonValue, SecretStr

from plugins.tests.json_assertions import json_at


def envelope(
    key: str,
    subject: str = "",
    body: str = "",
    *,
    sender: str = "",
    to: str = "owner@example.org",
    cc: str = "",
    root: str = "",
) -> MailMessage:
    """Supply independently observed MIME envelopes without implicit thread grouping."""
    mail = EmailMessage()
    mail["Subject"] = subject
    mail["Message-ID"] = f"<{key}@sample.test>"
    mail["From"] = sender or f"{key}@sample.test"
    mail["To"] = to
    if cc:
        mail["Cc"] = cc
    if root:
        mail["References"] = f"<{root}@sample.test>"
    mail.set_content(body)
    return parse_message(mail.as_bytes())


class ConversationSearch(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = MailStore(
            Path(directory.name) / "mail.db", {"one": bytes(range(32))}, "one"
        )
        self.actor = Principal(tenant="tenant", user="reader")
        self.account = self.create("owner")
        self.uid = 0

    def create(self, name: str) -> str:
        value = self.store.create(
            self.actor,
            ConnectionInput(
                name=name,
                address=f"{name}@example.org",
                imap_host="imap.example.org",
                smtp_host="smtp.example.org",
            ),
            Credentials(username="test", password=SecretStr("local")),
        )
        return json_at(value, "id", expected=str)

    def put(self, msg: MailMessage, account: str = "") -> None:
        self.uid += 1
        self.store.record_message(
            self.actor, account or self.account, "INBOX", 1, self.uid, msg
        )

    def search(
        self, query: str = "quartz", before: int = 0
    ) -> dict[str, JsonValue]:
        return self.store.message_page(
            self.actor, self.account, query=query, before=before
        )

    def matches(self, page: dict[str, JsonValue]) -> dict[str, str]:
        items = page["items"]
        if not isinstance(items, list):
            raise TypeError("Expected page")
        return {
            json_at(row, "message", "message_id", expected=str).split("@")[0][
                1:
            ]: json_at(row, "match_kind", expected=str)
            for row in items
        }

    def test_find_hidden_conversations_without_recursively_expanding(
        self,
    ) -> None:
        self.put(envelope("primary", "Quartz Églantine", "cobalt ardoise"))
        self.put(envelope("sibling", body="mistral corail", root="primary"))
        self.put(envelope("subject", "Cobalt ardoise"))
        self.put(envelope("body", body="eglantine ardoise granit rubis"))
        self.put(envelope("fromreply", "Mistral", "corail"))
        self.put(envelope("recursive", "Granit", "rubis"))
        self.put(envelope("lone", "Cobalt"))
        self.put(envelope("quoted", body="D'accord\n> cobalt ardoise"))
        page = self.search()
        matches = self.matches(page)
        self.assertEqual(next(iter(matches)), "primary")
        self.assertEqual(
            matches,
            {
                "primary": "direct",
                "sibling": "thread",
                "body": "vocabulary",
                "subject": "vocabulary",
                "fromreply": "vocabulary",
            },
        )

    def test_sender_to_and_cc_are_addresses_not_domain_or_display_name(
        self,
    ) -> None:
        self.put(
            envelope(
                "primary",
                body="quartz",
                sender="Bea <bee@example.net>",
                to="opal@example.net",
                cc="ivy@example.net",
            )
        )
        self.put(envelope("bycc", cc="bee@example.net"))
        self.put(envelope("byto", to="ivy@example.net"))
        self.put(envelope("bysender", sender="opal@example.net"))
        self.put(envelope("unrelated", sender="Bea <else@example.net>"))
        self.put(envelope("another"))
        self.put(envelope("outsider"))
        self.put(envelope("final"))
        self.assertEqual(
            self.matches(self.search()),
            {
                "primary": "direct",
                "bycc": "participant",
                "byto": "participant",
                "bysender": "participant",
            },
        )
        self.assertEqual(
            self.matches(self.search("ivy@example.net"))["byto"], "direct"
        )

    def test_no_expansion_from_shared_inbox_or_broadcast(self) -> None:
        for i in range(10):
            self.put(
                envelope(
                    f"m{i}",
                    "quartz" if not i else "",
                    "bonjour merci document commun",
                    cc="list@example.net",
                )
            )
        self.assertEqual(self.matches(self.search()), {"m0": "direct"})

    def test_two_pages_cover_either_anchor_order_and_keep_the_cursor(
        self,
    ) -> None:
        self.put(envelope("old", "Quartz", "topaze cobalt"))
        self.put(envelope("oldrelated", "indigo", "ambre"))
        for i in range(25):
            self.put(envelope(f"unrelated{i}"))
        self.put(envelope("newrelated", "topaze cobalt"))
        self.put(envelope("new", "indigo", "Quartz ambre"))
        page = self.search()
        self.assertEqual(
            self.matches(page), {"new": "direct", "newrelated": "vocabulary"}
        )
        other = self.search(before=json_at(page, "next_before", expected=int))
        self.assertEqual(
            self.matches(other), {"old": "direct", "oldrelated": "vocabulary"}
        )
        self.assertEqual(other["next_before"], 0)

    def test_other_accounts_cannot_supply_a_bridge_and_access_is_rechecked(
        self,
    ) -> None:
        self.put(
            envelope("private", "quartz", "topaze cobalt"), self.create("other")
        )
        self.put(envelope("visible", "topaze", "cobalt"))
        self.assertEqual(self.matches(self.search()), {})
        self.put(envelope("anchor", "quartz", "topaze cobalt"))
        viewer = Principal(tenant="tenant", user="viewer")
        self.store.grant(self.actor, self.account, viewer.user, ("read",))
        self.assertEqual(
            len(
                self.matches(
                    self.store.message_page(
                        viewer, self.account, query="quartz"
                    )
                )
            ),
            2,
        )
        self.store.grant(self.actor, self.account, viewer.user, ())
        for denied in (viewer, Principal(tenant="foreign", user="reader")):
            with self.assertRaises(MailError):
                self.store.message_page(denied, self.account, query="quartz")

    def test_scoped_ranker_uses_direct_seeds_before_indirect_scores(
        self,
    ) -> None:
        from galadril_plugins.utils.related_mail import (
            SearchableMail,
            rank_related_mail,
        )

        rows = [
            envelope(
                "primary", "quartz", "cobalt topaze", cc="opal@example.net"
            ),
            envelope("hidden", "cobalt", "topaze granit indigo"),
            envelope("person", sender="opal@example.net"),
            envelope("second", "granit indigo"),
            envelope("foreignreply", "unrelated", root="hidden"),
            envelope("document", "orchid invoice lilac clover"),
            envelope("third", "lilac clover"),
            envelope("mixed", "cobalt", cc="opal@example.net"),
        ]
        data = {
            str(i): SearchableMail.from_message(
                m, text=(m.subject + " " + m.body).strip()
            )
            for i, m in enumerate(rows)
        }
        library = {"a": "quartz orchid invoice"}
        self.assertEqual(
            rank_related_mail(data, library, "quartz", threads=False),
            ["0", "5"],
        )
        self.assertCountEqual(
            rank_related_mail(data, library, "quartz", threads=True),
            ["0", "1", "5"],
        )
        del data["2"]
        expected = rank_related_mail(data, library, "quartz", threads=True)
        self.assertEqual(expected[0], "0")
        self.assertCountEqual(expected, ["0", "1", "5", "7"])
        self.assertEqual(
            rank_related_mail(
                dict(reversed(list(data.items()))),
                library,
                "quartz",
                threads=True,
            ),
            expected,
        )
        del data["0"]
        self.assertEqual(
            rank_related_mail(data, {}, "quartz", threads=True), []
        )

    def test_distinct_anchors_never_pool_unrelated_words(self) -> None:
        self.put(envelope("primary", "Quartz", "topaze"))
        self.put(envelope("different", "Quartz", "ambre"))
        self.put(envelope("unrelated", "topaze", "ambre"))
        self.assertEqual(
            self.matches(self.search()),
            {"primary": "direct", "different": "direct"},
        )

    def test_recipient_query_can_seed_a_topic_without_propagating_a_domain(
        self,
    ) -> None:
        self.put(envelope("primary", "Santal", "grenade", cc="ivy@example.org"))
        self.put(envelope("hidden", body="Santal grenade"))
        self.put(envelope("other", "Sans lien", cc="eva@example.org"))
        self.assertEqual(
            self.matches(self.search("ivy@example.org")),
            {"primary": "direct", "hidden": "vocabulary"},
        )

    def test_no_expansion_from_a_quote_or_an_excluded_older_mail(self) -> None:
        self.put(envelope("primary", body="> quartz amande kiwi"))
        self.put(envelope("other", body="amande kiwi"))
        self.assertEqual(self.matches(self.search()), {"primary": "direct"})
        self.put(
            envelope("old", "Quartz", "amande kiwi").model_copy(
                update={"historical": True}
            )
        )
        rows = self.store.messages(
            self.actor, self.account, include_history=False, query="quartz"
        )
        self.assertEqual(len(rows), 1)

    def test_window_limit_does_not_change_direct_matches_or_skip_rows(
        self,
    ) -> None:
        for i in range(160):
            self.put(envelope(f"n{i}", "quartz" if i in (0, 159) else ""))
        first = self.search()
        self.assertTrue(first["related_limited"])
        matched = list(self.matches(first))
        while cursor := json_at(first, "next_before", expected=int):
            first = self.search(before=cursor)
            matched.extend(self.matches(first))
        self.assertEqual(matched, ["n159", "n0"])

    def test_revocation_before_delivery_stops_an_active_search(self) -> None:
        from unittest.mock import patch

        from galadril_plugins.utils.conversation_search import (
            MailboxWindow,
            RelatedHit,
        )

        viewer = Principal(tenant="tenant", user="guest")
        self.store.grant(self.actor, self.account, viewer.user, ("read",))
        self.put(envelope("primary", "quartz", "topaze cobalt"))
        self.put(envelope("hidden", body="topaze cobalt"))
        original = MailboxWindow.related

        def withdraw(window: MailboxWindow) -> dict[str, RelatedHit]:
            self.store.grant(self.actor, self.account, viewer.user, ())
            return original(window)

        with (
            patch.object(MailboxWindow, "related", withdraw),
            self.assertRaisesRegex(MailError, "FORBIDDEN"),
        ):
            self.store.message_page(viewer, self.account, query="quartz")

    def test_no_query_fragment_or_quoted_text_can_seed_an_unrelated_search(
        self,
    ) -> None:
        self.put(envelope("primary", "quartz", "topaze cobalt"))
        self.put(envelope("hidden", body="topaze cobalt"))
        for query in (
            "quartz 8399",
            "quartz xy",
            "quartz xyz@example.org",
            "quartz bonjour",
        ):
            self.assertEqual(self.matches(self.search(query)), {})

        self.put(envelope("compound", "Quartz bonjour", "ambre corail"))
        self.put(envelope("sibling", "ambre corail"))
        self.assertEqual(
            self.matches(self.search("quartz bonjour")),
            {
                "compound": "direct",
                "sibling": "vocabulary",
            },
        )

    def test_mixed_and_recipient_only_reasons_and_preview_boundaries(
        self,
    ) -> None:
        self.put(
            envelope(
                "primary",
                "quartz",
                "ambre",
                to="ivy@example.org",
                cc="opal@example.org",
            )
        )
        self.put(envelope("peer", body="ambre", sender="ivy@example.org"))
        self.put(envelope("contact", cc="opal@example.org"))
        for i in range(6):
            self.put(envelope(f"unused{i}"))
        self.assertEqual(
            self.matches(self.search()),
            {"primary": "direct", "peer": "mixed", "contact": "participant"},
        )
        page = self.search(query="")
        self.assertNotIn("match_kind", str(page))
        self.assertFalse(page["related_limited"])

    def test_scoped_ranker_uses_the_recipient_as_a_seed_only_for_a_matching_name(
        self,
    ) -> None:
        from galadril_plugins.utils.related_mail import (
            SearchableMail,
            rank_related_mail,
        )

        rows = {
            "direct": SearchableMail.from_message(
                envelope("a", "iris", "pollen", cc="mango@example.net"),
                text="mango example net iris pollen",
            ),
            "hidden": SearchableMail.from_message(
                envelope("b", "iris", "pollen"), text="iris pollen"
            ),
        }
        for query in ("mango", "mango example net"):
            self.assertEqual(
                rank_related_mail(rows, {}, query, threads=True),
                ["direct", "hidden"],
            )
        self.assertEqual(
            rank_related_mail(rows, {}, "example net", threads=True), ["direct"]
        )


if __name__ == "__main__":
    unittest.main()
