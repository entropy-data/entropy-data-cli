"""Output formatting for CLI results."""

import json
import sys
from enum import Enum

import yaml
from rich.console import Console
from rich.markup import escape
from rich.table import Table

console = Console()
error_console = Console(stderr=True)

# A large data contract can repeat a problem in every column.
MAX_WARNINGS = 20


class OutputFormat(str, Enum):
    table = "table"
    json = "json"
    yaml = "yaml"


def print_warnings(data: object, indent: str = "") -> None:
    """Print the ``warnings`` of a save response: problems that did not block the save.

    A warning is a text or an object with a ``message``. An older server sends no body, so nothing is printed.
    """
    warnings = (data.get("warnings") if isinstance(data, dict) else None) or []
    for warning in warnings[:MAX_WARNINGS]:
        message = warning.get("message") if isinstance(warning, dict) else warning
        # The text names places such as outputPorts[0], which must not be read as markup.
        console.print(f"{indent}[yellow]Warning: {escape(str(message))}[/yellow]", soft_wrap=True)
    if len(warnings) > MAX_WARNINGS:
        console.print(f"{indent}[yellow]... and {len(warnings) - MAX_WARNINGS} more warnings.[/yellow]")


def print_data(data, fmt: OutputFormat, stream=None) -> None:
    """Print data structured as JSON or YAML.

    Machine formats are written straight to stdout, NOT through the Rich
    console: Rich soft-wraps to the (80-col, non-TTY) console width and parses
    markup, which breaks long scalar values mid-token and yields invalid YAML
    when the output is piped or redirected to a file. ``width`` is set high so
    PyYAML itself does not fold long strings either.
    """
    stream = stream or sys.stdout
    if fmt == OutputFormat.yaml:
        stream.write(
            yaml.safe_dump(
                data,
                sort_keys=False,
                default_flow_style=False,
                allow_unicode=True,
                width=4096,
            )
        )
    else:
        json.dump(data, stream, indent=2)
        stream.write("\n")


# Column definitions per resource type: list of (header, dict_key)
RESOURCE_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "dataproducts": [("ID", "id"), ("Title", "name"), ("Status", "status"), ("Owner", "team.name")],
    "datacontracts": [("ID", "id"), ("Title", "name"), ("Version", "version"), ("Owner", "team.name")],
    "access": [
        ("ID", "id"),
        ("Purpose", "info.purpose"),
        ("Status", "info.status"),
        ("Active", "info.active"),
        ("Provider", "provider.dataProductId"),
        ("Consumer", "consumer.teamId"),
    ],
    "teams": [("ID", "id"), ("Name", "name"), ("Type", "type"), ("Parent", "parent")],
    "my-teams": [("ID", "id"), ("Name", "name"), ("Type", "type"), ("Parent", "parent"), ("Role", "role")],
    "sourcesystems": [("ID", "id"), ("Name", "name"), ("Owner", "owner")],
    "definitions": [("ID", "id"), ("Name", "title"), ("Owner", "owner")],
    "certifications": [("ID", "id"), ("Name", "name"), ("Rank", "rank"), ("Tag", "tag")],
    "policies": [("ID", "id"), ("Name", "name"), ("Status", "status")],
    "dataproductbuilders": [("ID", "id"), ("Name", "name"), ("Plugin Repository", "pluginRepository")],
    "example-data": [("ID", "id"), ("Data Product", "dataProductId"), ("Schema", "schemaName")],
    "test-results": [("ID", "id"), ("Data Contract", "dataContractId"), ("Result", "result")],
    "datacontract-branches": [
        ("Name", "name"),
        ("Version", "version"),
        ("Main", "target_version"),
        ("Version state", "version_state"),
        ("Changes", "change_count"),
        ("Conflicted", "conflicted"),
    ],
    "datacontract-branch-changes": [("Element", "key"), ("Op", "op"), ("Impact", "impact")],
    "semanticmodels": [("Name", "name"), ("Version", "version")],
    "semanticmodel-branches": [
        ("Name", "name"),
        ("Changes", "change_count"),
        ("Behind", "behind_model"),
        ("Conflicted", "conflicted"),
    ],
    "semanticmodel-branch-changes": [
        ("Element", "key"),
        ("Type", "element_type"),
        ("Op", "op"),
        ("Impact", "impact"),
    ],
    "semanticmodel-branch-conflicts": [
        ("Element", "key"),
        ("Type", "element_type"),
        ("Name", "name"),
        ("Reason", "reason"),
    ],
    "semantic-branches": [
        ("Name", "name"),
        ("Namespace", "namespace"),
        ("Behind", "behind_target"),
        ("Conflicted", "conflicted"),
    ],
    "semantic-branch-changes": [
        ("Concept", "external_id"),
        ("Type", "element_type"),
        ("Op", "op"),
        ("Impact", "impact"),
    ],
    "blast-radius-impacts": [
        ("Kind", "kind"),
        ("ID", "id"),
        ("Name", "name"),
        ("Certainty", "certainty"),
        ("Effect", "effect"),
        ("Causes", "causes"),
    ],
    "events": [("ID", "id"), ("Type", "type"), ("Subject", "subject"), ("Time", "time")],
    "costs": [("ID", "id"), ("Data Product", "dataProductId"), ("Amount", "amount"), ("Currency", "currency")],
    "assets": [
        ("ID", "id"),
        ("Name", "info.name"),
        ("Type", "info.type"),
        ("Source", "info.source"),
        ("Owner", "info.owner"),
    ],
    "tags": [("ID", "id"), ("Owner", "info.owner"), ("Description", "info.description")],
    "star-status": [("Stars", "count"), ("Starred By Me", "starredByMe")],
    "stargazers": [("User ID", "userId"), ("Name", "fullName")],
    "classification-schemes": [
        ("External ID", "externalId"),
        ("Name", "name"),
        ("Custom Property", "customProperty"),
        ("Description", "description"),
    ],
    "organization-members": [("Email", "emailAddress"), ("User ID", "userId"), ("Role", "role")],
    "custom-team-roles": [
        ("Name", "name"),
        ("Rank", "rank"),
        ("Permissions", "permissions"),
        ("Description", "description"),
    ],
    "connectors": [("ID", "id"), ("Type", "info.type"), ("Version", "info.connectorVersion")],
    "usecases": [("ID", "id"), ("Name", "name"), ("Status", "status"), ("Team", "team.name")],
    "insights-dashboards": [("ID", "metadata.name"), ("Name", "spec.display.name"), ("Duration", "spec.duration")],
    "insights-semantic-models": [("Name", "name"), ("Version", "version"), ("Description", "description")],
    "integrations": [
        ("ID", "externalId"),
        ("Name", "name"),
        ("Source", "source"),
        ("Team", "assetOwnerTeamExternalId"),
        ("Enabled", "enabled"),
        ("Latest Run", "latestRun.status"),
    ],
    "writer-integrations": [
        ("ID", "externalId"),
        ("Name", "name"),
        ("Enabled", "enabled"),
        ("Description", "description"),
    ],
    "unity-catalog-metadata-integrations": [
        ("ID", "externalId"),
        ("Name", "name"),
        ("Enabled", "enabled"),
        ("In Sync", "status.inSync"),
        ("Failed", "status.failed"),
        ("Waiting", "status.waitingEvents"),
    ],
    "unity-catalog-metadata-tables": [
        ("Table", "tableFullName"),
        ("State", "state"),
        ("Data Contract", "dataContractExternalId"),
        ("Element", "dataContractElement"),
        ("Last Written", "lastWrittenAt"),
    ],
    "unity-catalog-metadata-queue": [
        ("Event", "eventType"),
        ("Resource", "externalId"),
        ("Since", "since"),
        ("Attempts", "attempts"),
        ("Next Attempt", "nextAttemptAt"),
        ("Error", "lastError"),
    ],
    "integration-runs": [
        ("ID", "ingestionRunId"),
        ("Status", "status"),
        ("Started", "startedAt"),
        ("Completed", "completedAt"),
        ("Processed", "assetsProcessed"),
        ("Created", "assetsCreated"),
        ("Updated", "assetsUpdated"),
        ("Deleted", "assetsDeleted"),
    ],
    "git-credentials": [
        ("ID", "id"),
        ("External ID", "externalId"),
        ("Type", "gitConnectionType"),
        ("Host", "host"),
        ("Token Name", "tokenName"),
    ],
    "semantic-namespaces": [
        ("Namespace", "namespace"),
        ("Name", "name"),
        ("Team", "team"),
        ("Read-only", "read_only"),
    ],
    "semantic-concepts": [
        ("ID", "id"),
        ("Name", "name"),
        ("Kind", "kind"),
        ("Group", "group"),
        ("Status", "status"),
    ],
    "semantic-relationships": [
        ("ID", "id"),
        ("Name", "name"),
        ("Type", "type"),
        ("Multiplicity", "multiplicity"),
    ],
    "lineage": [
        ("Event Type", "eventType"),
        ("Event Time", "eventTime"),
        ("Job", "job.name"),
        ("Namespace", "job.namespace"),
    ],
    "usage": [],
}


def _get_nested(data: dict, key: str) -> str:
    """Get a nested value from a dict using dot notation."""
    parts = key.split(".")
    current = data
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return ""
    return str(current) if current is not None else ""


def print_resource(data: dict, resource_type: str, fmt: OutputFormat) -> None:
    """Print a single resource."""
    if fmt != OutputFormat.table:
        print_data(data, fmt)
        return

    columns = RESOURCE_COLUMNS.get(resource_type, [])
    if columns:
        table = Table(show_header=True)
        for header, _ in columns:
            table.add_column(header)
        table.add_row(*[_get_nested(data, key) for _, key in columns])
        console.print(table)
    else:
        console.print_json(json.dumps(data))


def print_resource_list(
    data: list[dict],
    resource_type: str,
    fmt: OutputFormat,
    has_next_page: bool = False,
    page: int = 0,
    title: str | None = None,
) -> None:
    """Print a list of resources."""
    if fmt != OutputFormat.table:
        print_data(data, fmt)
        return

    columns = RESOURCE_COLUMNS.get(resource_type, [])
    if not columns:
        console.print_json(json.dumps(data))
        return

    table = Table(show_header=True, title=title or f"{resource_type} (page {page})")
    for header, _ in columns:
        table.add_column(header)
    for item in data:
        table.add_row(*[_get_nested(item, key) for _, key in columns])
    console.print(table)

    if has_next_page:
        console.print(f"\nMore results available. Use --page {page + 1} to see the next page.")


def print_blast_radius(data: dict, fmt: OutputFormat, title: str) -> None:
    """Print what merging a branch would affect: the impacts as a table, the counts below it."""
    if fmt != OutputFormat.table:
        print_data(data, fmt)
        return

    impacts = [{**impact, "causes": ", ".join(impact.get("causes") or [])} for impact in data.get("impacts") or []]
    if impacts:
        print_resource_list(impacts, "blast-radius-impacts", fmt, title=title)
    else:
        console.print("Merging the branch affects nothing beyond it.")
    for label, key in (
        ("Affected data products you may not see", "hidden_data_product_count"),
        ("Data products further downstream", "downstream_data_product_count"),
    ):
        if data.get(key):
            console.print(f"{label}: {data[key]}")


def print_success(message: str) -> None:
    console.print(f"[green]{message}[/green]")


def print_link(url: str) -> None:
    if url:
        console.print(f"Open {url}")


def print_error(message: str) -> None:
    error_console.print(f"[red]Error: {message}[/red]")
