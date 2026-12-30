"""Exercise the actual SDK client with a synthetic, access-controlled Gateway."""

import unittest
from itertools import permutations
from uuid import UUID

import httpx
from galadril_plugin_clients.instances import InstanceRejected, InstanceSettings
from galadril_plugin_sdk.frontend import BusinessContext
from galadril_plugin_sdk.instances import (
    Assertion,
    DefinitionPin,
    Instance,
    InstanceBody,
    InstanceCommit,
    InstanceContext,
    InstanceDescription,
    InstanceMigration,
    InstanceSchema,
    Property,
    Role,
)
from pydantic import BaseModel, ConfigDict, ValidationError

from migration.law_v1 import (
    Checkpoint,
    Endpoint,
    Transition,
    TransitionRejected,
    check_pin_pair,
)


def uid(n: int) -> str:
    return str(UUID(int=n))


def settings(legacy: bool) -> InstanceSettings:
    prefix = "recours_" if legacy else ""
    return InstanceSettings(
        gateway_url="https://gateway.invalid/graphql",
        actor_id="alice",
        tenant_id="test",
        workspace_id=uid(2),
        capability_id=f"{prefix}contentieux_administratif.algorithm.propose_evidence",
        installation_id=uid(3 if legacy else 4),
        activation_revision=uid(5 if legacy else 6),
        version="0.4.0" if legacy else "0.5.0",
        context=BusinessContext(
            version=1,
            ontology_id="law.socle" if legacy else "law.core",
            roots=("Case", "Exhibit"),
            relations=("CaseExhibits",),
            documents=True,
            max_nodes=64,
        ),
    )


def pin(symbol: str, legacy: bool) -> DefinitionPin:
    return DefinitionPin(
        ontology_id=settings(legacy).context.ontology_id,
        module_version="0.7.0" if legacy else "0.8.0",
        source_revision="original" if legacy else "new",
        generation="a" * 32 if legacy else "b" * 32,
        sha256="d" * 64 if legacy else "e" * 64,
        symbol=symbol,
        kind="relation" if symbol == "CaseExhibits" else "entity",
    )


def record(n: int, symbol: str, body: InstanceBody) -> Instance:
    return Instance(
        tenant_id="test",
        actor_id="alice",
        workspace_id=uid(2),
        installation_id=uid(3),
        instance_id=uid(n),
        revision=n + 2,
        definition=pin(symbol, True),
        body=body,
        state="active",
    )


def fixture() -> tuple[Instance, ...]:
    return (
        record(
            10,
            "Case",
            InstanceBody(
                fields={"title": "Dossier confidentiel law.socle::Case"}
            ),
        ),
        record(
            11,
            "Exhibit",
            InstanceBody(
                fields={"title": "Pièce Ω", "number": "1"},
                documents=("1" * 32,),
                assertions=(Assertion(field="title", document="1" * 32),),
            ),
        ),
        record(
            12,
            "CaseExhibits",
            InstanceBody(roles={"source": (uid(10),), "target": (uid(11),)}),
        ),
    )


class Request(BaseModel):
    operation: str
    symbol: str = ""
    instance_id: str = ""
    model_config = ConfigDict(extra="forbid")


class Query(BaseModel):
    query: str
    variables: dict[str, str]


async def token() -> str:
    return "synthetic"


class TransitionTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.rows = fixture()
        self.denied = ""
        self.calls: list[tuple[str, str]] = []
        self.new_generation = "b" * 32
        self.altered = False
        self.revoke_at = 0
        self.http = httpx.AsyncClient(
            transport=httpx.MockTransport(self.respond)
        )
        self.addAsyncCleanup(self.http.aclose)
        self.bridge = Transition(
            Endpoint(settings(True), self.http, token),
            Endpoint(settings(False), self.http, token),
        )

    def schema(self, symbol: str, legacy: bool) -> InstanceDescription:
        definition = pin(symbol, legacy)
        if not legacy:
            definition = definition.model_copy(
                update={"generation": self.new_generation}
            )
        ontology = definition.ontology_id
        key = f"{ontology}::{symbol}"
        roles = ()
        fields = ("title",) if symbol == "Case" else ("number", "title")
        if definition.kind == "relation":
            fields = ()
            roles = (
                Role(
                    name="source",
                    target=f"{ontology}::Case",
                    minimum=1,
                    maximum=1,
                ),
                Role(
                    name="target",
                    target=f"{ontology}::Exhibit",
                    minimum=1,
                    maximum=1 if self.altered and not legacy else None,
                ),
            )
        return InstanceDescription(
            definition=definition,
            schema=InstanceSchema(
                key=key,
                name=symbol,
                kind=definition.kind,
                properties=tuple(
                    Property(name=name, key=f"{key}.{name}", type_name="String")
                    for name in fields
                ),
                references=tuple(r.target for r in roles),
                roles=roles,
            ),
        )

    def respond(self, request: httpx.Request) -> httpx.Response:
        self.assertEqual(request.headers["authorization"], "Bearer synthetic")
        query = Query.model_validate_json(request.content)
        self.assertTrue(query.query.startswith("query"))
        self.assertIn("pluginContext", query.query)
        variables = query.variables
        op = Request.model_validate_json(variables["request"])
        legacy = variables["version"] == "0.4.0"
        self.assertEqual(variables["workspaceId"], uid(2))
        self.assertEqual(variables["revision"], uid(5 if legacy else 6))
        self.assertEqual(
            variables["capabilityId"], settings(legacy).capability_id
        )
        self.calls.append((variables["revision"], op.operation))
        if self.denied == variables["revision"] or self.revoke_at == len(
            self.calls
        ):
            return httpx.Response(403, content=b"protected error")
        if op.operation == "context":
            self.assertTrue(legacy)
            self.assertEqual(op.instance_id, uid(10))
            result = InstanceContext(
                version=1, instances=self.rows
            ).model_dump_json()
        else:
            self.assertEqual(op.operation, "describe")
            result = self.schema(op.symbol, legacy).model_dump_json(
                by_alias=True
            )
        return httpx.Response(200, json={"data": {"pluginContext": result}})

    async def test_roundtrip_replay_and_new_generation(self) -> None:
        checkpoint = await self.bridge.prepare(uid(10))
        envelope = checkpoint.model_dump_json()
        self.assertNotIn("confidentiel", envelope)
        self.assertNotIn("1" * 32, envelope)
        saved = Checkpoint.model_validate_json(envelope)
        for order in permutations(self.rows):
            self.rows = order
            self.assertEqual(saved, await self.bridge.prepare(uid(10)))
        view = await self.bridge.project(saved)
        self.assertEqual(view.original.instances, fixture())
        self.assertEqual(view.lookup("law.core::CaseExhibits"), (fixture()[2],))
        self.assertEqual(
            view.lookup("law.core::Exhibit")[0].body.assertions,
            fixture()[1].body.assertions,
        )
        self.assertEqual(view.lookup("law.filings::Exhibit"), ())
        self.assertEqual(
            view.checkpoint.entries[1].target, pin("Exhibit", False)
        )
        self.assertEqual(
            view.checkpoint.entries[1].source, pin("Exhibit", True)
        )
        self.assertEqual(len(view.original.instances), 3)
        self.assertEqual(await self.bridge.restore(saved), view.original)
        self.new_generation = "c" * 32
        with self.assertRaises(TransitionRejected):
            await self.bridge.project(saved)
        self.assertEqual(await self.bridge.restore(saved), view.original)

    async def test_denials_rechecked_even_after_success(self) -> None:
        checkpoint = await self.bridge.prepare(uid(10))
        await self.bridge.project(checkpoint)
        for release in (uid(5), uid(6)):
            self.denied = release
            with self.assertRaises(InstanceRejected) as failure:
                await self.bridge.project(checkpoint)
            self.assertNotIn("protected", str(failure.exception))
        self.denied = uid(5)
        with self.assertRaises(InstanceRejected):
            await self.bridge.restore(checkpoint)

    async def test_context_boundaries(self) -> None:
        for field in (
            "actor_id",
            "workspace_id",
            "tenant_id",
            "installation_id",
            "version",
            "capability_id",
        ):
            value = {
                "actor_id": "bob",
                "tenant_id": "other",
                "workspace_id": uid(8),
                "installation_id": uid(3),
                "version": "0.4.0",
                "capability_id": "utils.input.email",
            }[field]
            with (
                self.subTest(field=field),
                self.assertRaises(TransitionRejected),
            ):
                Transition(
                    Endpoint(settings(True), self.http, token),
                    Endpoint(
                        settings(False).model_copy(update={field: value}),
                        self.http,
                        token,
                    ),
                )
        self.assertFalse(self.calls)

    async def test_missing_participants_stale_revisions_and_changed_roles(
        self,
    ) -> None:
        checkpoint = await self.bridge.prepare(uid(10))
        case, exhibit, link = fixture()
        self.rows = (case, link)
        with self.assertRaises(TransitionRejected):
            await self.bridge.prepare(uid(10))
        self.rows = (case, exhibit.model_copy(update={"revision": 33}), link)
        with self.assertRaises(TransitionRejected):
            await self.bridge.restore(checkpoint)
        self.rows = fixture()
        self.altered = True
        with self.assertRaises(TransitionRejected):
            await self.bridge.prepare(uid(10))

    async def test_source_revocation_during_resolution_and_recovery(
        self,
    ) -> None:
        checkpoint = await self.bridge.prepare(uid(10))
        self.revoke_at = 2 * len(self.calls)
        with self.assertRaises(InstanceRejected):
            await self.bridge.project(checkpoint)
        self.assertEqual(self.calls[-1], (uid(5), "context"))
        self.assertEqual(
            (await self.bridge.project(checkpoint)).original.instances,
            fixture(),
        )

    async def test_activation_rotation_is_not_silently_adopted(self) -> None:
        checkpoint = await self.bridge.prepare(uid(10))
        rotated = Transition(
            Endpoint(settings(True), self.http, token),
            Endpoint(
                settings(False).model_copy(
                    update={"activation_revision": uid(908)}
                ),
                self.http,
                token,
            ),
        )
        self.calls.clear()
        with self.assertRaises(TransitionRejected):
            await rotated.project(checkpoint)
        self.assertFalse(self.calls)

    async def test_isolated_legacy_profile_sends_no_data_to_the_new_gateway(
        self,
    ) -> None:
        async def new_credential() -> str:
            return "separate"

        def destination(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.host, "other.invalid")
            self.assertEqual(
                request.headers["authorization"], "Bearer separate"
            )
            query = Query.model_validate_json(request.content)
            operation = Request.model_validate_json(query.variables["request"])
            self.assertEqual(operation.operation, "describe")
            self.assertFalse(operation.instance_id)
            self.assertNotIn(b"confidentiel", request.content)
            schema = self.schema(operation.symbol, False)
            return httpx.Response(
                200,
                json={
                    "data": {
                        "pluginContext": schema.model_dump_json(by_alias=True)
                    }
                },
            )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(destination)
        ) as http:
            alternative = settings(False).model_copy(
                update={"gateway_url": "https://other.invalid/graphql"}
            )
            transition = Transition(
                Endpoint(settings(True), self.http, token),
                Endpoint(alternative, http, new_credential),
            )
            checkpoint = await transition.prepare(uid(10))
            self.assertEqual(
                (await transition.project(checkpoint)).original.instances,
                fixture(),
            )
            with self.assertRaises(TransitionRejected):
                await self.bridge.project(checkpoint)

    async def test_wrong_namespace_in_gateway_projection(self) -> None:
        for field in (
            "tenant_id",
            "actor_id",
            "installation_id",
            "workspace_id",
        ):
            self.rows = tuple(
                row.model_copy(update={field: uid(95)}) for row in fixture()
            )
            with self.subTest(field=field), self.assertRaises(InstanceRejected):
                await self.bridge.prepare(uid(10))

    async def test_wrong_endpoint_type_and_missing_role(self) -> None:
        case, exhibit, link = fixture()
        for roles in (
            {"source": (uid(11),), "target": (uid(10),)},
            {"source": (uid(10),)},
        ):
            self.rows = (
                case,
                exhibit,
                link.model_copy(update={"body": InstanceBody(roles=roles)}),
            )
            with self.assertRaises(TransitionRejected):
                await self.bridge.prepare(uid(10))


class PinTest(unittest.TestCase):
    def test_native_in_place_migration_is_forbidden_by_sdk(self) -> None:
        case = fixture()[0]
        replacement = InstanceCommit(
            instance_id=case.instance_id,
            request_id=uid(28),
            expected_revision=case.revision,
            definition=pin("Case", False),
            migrate_from=case.definition,
            body=case.body,
        )
        with self.assertRaises(ValidationError):
            InstanceMigration(replacements=(replacement,))

    def test_only_exact_module_pairs_and_symbols_are_recognized(self) -> None:
        samples = (
            ("socle", "0.7.0", "core", "Case"),
            ("ecritures", "0.6.0", "filings", "Filing"),
            ("moyens", "0.5.0", "arguments", "Plea"),
            ("preuves", "0.5.0", "evidence", "Document"),
            ("contentieux", "0.5.0", "litigation", "ProceduralEvent"),
            ("administratif", "0.6.0", "administratif", "Proceeding"),
            ("penal", "0.5.0", "penal", "Proceeding"),
            ("judiciaire", "0.5.0", "judiciaire", "Proceeding"),
            (
                "correspondence",
                "1.1.0",
                "correspondence",
                "CommunicationEvidence",
            ),
        )
        for before, version, after, symbol in samples:
            old = pin(symbol, True).model_copy(
                update={
                    "ontology_id": "law." + before,
                    "module_version": version,
                }
            )
            new = pin(symbol, False).model_copy(
                update={
                    "ontology_id": "law." + after,
                    "module_version": "1.2.0"
                    if after == "correspondence"
                    else "0.8.0",
                }
            )
            check_pin_pair(old, new)
            for field, value in (
                ("module_version", "0.0.1"),
                ("ontology_id", "law.missing"),
                ("generation", old.generation),
                ("sha256", old.sha256),
                ("kind", "relation"),
                ("symbol", "Other"),
            ):
                with (
                    self.subTest(module=before, field=field),
                    self.assertRaises(TransitionRejected),
                ):
                    check_pin_pair(old, new.model_copy(update={field: value}))


if __name__ == "__main__":
    unittest.main()
