# Changelog

## [Unreleased]

- `dataproducts put` and `datacontracts put` show the warnings of the server: problems that did not block the save, such as a property that is unknown and was not saved. `sync` and `apply dir` show them below the resource. At most 20 warnings per resource are shown, also for the `semanticmodels` commands. A server that sends no warnings works as before.
- Fix: `sync`, `apply dir` and `import zip` keep the members and roles of a team that already exists on the target. Before, they sent an empty member list, which removed all of them.

## [0.3.35]

- Add `entropy-data dataproducts import-from-assets --asset <id> --owner <team>` to import assets of the catalog as a data product, as the wizard "Import from Asset" does: a schema with all its tables, tables of one schema, or one Power BI report or semantic model. It creates the data product, a data contract with the same ID and, for a semantic model of another tool, its semantic model. `--dry-run` shows what the import would create and writes nothing; `--id`, `--name`, `--description` and `--type` replace the defaults; `--related-asset` also imports a related Power BI artifact as a data product of its own; `--file` takes the request as JSON or YAML. It needs a server that has `POST /api/dataproducts/import/assets`.
- `assets list` takes `--query`, `--type`, `--tag` and `--integration` (the last three repeatable) to browse the catalog, for example `assets list --source snowflake --type snowflake_schema --query sales`. They need a server whose `GET /api/assets` has `q`, `type`, `tag` and `integration`; an older server ignores them and lists every asset.
- Add `entropy-data integrations test <externalId> --file <file>` to test whether the data platform accepts the credential of an asset import, with the file for `integrations put` and before it. Nothing is stored. Without a file, the stored credential of an existing import is tested. It exits with 1 when the platform refuses. It needs a server that has `POST /api/integrations/ingest/{externalId}/test-connection`.

## [0.3.34]

- `integrations writers` knows the kind `snowflake-access`, the integrations that grant access agreements in Snowflake: `list`, `get`, `put`, `delete`, `written` (with `--what access-agreements|access-roles|team-roles`) and `retry-failed`. It needs a server that has `/api/integrations/snowflake-access`.
- `sync` and `apply dir` write the switches of `organization-features` before the content and its policies (`managedTagsPolicy`, `changeProcessMode`, `autoApprovePolicy`, `accessProvisioningPolicy`, `accessRequestConsumerTypes`) after it: enablers before content, rules after it. Before, the whole document came last, so content that needs a switch (for example use cases) depended on a single-switch fallback.
- Add `entropy-data organization put --file` (name, logo, support email address, and language from a document as `organization get -o yaml` prints it) and `organization set --full-name/--logo-url/--support-email/--language` to change single settings. `organization set --logo-file logo.svg` uploads a logo: the file goes as a base64 data URL in `logoUrl`, which the server stores like a logo uploaded on the settings page (PNG, JPEG, GIF, or SVG, at most 1 MB); `organization put` takes such a data URL in `logoUrl` too. Both need `PUT /api/organization/settings` and an organization-scoped key with organization admin permission. `organization get` shows the language.
- `settings get-customization` and `settings get-scim-mapping` with `-o yaml` print the document as the server sends it. Before, long lines were wrapped at the terminal width (80 columns when piped) and `[…]` was read as markup, so the YAML did not parse.

## [0.3.33]

- Add `entropy-data semanticmodels list|get|yaml|put|delete|import-from-git` for the semantic models under `/api/semanticmodels`, addressed by ID. `semanticmodels branches list|create|get|delete|yaml|put|changes|conflicts|rebase|merge` works a draft of a model; `rebase` takes `--mine` and `--theirs` with the element key of a conflict. `semanticmodels gitconnection get|put|delete|pull|push|push-pr` manages its git connection. `insights semantic-models` stays for the models of Insights, addressed by name.
- `access list` takes `--use-case <id>` (preview) to list only the access agreements that cite a use case.
- Add `entropy-data integrations writers` for the integrations that write to a data platform, of every kind: `kinds`, `list`, `get`, `put` (from a file as `get` prints it, with `--name` and `--enabled/--disabled`), `delete`, `written` (what the integration wrote, with `--what` for a kind with several lists and `--state`), `queue`, `retry-failed` and `discard-queue`. The kinds are `unity-catalog-metadata`, `unity-catalog-access`, `databricks-knowledge-pages`, `knowledge-catalog-metadata`, `glue-catalog-metadata`, `glue-business-context`, `snowflake-metadata`, `postgres-metadata` and `fabric-ontology`. `integrations unity-catalog-metadata` stays as it is.

## [0.3.32]

- Add the global option `--no-trust-env` (env `ENTROPY_DATA_TRUST_ENV=false`) to ignore the proxy and certificate environment variables (`HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, `SSL_CERT_FILE`, `SSL_CERT_DIR`) and connect directly.
- A proxy that asks for credentials while opening the tunnel to an `https://` host is reported with the same hint as for an `http://` host: put the credentials into the proxy URL. Before, the message only said the proxy refused the connection.

## [0.3.31]

- `--help` no longer shows a `<bool>` placeholder next to flags such as `--help` and `--debug` on a fresh install.
- The CLI honors the proxy environment variables `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` and `NO_PROXY`, including SOCKS proxies. Before, it ignored them and always connected directly.
- A failed connection names the host and, when a proxy is configured for it, the proxy: `Could not connect to https://api.entropy-data.com: … A proxy is configured for this host (http://proxy.example.com:8080)`. A proxy that asks for credentials (HTTP 407) or refuses the tunnel is reported as a proxy problem with a hint. With `-o json` or `-o yaml` these errors have the new types `connection_error` and `proxy_error`; before, a failed connection had the type `error`.

## [0.3.30]

- Add `entropy-data datacontracts branches blast-radius <id> <branch>` to show what merging a branch of a data contract would affect beyond it: the implementing output ports, the access agreements on them, the consuming input ports, the linked semantic concepts and the assets. The table lists the impacts; `-o json` and `-o yaml` add the causes with how far each change carries.
- Add `entropy-data semantics branches blast-radius <namespace> <branch>` (EXPERIMENTAL) to show what merging a branch of a semantic namespace would affect outside it: the data contracts and data products that link a changed concept, and what is reached through them.
- `access request` takes `--use-case <id>` (preview) to cite a use case. An organization can require one on new access requests through its customization; without the option, such a request is refused with 400.
- `search query --resource-type` help states the default: without it, the search covers data products and, when semantics are enabled, semantic concepts.

## [0.3.29]

- Add `entropy-data insights dashboards list|get|yaml|put|delete` (EXPERIMENTAL) to manage Insights dashboards in the Perses format (`kind: PersesDashboard`), addressed by `metadata.name`. `yaml` prints the stored YAML; `put` takes JSON or YAML and fills in `metadata.name` from the ID when the file leaves it out. The built-in Overview cannot be deleted.
- Add `entropy-data insights semantic-models list|get|yaml|put|delete` (EXPERIMENTAL) for the semantic models (Ossie documents) that dashboard metrics come from. `yaml` prints the standalone Ossie document other Ossie tools read. `put --removed-metrics remove|keep` decides what happens to dashboard widgets that show a metric the update removes; without it, such an update is refused with 409.

## [0.3.28]

- Add `entropy-data settings output-port-types get|put|delete` to manage the organization's output port types as one document: the types with their access request rules and ID patterns, the output port types each data product type offers, and whether only the enabled types are allowed. `put` replaces the settings; `delete` drops them so the defaults apply again.
- `export`, `apply`, `import`, and `sync` handle `output-port-types` as an organization-level singleton, applied right after `dataproduct-types`. Before, they dropped the output port types. A source that has not changed its output port types (`legacy: true`) has nothing to copy.
- Add `entropy-data organization features get|put` to read and replace the organization's feature configuration (change process, managed tags, auto-approval, Use Cases, MCP, Quality Score, …). Before, only `sync` touched it. `put` replaces the whole configuration: a feature the file leaves out goes back to its default.
- Add `entropy-data usecases list|get|yaml|put|delete` (preview) for use cases. `yaml` prints the stored YAML with its comments, and `put` sends a YAML file as written so the comments are kept. The API answers 404 while Use Cases are off for the organization.
- `export`, `apply`, `import`, and `sync` copy `usecases`, after `dataproducts` and before `access`, whose agreements cite use cases. A source with Use Cases off has none to copy; a target with them off gets `useCasesEnabled` switched on first when the applied `organization-features` turns it on, and otherwise the use cases fail with a message saying how to switch it on.
- Add `entropy-data custom-quality-checks get <id> [--file]` to download a custom quality check as the YAML file datacontract-cli reads from a local checks folder.

## [0.3.27]

- `dataproducts list` takes `--team`, `--domain` and `--type` (each repeatable) to filter by owning team, domain and data product type.
- `datacontracts list` takes `--team` and `--domain` (repeatable) and `--status`. `--owner` (a team name) still works but is deprecated by the API in favor of `--team`.
- `assets list` takes `--source`, `--qualified-name` (ignoring case) and `--source-id` to find assets by where they come from (entropy-data 5c81d3df0).
- `example-data list` takes `--output-port-id` and `--data-contract-id` besides `--data-product-id`.
- `search query` takes `--mode DISCOVER|FIND|GET_HELP` to choose the search mode instead of the one guessed from the query, and `--diagnostics` to add the sources, the detected intention and the search criteria to the response.
- `teams list --member` asks the server for the teams the email is a direct member of, instead of fetching every page of teams and matching members locally.

## [0.3.26]

- Fix: the Latest Run column of `integrations list` shows each integration's latest run again. The API stopped embedding the latest run in the integrations list (entropy-data a46b13e06), so the column was always empty; the table now asks `…/runs/latest` for each integration that the list sends without one. JSON and YAML print the list as the server sends it.
- `access reject` takes `--reason`, shown to the consumer. An organization can require a reason to reject (entropy-data e36483fff); there, a rejection without one is refused with 400, and the CLI could not reject at all.
- `access cancel` takes `--reason`, recorded as the termination reason, and `--end` (ISO date-time with a time zone) for when the access ends, overriding the data contract's notice period; a time not in the future ends the access now.
- Add `semantics namespaces yaml <namespace>` and `semantics namespaces put-yaml <namespace> --file <file>` to read and replace a whole namespace as one OSI ontology YAML document. `put-yaml` replaces: a concept or relationship the document leaves out is deleted.
- `semantics concepts …` and `semantics relationships …` are marked deprecated, as the API now deprecates the per-concept and per-relationship endpoints in favor of the whole-namespace document. They keep working.
- The tests now check the CLI against the Entropy Data OpenAPI spec (`tests/openapi.yaml`, refreshed with `./update-openapi`): table columns must be in their endpoint's response schema, and every request the tests send must be a documented operation with documented query parameters.

## [0.3.25]

- Fix: `connection list` honours `-o json` / `-o yaml`, both as the global option (`entropy-data -o json connection list`) and on the command, and prints every connection with its full name, host, vanity URL and `default` flag. Before, it always printed the table, with long names truncated, so scripts could not read which connection is the default. With `ENTROPY_DATA_API_KEY` or `ENTROPY_DATA_HOST` set, it warns that they override the default connection (marked `* (env)`, and `overridden_by` in JSON/YAML).
- With `-o json` or `-o yaml`, errors are a structured document on stderr (`{"error": {"type", "message", "status", "url"}}`), so scripts and agents parse failures like results.
- `connection test` names the organization it reached, the host, and where the API key came from (`--api-key`, `--connection`, `ENTROPY_DATA_API_KEY`, or the default connection), because an environment variable silently overrides the default connection.
- `connection add --help` says that the added connection becomes the default.
- `connection add` says when it switches the default connection ("Default connection switched from 'prod' to 'demo'.") and how to switch back with `connection set-default`. Before, the default changed silently, and the next commands went to the new organization.
- `usage list`, `lineage list` and `test-results list` take `--since`/`--until` (ISO date or date-time, or relative like `7d`), `--page`, `--limit` and `--all` to follow every page, newest first; `test-results list` also takes `--server`. Before, `test-results list` only showed the first 10 results. Server-side filtering needs entropy-data#1784; against an older server the CLI filters itself and warns.
- `costs add` says what it does: a cost with the same data product, name and month as an existing one replaces it (as the API always did), so it prints "Cost saved." instead of "Cost added.".
- The CLI now talks to the API through the [entropy-data-sdk](https://pypi.org/project/entropy-data-sdk/) package (httpx) instead of its own requests-based client. Commands behave as before; connection setup failures are retried a few times, and an API host with a path prefix (for example behind a reverse proxy) is kept in every request URL.
- Fix: a `.env` file in the current working directory is loaded again. The CLI searched for `.env` upward from its installed package instead of from where it runs, so a project's `.env` was ignored when the CLI was installed with `uv tool` or `pip`.
- Add `entropy-data dataproductbuilders list|get|put|delete` (EXPERIMENTAL) to manage data product builders, the coding agent plugins offered on a data product's Build page. Builders are addressed by a stable external ID (e.g. `dbt`); `put` creates a builder under a new ID and otherwise replaces the whole builder. Wraps `/api/dataproductbuilders` (entropy-data#1776, external IDs from entropy-data#1782).
- Add `entropy-data settings dataproduct-types get|put` to manage the organization's data product types as one document. `put` replaces the whole list; `behavior` and `builtIn` are read-only, so a `get` written back unchanged is accepted. Wraps `GET`/`PUT /api/settings/dataproduct-types`.
- `export`, `apply`, `import`, and `sync` handle `dataproduct-types` as an organization-level singleton and `dataproductbuilders`, both applied after `policies` and before the data products that reference the type ids.
- `entropy-data integrations …` now addresses the asset imports on `/api/integrations/ingest/…`, their new home; the paths without `ingest` stay on the server as deprecated. Requires entropy-data#1763.
- Add `entropy-data integrations put <externalId> --file <file>` to create or change an asset import from its configuration as `integrations get` prints it (`configuration`, plus `credential` and `enabled`; `--credential-file` and `--enabled/--disabled` override the file), and `entropy-data integrations delete <integration> [--delete-assets]`.
- Add `entropy-data integrations unity-catalog-metadata` for the integrations that write data contract metadata to Databricks Unity Catalog: `list`, `get`, `put` (from `--name`/`--host`/`--client-id`/`--client-secret`/`--warehouse-id`/`--enabled` or a file), `delete`, `tables` (what was written, `--state`), `queue` (what waits), `retry-failed` and `discard-queue`.

## [0.3.24]

- Add the global `--timeout <seconds>` option (or `ENTROPY_DATA_TIMEOUT`) to set how long every API request waits for a response. The default stays 30 seconds, and commands that already wait longer by themselves (`datacontracts test`, `datacontracts generate`) keep doing so unless `--timeout` is given. Replacing a branch with a large semantic ontology can take the server more than 30 seconds.

## [0.3.23]

- Add `entropy-data semantics branches` to work on branches of a semantic namespace: `list`, `create`, `get`, `put` (replace the branch with an OSI ontology YAML document, sent as written), `yaml`, `changes` (what the branch changes against the namespace, one entry per concept), `rebase`, `merge` and `delete`. `merge` lands the branch, or — where the namespace's git branch only takes reviewed changes — prints the pull/merge request opened from it, leaving the branch open. Requires semantic branches on the instance (entropy-data#1665).

## [0.3.22]

- Add `entropy-data settings email-templates get|put` to manage the organization's email templates as one document: every email type with its enabled state and the effective subject and body per language, each marked as built-in or customized. `put` replaces the whole setup — omitted types and languages revert to the built-in email, and wording identical to the built-in text stays uncustomized, so a `get` written back unchanged customizes nothing. Requires `GET`/`PUT /api/settings/email-templates` on the instance (entropy-data#1705).
- `export`, `apply`, `import`, and `sync` handle `email-templates` as an organization-level singleton, applied before `organization-features`.
- Add `entropy-data datacontracts branches` to work on branches of a data contract: `list`, `create`, `get`, `put` (replace the branch's ODCS document from a file), `yaml`, `changes` (what the branch changes against main, element by element), `rebase`, `merge` and `delete`. `merge` takes `--version` for the version the data contract lands with (main's own version keeps it), `--route land|pull_request` to land here or open a pull/merge request from the branch where the data contract's git branch allows either, and `--update-ports` to set the landed version on the implementing output ports as well. Requires branches on the instance (entropy-data#1697).
- `datacontracts test`, `datacontracts yaml` and `datacontracts generate` take `--branch` to run against a branch of the data contract instead of the data contract itself.
- `test-results publish` takes `--data-contract-id` and `--branch` to publish the results onto a branch of the data contract; `test-results list --branch` narrows to the runs on one branch.

## [0.3.21]

- The published Docker image now runs on Python 3.14 (`python:3.14-slim`), up from 3.12. The CLI itself is unchanged — 3.14 has been in the CI test matrix since 0.3.20 — and installs from PyPI are unaffected, which still support 3.11 and newer.

## [0.3.20]

- Support Python 3.14, now covered by the CI test matrix alongside 3.11, 3.12, and 3.13.
- Publish keywords and `Issues`/`Changelog` links in the PyPI package metadata so the project is findable and its sidebar links to the tracker and the changelog.
- Add `entropy-data export dir <path>` to enumerate an organization's portable state into a local YAML tree (one directory per resource, one file per resource named by its id), mirroring the app's organization-export layout so the artifacts interchange.
- Add `entropy-data apply dir <path>` to reconcile a local export directory tree into the connected instance, in the spirit of `kubectl apply -f <dir>`. The tree uses a folder-as-kind convention: the directory name is the resource kind and each YAML file below it is one resource (addressed by the id in its body); folders that are not a known kind are ignored. By default the whole tree is applied; `--include`/`--exclude` narrow it, `--dry-run` previews, and `--prune` also deletes instance resources absent from the tree (reverse dependency order, confirmation-gated unless `--yes`). `import zip` (unchanged) now extracts to a temp directory and applies it through the same engine.
- Add `entropy-data sync --source <conn> --target <conn> --include <resources>` to copy portable organization state from one connection to another by exporting the source into a staged directory and importing it into the target. `sync` copies **nothing by default** — the resources to copy must be named with `--include`, and a run without it fails with a non-zero exit and the list of known resources. Supports `--exclude`, `--prune`, `--dry-run` (per-resource create/update/prune counts), and `--keep <dir>` to retain the staged export. Supported resources: `teams`, `tags`, `definitions`, `policies`, `sourcesystems`, `certifications`, `classification-schemes`, `assets`, `datacontracts`, `dataproducts`, `example-data`, `access`, `semantic-namespaces`, `semantic-ontology`, `organization-features`. Not synced: users & team members, API keys, git credentials, integration/connector credentials, usage, costs, test results, events, and lineage; organization customization, SCIM mapping, team-roles config, notification channels, connectors, and integrations are not supported yet. See the [Sync Environments guide](https://docs.entropy-data.com/howto/import-export) for a walkthrough.
- Fix `apply`/`import` silently dropping `sourcesystems/` from an organization export — source systems are now applied in their correct dependency position (after policies, before assets).
- `export`/`apply`/`sync` now also copy `certifications`, `classification-schemes`, `example-data`, and the `semantics` graph. All writes are idempotent PUT-by-id, team members are stripped on apply, asset tag assignments are replayed, and audit fields are stripped before PUT.
- The `semantics` graph is copied as one OSI-compliant ontology YAML document per namespace (`semantic-ontology/<namespace>.yaml`) via the app's `GET`/`PUT /api/semantics/experimental/namespaces/{ns}/ontology.yaml` endpoint, which imports it in the correct internal order (groups before members, concepts before relationships) and provisions the namespace from the metadata (`display_name`, `read_only`, `owner`) carried in the document's root `custom_properties`. There is no separate namespace artifact; a tree from an older version that still carries a `semantic-namespaces/` folder is applied as before. Requires that endpoint on the target instance.
- `export`/`apply`/`sync` copy the organization's feature configuration as a singleton (`GET`/`PUT /api/organization/features`, artifact `organization-features/organization-features.yaml`), applied last so a restrictive policy it carries cannot reject earlier imports. Requires the app-side endpoint (entropy-data#1521); singletons are never pruned.
- Update dependencies to their latest versions to clear all open security advisories: `urllib3` 2.7.0 (cross-origin header forwarding on proxied redirects, decompression-bomb bypass), `requests` 2.34.2 (insecure temp file reuse in `extract_zipped_paths()`), `idna` 3.18 (`idna.encode()` bypass of the CVE-2024-3651 fix), `pygments` 2.20.0 (ReDoS in GUID matching), and `pytest` 9.1.1 (vulnerable tmpdir handling). The minimum `requests` is now 2.33 so installs from PyPI also get the fix.

## [0.3.19]

- Fix `entropy-data datacontracts yaml <id>` requesting `/api/datacontracts/{id}.yaml`, which does not exist on the server, resulting in a 404. It now requests the documented `/api/datacontracts/{id}/datacontract.yaml`.
- Add `entropy-data schemas get odcs|odps` to fetch the JSON Schemas that data contracts (ODCS) and data products (ODPS) validate against (`GET /api/schemas/{odcs|odps}[-<version>][-custom].schema.json`). By default the current base schema is printed to stdout; `--custom` composes the organization's customization overlay onto the base schema via `allOf` (the schema the data contract editor validates against), `--version` pins a specification version, and `--file` writes to a file, reporting the served base version from the `X-Schema-Version` header.

## [0.3.18]

- Add `entropy-data dataproducts star|unstar|star-status|stargazers` for GitHub-style stars on data products (`PUT|DELETE|GET /api/dataproducts/{id}/star`, `GET /api/dataproducts/{id}/stargazers`). `star`/`unstar` are idempotent and require a user-scoped API key; `star-status` shows the total star count and whether you starred it; `stargazers` lists the users who starred it (organization owners only).

## [0.3.17]

- Add `entropy-data classifications list|get|put|delete` for managing classification schemes (`GET /api/classification-schemes`, `GET|PUT|DELETE /api/classification-schemes/{schemeExternalId}`). Classification schemes define sensitivity tiers (e.g. Public, Internal, Sensitive) that can be assigned to data products, data contracts, and semantic concepts; each scheme is addressed by its stable `externalId` and carries its tiers inline.

## [0.3.16]

- Add the global `--system-truststore` option (env `ENTROPY_DATA_SYSTEM_TRUSTSTORE`) to verify TLS using the operating system's certificate trust store instead of the bundled CA certificates, for use behind a corporate proxy or with an internal CA.

## [0.3.15]

- Replace `entropy-data organization custom-team-roles ...` and the interim `organization team-roles-mode` command with `entropy-data settings team-roles get|put`. The configuration is now a single aggregate payload — `{mode: default}` or `{mode: custom-team-roles, team-roles: [...]}` — wrapping the new `GET`/`PUT /api/settings/team-roles`. `put` replaces the whole catalog when mode is `custom-team-roles`; an empty catalog or dropping a role still assigned to a member is rejected with 409.

## [0.3.14]

- `integrations` commands now address an integration by its `externalId` only; the internal UUID is no longer accepted. The API is now externalId-native — every path keys on `externalId` (`GET /api/integrations/{externalId}`, `.../runs`, `.../run`, `.../cancel`) and responses no longer return the internal `ingestionId`. Run and trigger output reference their integration via `integrationExternalId`. Display `name` is still accepted and resolved client-side.
- `entropy-data integrations get` inlines the integration's decrypted `configuration` (credentials excluded), so a single call returns both metadata and configuration; use `-o yaml` for a YAML view. The separate `integrations configuration` command is dropped as redundant.
- Add `entropy-data integrations runs-latest <integration>` to fetch the most recent ingestion run. Wraps `GET /api/integrations/{externalId}/runs/latest`.

## [0.3.13]

- Add `entropy-data organization custom-team-roles list|get|put|delete` to manage organization-scoped custom team roles. `put` creates, updates, or renames a role and accepts repeated or comma-separated `--permissions`.
- `entropy-data connection add` now also prompts for the host when the call is interactive (no `--api-key` given), defaulting to `https://api.entropy-data.com` when confirmed with enter. Previously the host silently fell back to the cloud default in the interactive flow, making it easy to store a connection to the wrong instance (e.g. when targeting a local Community Edition). Scripted calls that pass `--api-key` are unaffected and keep defaulting silently.

## [0.3.12]

- Add `entropy-data integrations runs-get <integration> <run-id>` to fetch a single ingestion run by id. Wraps `GET /api/integrations/{ingestionId}/runs/{ingestionRunId}`, the last documented API endpoint not yet exposed by the CLI. Like the other `integrations` commands, the integration argument accepts an `externalId`, display `name`, or UUID.

- `entropy-data api-keys create` takes `--permission NAME` (repeatable) to create a key that may write only with those permissions, and `--read-only` for a key that reads what the team sees and changes nothing. Without either, the key carries everything your own key holds on the team, which is what it did before. `--scope` now defaults to `team`. Needs a server that knows the `permissions` field on `POST /api/api-keys`; an older server ignores it and creates the key as before.

## [0.3.11]

- Add `entropy-data integrations list|get|configuration|runs|run|cancel` to manage native data-platform integrations (Snowflake, Databricks, BigQuery, Postgres, MySQL, MariaDB, MSSQL, Glue, Alation, Fabric, Power BI). Wraps the new `/api/integrations` endpoints. Commands accept the integration's `externalId`, display `name`, or UUID; name-to-UUID resolution happens client-side. `integrations run` supports `--wait` to poll the run until it reaches a terminal status (SUCCESS, FAILED, CANCELLED), useful for CI and automation that wants to know the outcome before continuing.

## [0.3.10]

- `--output yaml` no longer produces invalid YAML. Output was printed through the Rich console, which soft-wraps to the terminal width (80 cols when not a TTY) and parses markup, breaking long scalar values mid-token when piped or redirected to a file. Machine formats (`json`/`yaml`) are now written straight to stdout.
- `entropy-data connection get` with `--output json`/`yaml` now returns the API key in clear text. Machine formats are consumed by scripts (e.g. exporting the key for another tool); masking only broke automation and added no security since the key is already stored in plaintext locally. The mask / `--show-api-key` flag now governs the human `table` view only.

## [0.3.9]

- `entropy-data access request` now sets `info.startDate` to today by default. Without it, the platform left auto-approved agreements with `info.active: false`, and lineage / input-port views silently skipped them.

## [0.3.8]

- Add `entropy-data policies list|get|put|delete` to manage policies. Wraps `/api/policies` and `/api/policies/{externalId}`.

## [0.3.7]

- Add `yaml` as a third value for `--output` / `-o` alongside `table` and `json`. Useful when piping results into editors or files that expect YAML (e.g. data contracts).
- `entropy-data access list` now supports `--provider-dataproduct`, `--consumer-dataproduct`, and `--consumer-type` filters, passed through to the existing `providerDataProductId`, `consumerDataProductId`, and `consumerType` query parameters of `GET /api/access`.

## [0.3.6]

- `entropy-data connection add` now sets the newly added connection as the default, overriding any previously set default.

## [0.3.5]

- Add `entropy-data semantics search <namespace> <query> [--kind <kind>] [--limit <n>]` for case-insensitive substring search across concept id, name, and description in a namespace. Implemented client-side over the existing `GET /api/semantics/experimental/namespaces/{ns}/concepts` endpoint.
- Add `entropy-data access request <data-product-id> <output-port-id> --purpose <text> --consumer-team|--consumer-user|--consumer-dataproduct <id> [--roles <comma-list>] [--id <agreement-id>]` to submit an access request for a provider output port. Wraps `PUT /api/access/{id}` and auto-generates a UUID when `--id` is omitted.

## [0.3.4]

- Add `entropy-data datacontracts yaml <id>` to fetch a data contract as ODCS YAML (writes to stdout or `--file`). Backed by `GET /api/datacontracts/{id}.yaml`.
- Add `entropy-data datacontracts generate <id> --type <kind>` for code generation (`sql-select`, `sql-ddl`, `dbt-models`, `dbt-sources`, `json-schema`, `pydantic`, `custom`). With `--out-dir`, each returned file is written to disk; without it, the JSON response is printed.
- Add `entropy-data dataproducts import-from-git` and `entropy-data datacontracts import-from-git` to import resources from a Git repository (flags or `--file body.json`).
- Add `entropy-data organization members list` and `entropy-data organization members get <email>` to inspect organization membership.
- Add `entropy-data settings get-scim-mapping` and `entropy-data settings put-scim-mapping` to manage the SCIM group mapping (YAML or JSON, mirrors the customization commands).
- Add `entropy-data connectors list|get|put|delete` to manage connector state.
- Add `entropy-data assets tags list|add|remove` to manage tag assignments on data assets.
- Add `entropy-data organization git-credentials list|get|create|update|delete` and `entropy-data teams git-credentials list|get|create|update|delete <team-id>` to manage organization- and team-level git credentials. Pass `--authentication-token -` to read the secret from stdin.
- Add `entropy-data teams notifications get|put|delete <team-id> <channel-id>` to manage a team's notification channels.
- Add EXPERIMENTAL `entropy-data semantics namespaces list|get|put|delete`, `entropy-data semantics concepts list|get|put|delete <namespace> [<external-id>]`, and `entropy-data semantics relationships list|get|put|delete <namespace> [<external-id>]` covering the `/api/semantics/experimental/...` endpoints. PUT commands enforce that any `namespace`/`id` in the body matches the path argument.

## [0.3.3]

- Add `entropy-data organization get` to fetch organization settings (vanity URL, host, full name, plan, SSO) for the API key in use. Backed by the new `GET /api/organization/settings` endpoint.
- Add `entropy-data connection get [name]` to inspect a stored connection. API key is masked by default; pass `--show-api-key` to print it in clear text. Use `-o json` for scripting.
- `entropy-data connection add` auto-fetches the organization vanity URL via `/api/organization/settings` and stores it on the connection. Best-effort: older servers or network errors fall back to no vanity URL.
- `connection list` surfaces the stored vanity URL.

## [0.3.2]

- Add `git-connection` subcommands to `dataproducts` and `datacontracts`

## [0.3.1]

- Support Python 3.11 (lowered minimum from 3.12)

## [0.3.0]

- Rename PyPI package from `entropy-data-cli` to `entropy-data`. Install with `pip install entropy-data` (or `uv tool install entropy-data`). The CLI command remains `entropy-data`.

## [0.2.3]

- Add `.env` file support for project-specific configuration via `python-dotenv`
- Document release process in README

## [0.2.2]

- Fix version reporting to read from package metadata instead of hardcoded value

## [0.2.1]

- Add Docker Hub publish to CI and release workflows

## [0.2.0]

- Fix negative page numbers leaking SQL queries from the server
- Fix mismatched resource ID in body vs CLI argument silently using body ID
- Fix HTML error responses (e.g., from Tomcat) displayed as raw markup
- Add max resource ID length validation (256 characters)
- Add 30s HTTP request timeout to prevent hanging on unreachable hosts

## [0.1.0]

- Initial release
- CRUD commands for data products, data contracts, access, teams, source systems, definitions, certifications, example data, test results
- Access workflow commands: approve, reject, cancel
- Event polling and search
- Connection management with `~/.entropy-data/config.toml`
- Table and JSON output formats
