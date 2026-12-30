# Official Galadril plugins

Independent distributions for installation through Registry. Publishing an artifact does not authorize or activate it for any tenant.

## Python distributions

| Project | Version | Required plugin |
| --- | --- | --- |
| law | 0.5.0 | None |
| contentieux_judiciaire | 0.5.0 | law 0.5.0 |
| contentieux_administratif | 0.5.0 | law 0.5.0 |
| utils | 1.1.0 | None |

The migration starts at Galadril commit `516a95ade48c9ce3acb9ce824c6552a1f478a0b8`.
The canonical [administrative cabinet](plugins/contentieux_administratif/src/galadril_plugins/contentieux_administratif/README.md)
and [Law modules](plugins/law/src/galadril_plugins/law/ontologies/README.md)
use fresh installations. See the [transition plan](migration/README.md)
for historical fixtures and [evaluation protocol](evaluation/README.md)
for synthetic legal assessments. The source checkout is unnecessary. The SDK wheels and host Avro contracts in `sdk/` are bootstrap
inputs for review, pending signed releases. Verify them before use.

```sh
sha256sum --check sdk/SHA256SUMS
uv sync --locked --no-editable
uv run --no-sync python -m unittest discover -s plugins/tests
uv build --wheel --no-sources --out-dir dist plugins/law
bazel test --config=ci //...
```

Supply the BuildBuddy remote header via a private user Bazel configuration.
Remote execution is required. Bazel builds the Python libraries and exercises
the installed contracts on Linux x86-64. The runtime wheel supports host
conformance tests. Plugin code uses the public SDK and client packages.
Each project builds a namespace wheel with its own manifest and resources.

## Deployment status

The approval scripts in each applicable project consume operator-supplied
image digests. They emit proposals for review. The Utils Kustomize component
requires the operator's platform base and a digest override for its worker.
The deployment examples and historical instructions in package resources are
not qualified for production. Live deployment and signed publication remain pending.
Do not replace an installed release or enable any tenant from this checkout.

## Utils opening tracker

The Rust tracker has a dedicated Cargo manifest, lock and Linux OCI image
index. Run `bazel test --config=ci //plugins/utils/tracker:tracker_test` and
`bazel build --config=ci //plugins/utils/tracker:images`. These targets neither
push images nor change a tenant's installed inventory.

The vendored telemetry dependency contains the normalized Cargo manifest and
two unmodified compilation inputs from the packaged galadril-telemetry 0.1.0
crate. Update it only from a new SDK release and verify the checksums in
`sdk/SHA256SUMS`. The plugin owns no independent exporter implementation.

## Worker images

The three proposal workers, administrative MCP and Utils service use separate
Linux image indexes. Every layer is checked for its digest and installed plugin
inventory on both architectures. Proposal layers use explicit source lists and
exclude the account clients, MCP host, service dependencies and installer.
Run the Docker-backed isolation suite explicitly on BuildBuddy.

```sh
bazel test --config=ci //... //:proposal_image_test //:service_image_test
bazel build --config=ci //:law_proposal_images //:administrative_proposal_images \
  //:administrative_mcp_images //:utils_proposal_images //:utils_service_images
```

The administrative MCP image composes the pinned server wheel at deployment.
No Python distribution imports the server. The court distribution supplies
resources and uses the pinned Law release without a dedicated worker.

## Qualification

Run `bash build/quality/qualify.sh` in a clean Linux checkout with Bazelisk,
uv 0.13.10 and a masked `BUILDBUDDY_API_KEY`. Optional `BASE_SHA` selects
changed distributions, their consumers and required providers for wheel builds
and mutation probes. Changes to shared resources select every distribution.
Host contracts, inventories, Rust checks and source coverage always run in full.

Coverage uses the pinned Crapper grammar and the same metric and LCOV logic
as the host. The receipt binds Bazel's invocation, the source fingerprint
before and after execution, and the LCOV digest. Any changed evidence, missing
executable measurement or function above CRAP 30 blocks delivery. Scores from
10 through 30 are review items. Documentation-only modules carry no score.
Only reports in `dist/quality` are safe for CI artifacts. Raw build events
can contain transport credentials and stay in private temporary storage.

The bounded mutation suite checks field integrity, Unicode offsets, reviewer
isolation, nil message identifiers and proxy trust in a disposable copy. It
requires a passing baseline and the expected failing assertion per probe.
This small suite measures those invariants only.

## Publishing

A release starts from an annotated, verified, protected tag such as
`law/v0.5.0` at a commit already on main. The release workflow checks that the
package, embedded manifest, RECORD and source bytes agree. Every release runs
full qualification. Trivy inventories the installed dependency closure and
both architectures of each applicable image. High and critical vulnerability
or license findings block publication.

Configure tag protection, required reviewers for the `plugin-releases`
environment, immutable GitHub releases and a narrowly scoped administration
read token in that environment as `RELEASE_SETTINGS_READ`. The latter reads
the repository's immutable releases setting. The workflow fails closed when
the setting cannot be confirmed. BuildBuddy uses the organization secret
`BUILDBUDDY_ORG_API_KEY`. No Registry, tenant or Vault credential belongs here.

The release contains the wheel, deployment sources where applicable, the
Linux AMD64 tracker for Utils, CycloneDX reports, provenance and an image
inventory. The signed SHA256SUMS covers these payloads including the inventory.
OCI images are pushed and signed by digest. Verify the checksum signature
with Cosign against the exact release workflow identity and GitHub OIDC
issuer, check each payload with `sha256sum -c SHA256SUMS`, then verify the
image signatures using the same identity. Review the proposed permissions
and digest pins in Registry before activating anything. A failed publishing
job can leave unattached OCI blobs. No release job activates a tenant.

## Local operator overlays

Each Compose contribution is optional. Verify the signed wheel and deployment
archive first. Install the selected distribution and pinned dependencies in
an isolated directory. Set `GALADRIL_PLUGIN_SITE` to its absolute site-packages
path and set the appropriate `GALADRIL_UTILS_DIGEST` or
`GALADRIL_LAW_MCP_DIGEST` to a verified `sha256:…` from the signed inventory.
Pass the overlay after the platform base with Docker Compose. Review all
service permissions, bind mounts and role inventories before starting services.

For the Galadril development CLI, the trusted operator installs a private
copy of `deploy/compose/extensions.json` as `.local/extensions.json` in the
development environment, with the corresponding YAML named as listed under
`compose`. Use mode 0600 for both. Merge explicit selections when combining
overlays. Existing credential filenames are preserved. Add the separate
Scribe overlay only where its Python packages are installed. File-based
credentials can be prepared with the local MCP menu. Keys alone never
select a provider.

For Utils, run `python local.py /absolute/path/to/utils-email` from the released
deployment directory with the installed wheel on the Python path. Use the
existing state root for upgrades. Point `GALADRIL_UTILS_DATA_DIR` and
`GALADRIL_UTILS_PRIVATE_DIR` at its data and private subdirectories. Set
`GALADRIL_EXECUTABLE_CAPABILITY_CATALOG` and `GALADRIL_EXTENSION_SERVICES_FILE`
to its two operator-managed JSON files. Use the service UID and GID owning
these files. The provisioner preserves existing keys and approvals and
initializes empty inventories only when absent.

The Compose worker declares `com.galadril.plugin.profile=utils-email` so
operator-selected profiling keeps the service name
`galadril-plugin-utils-email`. The label grants no access and never selects a
profiling target. Configure the optional tracker independently of collection.

## Public contracts

The [version 1 manifest schema](sdk/manifest-v1.schema.json) is a structural
projection of the pinned SDK. It is JSON Schema Draft 2020-12 with local
references. For new implementations, validate the wire shape first. Registry
and the host remain responsible for semantic checks including namespace
ownership, capability dependencies and authorization. A matching schema alone
does not authorize execution.

Use `//:test_wire_schema` to compare the SDK projection, validate the four
packaged manifests and reject an incompatible version. The JVM example in
`//qualification/jvm:wire_test` reads the same manifest, authorization and
observation resources from a JAR through Kotlin and checks their reviewed
digests from Java. The tracker consumes the public Rust telemetry crate.
No current business distribution requires a JVM runtime.

For an SDK update, rebuild the SDK wheel in its owning project, export the
reviewed schema and compare both against the pins before updating this
repository. Keep previously recorded compatibility inputs unchanged.
