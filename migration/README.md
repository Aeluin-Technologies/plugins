# Law transition v1

The version pairs below are frozen for the v1 rehearsal. For new procedural
receipts, use the [current Law manifests](../plugins/law/src/galadril_plugins/law/ontologies/README.md)
with law.core 0.10.0, compatible dependent publications and, if selected,
law.correspondence 1.4.0. Keep historical 0.8.0 and 0.9.0 views on their
existing pins. For the distinct 0.9.0 to 0.10.0 transition, use the
[linked proceedings migration planner](../plugins/law/src/galadril_plugins/law/link_migration.py)
only after review of fresh, authorized heads. Rollback requires new request
IDs and a compatible shape. Retain the current generation if reversal would
discard links, work documents, joinder findings or other provenance.

A bridge checkpoint for one generation cannot authorize another.
Do not infer hearing history or private review fields from older free text.

Use a fresh canonical installation by default. There is no production
installation to migrate. No historical profile, second environment or
compatibility service is required. The active authority profile 1.0.3
contains the new module identities only.

The following optional transition is for historical fixtures in an
authorized non-production qualification run. The host helper [law_v1.py](law_v1.py) indexes an authorized historical
neighborhood by the new qualified symbol names. Each lookup returns the
original SDK instances with their original definition, installation,
tenant, namespace, workspace, revision, documents, assertions and directed
roles. It never writes records, issues credentials or copies access grants.
It runs outside the plugin distributions, model tools and workers.

## Why keep two installations?

Registry checks the business ontology ID when transferring an installation
to a replacement version. The linked Gateway migration and SDK
`InstanceMigration` preserve the ontology ID, symbol and kind inside a
single installation. A change from `law.socle` to `law.core` therefore
cannot use either operation. The administrative capability also changes
identity. A fresh activation starts a different namespace. Releasing a
plugin does not move previous records or vault entries.

Review the host contracts in Galadril at
`platform/registry/src/domain/activation.rs`,
`platform/plugin_sdk/src/galadril_plugin_sdk/instances.py`,
`services/gateway/src/application/usecases/instances/read.rs`,
`docs/src/architecture/plugin-installation.md` and
`docs/src/architecture/plugin-migrations.md`.

## Release and publication plan

| Previous publication | Reviewed destination |
| --- | --- |
| law.socle 0.7.0 | law.core 0.8.0 |
| law.ecritures 0.6.0 | law.filings 0.8.0 |
| law.moyens 0.5.0 | law.arguments 0.8.0 |
| law.preuves 0.5.0 | law.evidence 0.8.0 |
| law.contentieux 0.5.0 | law.litigation 0.8.0 |
| law.administratif 0.6.0 | law.administratif 0.8.0 |
| law.judiciaire 0.5.0 | law.judiciaire 0.8.0 |
| law.penal 0.5.0 | law.penal 0.8.0 |
| law.correspondence 1.1.0 | law.correspondence 1.2.0 |

The following steps apply only to an authorized rehearsal with historical
fixtures. For a fresh installation, apply the dependency order in step 2
to the active manifests above.

1. Inventory the synthetic tenant and workspace with the authorized operator.
   Record the capabilities, durable installation IDs, activation revisions,
   package digests, dependencies, revision and generation pins, pipeline
   deployments, retention periods and current authorizations. Preserve the
   original installation, policy, approvals, vault, ledger and audit trail.
   Do not retire a required generation. A retired pin cannot reopen its
   archive. A new compiler or authority fingerprint can also invalidate
   earlier archives. Profile 1.0.3 cannot reopen a 1.0.2 archive. The
   synthetic HTTP test exercises both sides independently without running
   another environment. Never bypass current authorization or serve data
   from an offline snapshot to recover reads.
2. With separate operator approval, provision the 0.5.0 releases in an
   independently authorized destination. Pin `law` 0.5.0 for both
   `contentieux_administratif` and `contentieux_judiciaire`.
   Follow Registry's ownership, validation, publication CAS and activation
   checks. Publish the five generic modules in table order before their
   dependents. Optional correspondence additionally requires Utils 1.1.0
   and its active imported modules. Treat unchanged module IDs as new
   publications too. Publishing them into the old environment could fence
   an old consumer. Multiple publications are separate transactions.
3. Review the tenant, source revision, generation, archive digest and
   symbol for each authorized binding. `check_pin_pair(old, new)` checks
   the table, symbol and kind for SDK definition pairs. It requires a
   different generation and archive digest. It does not resolve permissions,
   convert ESKG references or assert full semantic equivalence. Preserve
   immutable graph references, historical receipts and deployed revisions.
   Prepare separate pipeline drafts with freshly admitted destination
   bindings. Do not copy relation grants, approval digests or vault handles.
4. Use the transition below for the two business contexts backed by
   Law foundations. Other modules are independent published schemas.
   A same-name symbol there does not refer to a workspace instance.
   Decide on cutover only after reviewing all relevant contexts, missing
   endpoints, grants, retention and deployment dependencies. When an
   existing case requires write continuity across namespaces, keep it
   under its original authority. Cross-installation writes remain unsupported.

## Optional qualification adapter

Supply each `Endpoint` from trusted host configuration. Resolve the live
activation revision separately from the durable installation ID. Verify
that both clients authenticate the same subject and tenant and map
the workspace identically. Keep TLS verification enabled. Use separate
credential providers and HTTP clients for distinct deployments. Allow
only the reviewed schema names to reach the destination. Never obtain a
URL or credentials from the model or the checkpoint.

The supported source and destination selectors are
`law.algorithm.open_case` at versions 0.4.0 and 0.5.0, or
`recours_contentieux_administratif.algorithm.propose_evidence` 0.4.0
and `contentieux_administratif.algorithm.propose_evidence` 0.5.0.
The helper uses only authenticated `pluginContext` reads. Gateway retains
responsibility for all document, object, release and metadata access.

```python
from migration.law_v1 import Checkpoint, Endpoint, Transition

bridge = Transition(
    Endpoint(old_settings, old_http, old_token_provider),
    Endpoint(new_settings, new_http, new_token_provider),
)
checkpoint = await bridge.prepare(case_id)
# Have an authorized operator review the inventory and pins.
# Protect checkpoint.model_dump_json() under the original data policy.
reviewed = Checkpoint.model_validate_json(reviewed_checkpoint_json)
view = await bridge.project(reviewed)
historical_links = view.lookup("law.core::CaseExhibits")
# Leaving the compatibility view requires fresh source authorization.
original = await bridge.restore(reviewed)
```

A checkpoint contains IDs, revisions, definitions and configuration
fingerprints. Treat it as sensitive. Store it only in the trusted host's
integrity-protected review mechanism. It contains no instance bodies,
document list, vault values or authorization decision. Resume after an
interruption by presenting the identical reviewed checkpoint. Each
projection reloads the source context, resolves metadata on both sides,
checks role types and cardinalities, and rereads the source before
returning. Row order is canonical. Retries create no instances.

This is a bounded direct neighborhood of at most 64 instances, subject
to the lower deployment limits. It is not a complete case export.
Inventory other roots separately. Never infer absence of an inaccessible
link. Each view is a short-lived human-facing read under the original
authority. Do not cache, log, feed to a model or submit its records to the
destination. Discard it after use. There is no distributed read lock across
the endpoints. Reopen for each use. A denial, timeout, malformed reply,
missing role endpoint or changed pin stops projection. Investigate changed
coordinates and seek fresh review. Never widen access or retry against an
unreviewed endpoint. The original source can be reopened if still
authorized and unchanged even if the destination is unavailable.

## Verification

Run `uv run --no-sync python -m unittest migration.test_law_v1`,
`uv run --no-sync basedpyright migration`, and the BuildBuddy test
`//migration:test_law_v1`. The tests use the pinned SDK and HTTP client
with synthetic HTTP responses. They do not publish, activate or qualify a
live tenant.
