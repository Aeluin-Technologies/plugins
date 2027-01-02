# Utils communications

Utils ships one distribution. Incoming mail, replies and delivery share the
mailbox identity, authorization, message lineage and connector lifecycle.
The [manifest](src/galadril_plugins/utils/plugin.json) describes the release.
No business plugin dependency is needed.

| Context | Responsibility |
| --- | --- |
| [Accounts](src/galadril_plugins/utils/accounts) | Discovery, onboarding, delegated login, GOL configuration and migration |
| [Connectors](src/galadril_plugins/utils/connectors) | DNS admission, TLS, scoped authentication, MIME and protocol adapters |
| [Synchronization](src/galadril_plugins/utils/sync) | IMAP checkpoints, deduplication, authorized ingestion and GOL publication |
| [Directory](src/galadril_plugins/utils/directory) | Correspondent lookup under independent mailbox rights |
| [Outgoing](src/galadril_plugins/utils/outgoing) | Draft constraints, signatures and delivery observations |
| [Pipelines](src/galadril_plugins/utils/pipelines) | Bounded transformations and proposal contracts |
| [Ontologies](src/galadril_plugins/utils/ontologies) | Mailbox, message, observation and delivery semantics |

The existing service composes these contexts. The SQLite adapter still owns
operational history, encrypted payloads, response workflows and delivery
claims. The managed connector uses GOL as its account configuration authority.
It stores only a namespace marker in the former local credential column.
The [legacy configuration](../../docs/src/operations/utils_email.md) remains
available on separate volumes for accounts awaiting qualification.

## Managed deployment

1. Approve the exact release and its business context. Activate it, publish
   the GOL package and arrange the account and source permissions through
   the trusted host. Reserve a UUID for the mailbox. Installation alone grants
   neither account access nor permission to send mail.
2. Enroll a password login through the owner's
   [vault](https://github.com/Aeluin-Technologies/Galadril/blob/main/docs/src/architecture/plugin-vault.md) using the
   `mailbox_credential` slot and the account UUID as resource. The UTF-8
   value is a JSON object with `username`, `password` and `auth` set to
   `password`. Use a private enrollment client such as
   `GatewayInstances.enroll_credential`. Keep that value out of the editor,
   plugin manifest, command arguments, telemetry and any tool or prompt.
3. Create a `MailboxAccount` with that UUID, its lowercase compact hexadecimal
   form as `account_id`, ordinary connection settings, `auth` set to
   `password`, and the returned reference and revision. The trusted host can
   use `Mailbox.body()` to serialize settings with canonical decimal integers.
   After credential rotation, commit the new handle at the current GOL revision.
   A stale handle must fail until both updates agree.
4. Configure the private credential bridge for the exact tenant, user,
   workspace, resource, slot, workload and destinations. Use `synchronize`
   for the IMAP host and port and `submit` for SMTP. Use a separate workload
   key and client identity. Never mount either in Scribe or proposal workers.
5. Set `UTILS_MAILBOX_FILE` on a dedicated worker with an empty database or
   a verified migration target. Continue to provide the worker's existing
   keyring for message state, the extension service key and the explicitly
   authorized ingestion configuration. The managed worker accepts a single
   personal mailbox. Run one worker per independent deployment.

The private file follows
[MailboxDeployment](src/galadril_plugins/utils/accounts/deployment.py).
Its `settings` field uses the public
[InstanceSettings contract](https://github.com/Aeluin-Technologies/Galadril/blob/main/platform/plugin_sdk/README.md). Include
the exact approved context, HTTPS GraphQL URL, authenticated tenant and
actor, capability `utils.input.email`, version, durable installation ID,
current activation revision and workspace ID. Set `account_id` to the
hyphenated account UUID. Set `token_file` to the rotating owner delegation
and `workload_key_file` to the independent credential key. For the required private mutual TLS listener
configure `bridge` with `origin`, `ca_file`, `certificate_file` and
`private_key_file`. Use a different origin from the public GraphQL service. Configure the
Gateway workload region and exact credential grants as specified in the vault guide. Set `publish_messages` to true only
after authorizing the [publication policy](../../docs/plugins/email-pipelines.md).

The worker checks the live GOL scope before using connector state. An older
revision, different installation, different workspace, address, IMAP server
or initial collection policy cannot replace an existing checkpoint. A changed
revision invalidates pending draft approvals. Host authentication runs on the
existing TLS socket after network admission and pins both the account and
credential revision. Login denial never opens the legacy credential path.
The extension HTTP route retains its ingestion allowlist. The SMTP adapter
does not give a plugin or model a new send operation.

## Moving a private account

The trusted operator can call
[AccountImport](src/galadril_plugins/utils/accounts/migration.py) from a
private maintenance process. Stop collection, settle pending drafts and
ingestion, and use a standalone offline SQLite backup without a WAL or
journal. Record the original account ID, reserve a new authorized GOL ID and enroll
the credential separately for the destination ID. Update account selectors
in pipeline configurations before resuming collection.
The import never reads the old credential column.

1. Call `AccountImport.inspect(snapshot, deployment, revision, handle, source_id=original_uuid)`
   outside the event loop. Review the ordinary configuration, folder
   cursors and historical boundaries. The import rejects shared accounts,
   stale revisions, mismatched owners and outstanding work.
2. Prepare a new empty `ConnectorStore`. Review the current definition from
   `deployment.gateway(http).describe("MailboxAccount")` and retain the
   request UUID for retries. Use a dedicated authenticated client.
3. Call `await plan.publish(http, definition, request_id, target)`. It commits
   a create at revision zero, reads the saved record back and installs the
   verified projection and checkpoints in one local transaction. Compare
   cursor values with the plan before starting the new worker.
4. If interrupted, reconcile the original request and check the target
   before retrying. GOL and SQLite do not share a transaction. Replay only
   the identical command against the same deployment. An occupied target
   rejects bootstrap. Preserve the source backup under its retention policy.

Historical messages, tracking, delivery records and drafts remain in the
original store. The import does not replay history, grant access, or migrate
OAuth refresh tokens. OAuth, shared mailbox ACLs and directory lookup still
use the legacy deployment. Do not start both collectors on the same mailbox.

## Verification

The BuildBuddy targets `//:test_utils_accounts` and
`//:test_utils_e2e` cover an offline SQLite migration with a
simulated Gateway, namespace and revision rejection, network denial before
credential use and local TLS protocol fixtures. The fixture login adapter
records operation and revision bindings. Full Gateway, credential workload
and provider qualification requires a separate deployment.

## Receipt and ingestion boundaries

An enabled account is synchronized over read-only IMAP at its configured
interval (120 seconds by default). A folder checkpoint records UIDVALIDITY
and the last UID. The initial setting selects historical or new arrivals.
A manual sync still requires live authorization. The deployed receiving
service does not need SMTP to collect mail.

Automatic collection and downstream ingestion are separate decisions. With
ingestion enabled or a matching pipeline, the connector uploads attachments
as secondary resources before submitting the primary JSON envelope through
the delegated Gateway client. The path in the approval, source definition,
manifest and deployment mounts is `schemas/avro/email.avsc`. The SDK archive
directory is a build input only.

A completion receipt binds the staged object to a tenant and destination.
Intake processes storage notifications using its normal Camel Quarkus Bronze
consumer and rechecks admission before delivery. A local ingested marker is
insufficient evidence of Vision consumption. The separate HTTPS mail relay
reader accepts a message snapshot and does not manage IMAP folders or UIDs.
Do not start a second capture path for the same mailbox.

## Finding related conversations

A nonempty `messages.query` keeps direct results first on each page. The
`match_kind` of each result describes why it was returned.

| Kind | Evidence |
| --- | --- |
| `direct` | Existing literal or bounded spelling match |
| `thread` | Message in the same conversation as a direct match |
| `vocabulary` | At least two distinctive terms shared with one matching conversation |
| `participant` | A selective shared address, subject to the frequency and group limits below |
| `mixed` | A distinctive term and a selective shared address from the same conversation |

The subject and original body supply vocabulary. Expansion considers the first
16,384 body characters and up to 256 qualifying terms per field. It ignores
quoted lines and recognized reply and signature delimiters. Sender, To and Cc
supply complete observed addresses. A matching domain or display name cannot
establish a shared participant. The store excludes the account's own address.
No inference of identity, permission or approval follows from a related hit.

At most eight directly matching threads contribute signals in one pass.
Count frequency by distinct thread. A word must occur in at most half the
threads and an address in at most a tenth, with a floor of two for each cutoff.
Ubiquitous addresses are excluded. A single address alone requires at least
six threads and a source conversation with at most eight distinct participants.
Only original seeds can expand. Multiple weak hits from unrelated threads
cannot combine into a new match.

Keep following `next_before` even after empty pages. The store scans 25
records per page and inspects up to 128 neighboring records or 4 MiB of
encrypted content in each direction for context. `related_limited` marks
a truncated neighborhood. `approximate_limited` remains independent.
Scanning neighbors never advances the cursor. Ingestion, restricted history
and empty listings retain their original scope. No decrypted index is saved.

For a complete caller-authorized in-memory set, build
`SearchableMail.from_message(message, text=normalized, owner=address)`
and call `rank_related_mail(..., threads=True)`. The normalized text may
include authorized attachment spans for direct ranking. Only structured
messages contribute conversation evidence. The two-field constructor keeps
its legacy behavior. Rebuild the input after any change of authorization.
