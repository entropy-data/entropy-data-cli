"""Writing integrations of every kind.

The integrations that write from Entropy Data to a data platform each have a resource of their own
(`/api/integrations/<kind>`), all with the same shape: list and inspect them, create or change one from a file,
see what they wrote and the queue of changes they have not written yet, and retry or discard.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.table import Table

from entropy_data.output import (
    OutputFormat,
    console,
    print_data,
    print_resource,
    print_resource_list,
    print_success,
)
from entropy_data.util import read_body

integration_writers_app = typer.Typer(no_args_is_help=True)

RESOURCE_TYPE = "writer-integrations"
QUEUE_TYPE = "unity-catalog-metadata-queue"


@dataclass(frozen=True)
class WriterKind:
    """What the API of one kind of writing integration offers besides list, get, put and delete."""

    description: str
    # The lists of what the integration wrote, the first one being the default of `written`.
    written: tuple[str, ...]
    retry_failed: str
    has_queue: bool = True


KINDS: dict[str, WriterKind] = {
    "unity-catalog-metadata": WriterKind(
        "Data contract metadata to Databricks Unity Catalog", ("tables",), "tables/retry-failed"
    ),
    "unity-catalog-access": WriterKind(
        "Access agreements as grants in Databricks Unity Catalog",
        ("access-agreements", "access-groups", "team-groups"),
        "access-agreements/retry-failed",
        has_queue=False,
    ),
    "databricks-knowledge-pages": WriterKind(
        "Semantic namespaces as domains and pages in Databricks Discover", ("items",), "items/retry-failed"
    ),
    "knowledge-catalog-metadata": WriterKind(
        "Data contract metadata to Google Cloud Knowledge Catalog", ("items",), "items/retry-failed"
    ),
    "glue-catalog-metadata": WriterKind(
        "Data contract metadata to the AWS Glue Data Catalog", ("tables",), "tables/retry-failed"
    ),
    "glue-business-context": WriterKind(
        "Business context to the AWS Glue Data Catalog", ("tables", "glossaries"), "tables/retry-failed"
    ),
    "snowflake-metadata": WriterKind("Data contract metadata to Snowflake", ("tables",), "tables/retry-failed"),
    "snowflake-access": WriterKind(
        "Access agreements as grants in Snowflake",
        ("access-agreements", "access-roles", "team-roles"),
        "access-agreements/retry-failed",
        has_queue=False,
    ),
    "postgres-metadata": WriterKind("Data contract metadata to PostgreSQL", ("tables",), "tables/retry-failed"),
    "fabric-ontology": WriterKind(
        "Semantic namespaces to an ontology in Microsoft Fabric", ("items",), "items/retry-failed"
    ),
}

KindArgument = Annotated[str, typer.Argument(help="The kind of writing integration; see 'writers kinds'.")]
IdArgument = Annotated[str, typer.Argument(help="Integration externalId.")]
OutputOption = Annotated[Optional[OutputFormat], typer.Option("--output", "-o", help="Output format.")]


def _kind(name: str) -> WriterKind:
    kind = KINDS.get(name)
    if kind is None:
        raise typer.BadParameter(f"Unknown kind '{name}'. Kinds: {', '.join(KINDS)}.")
    return kind


def _path(name: str) -> str:
    _kind(name)
    return f"integrations/{name}"


def _print_rows(rows: list[dict], fmt: OutputFormat, title: str) -> None:
    """A table of the fields the rows have: the kinds differ in what they write, and so do the fields."""
    if fmt != OutputFormat.table:
        print_data(rows, fmt)
        return
    columns: list[str] = []
    for row in rows:
        for key, value in row.items():
            if key not in columns and not isinstance(value, (dict, list)):
                columns.append(key)
    table = Table(show_header=True, title=title)
    for column in columns:
        table.add_column(column)
    for row in rows:
        table.add_row(*["" if row.get(column) is None else str(row.get(column)) for column in columns])
    console.print(table)


@integration_writers_app.command("kinds")
def list_kinds(output: OutputOption = None) -> None:
    """List the kinds of writing integrations, with what each one lists as written."""
    from entropy_data.cli import get_output_format

    rows = [
        {"kind": name, "writes": kind.description, "written": ", ".join(kind.written)} for name, kind in KINDS.items()
    ]
    _print_rows(rows, output or get_output_format(), "kinds of writing integrations")


@integration_writers_app.command("list")
def list_integrations(
    kind: KindArgument,
    enabled: Annotated[
        Optional[bool],
        typer.Option("--enabled/--disabled", help="Filter to integrations that write, or those switched off."),
    ] = None,
    output: OutputOption = None,
) -> None:
    """List the writing integrations of a kind."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        path = _path(kind)
        params: dict = {}
        if enabled is not None:
            params["enabled"] = "true" if enabled else "false"
        data, _ = get_client().list_resources(path, params=params)
        print_resource_list(data, RESOURCE_TYPE, fmt, title=f"{kind} integrations")
    except Exception as e:
        handle_error(e)


@integration_writers_app.command("get")
def get_integration(kind: KindArgument, external_id: IdArgument, output: OutputOption = None) -> None:
    """Get an integration with its settings, its credential (secret excluded) and its status."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        data = get_client().get_resource(_path(kind), external_id)
        print_resource(data, RESOURCE_TYPE, fmt)
    except Exception as e:
        handle_error(e)


@integration_writers_app.command("put")
def put_integration(
    kind: KindArgument,
    external_id: IdArgument,
    file: Annotated[
        Optional[Path],
        typer.Option(
            "--file",
            "-f",
            help="JSON or YAML file (use - for stdin) with the integration as 'writers get' prints it: `name`, "
            "`credential`, `enabled` and the settings of its kind. The secret of the credential goes into the file; "
            "'get' never prints it. `status` and other keys the API does not take are left out.",
        ),
    ] = None,
    name: Annotated[Optional[str], typer.Option("--name", help="Display name; overrides the file's.")] = None,
    enabled: Annotated[
        Optional[bool],
        typer.Option("--enabled/--disabled", help="Whether the integration writes; overrides the file's."),
    ] = None,
) -> None:
    """Create or update a writing integration.

    On create the credential is required. On update, what the file leaves out stays as it is stored, so a file with
    `name` alone renames the integration.
    """
    from entropy_data.cli import get_client, handle_error

    try:
        path = _path(kind)
        body: dict = read_body(file) if file else {}
        # A file saved from 'get' carries what the API answers but does not take.
        body.pop("status", None)
        if name is not None:
            body["name"] = name
        if enabled is not None:
            body["enabled"] = enabled
        if not body.get("name"):
            raise typer.BadParameter("A name is required: pass --name or a file with `name`.")
        get_client().put_resource(path, external_id, body)
        print_success(f"Integration '{external_id}' saved.")
    except Exception as e:
        handle_error(e)


@integration_writers_app.command("delete")
def delete_integration(kind: KindArgument, external_id: IdArgument) -> None:
    """Delete an integration with its queue, its records of what it wrote and its task; what was written stays."""
    from entropy_data.cli import get_client, handle_error

    try:
        get_client().delete_resource(_path(kind), external_id)
        print_success(f"Integration '{external_id}' deleted.")
    except Exception as e:
        handle_error(e)


@integration_writers_app.command("written")
def list_written(
    kind: KindArgument,
    external_id: IdArgument,
    what: Annotated[
        Optional[str],
        typer.Option("--what", help="Which list, for a kind with several; see 'writers kinds'. Default: the first."),
    ] = None,
    state: Annotated[Optional[str], typer.Option("--state", help="Filter by state, such as in_sync or failed.")] = None,
    output: OutputOption = None,
) -> None:
    """List what the integration wrote, with the state of the last write."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        writer = _kind(kind)
        chosen = what or writer.written[0]
        if chosen not in writer.written:
            raise typer.BadParameter(f"'{kind}' lists {', '.join(writer.written)}, not '{chosen}'.")
        params: dict = {}
        if state:
            params["state"] = state
        data, _ = get_client().list_resources(f"{_path(kind)}/{external_id}/{chosen}", params=params)
        _print_rows(data, fmt, f"{chosen} of {external_id}")
    except Exception as e:
        handle_error(e)


@integration_writers_app.command("queue")
def list_queue(kind: KindArgument, external_id: IdArgument, output: OutputOption = None) -> None:
    """List the changes the integration has not written yet, oldest first."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        _require_queue(kind)
        data, _ = get_client().list_resources(f"{_path(kind)}/{external_id}/queue")
        print_resource_list(data, QUEUE_TYPE, fmt, title=f"queue of {external_id}")
    except Exception as e:
        handle_error(e)


@integration_writers_app.command("retry-failed")
def retry_failed(kind: KindArgument, external_id: IdArgument) -> None:
    """Write again what failed in the last write."""
    from entropy_data.cli import get_client, handle_error

    try:
        writer = _kind(kind)
        result = get_client().post_action_json(_path(kind), external_id, writer.retry_failed)
        print_success(result.get("message") or f"{result.get('count', 0)} are written again.")
    except Exception as e:
        handle_error(e)


@integration_writers_app.command("discard-queue")
def discard_queue(kind: KindArgument, external_id: IdArgument) -> None:
    """Drop every change that waits for the integration; later changes are written as usual."""
    from entropy_data.cli import get_client, handle_error

    try:
        _require_queue(kind)
        result = get_client().post_action_json(_path(kind), external_id, "queue/discard")
        print_success(result.get("message") or f"{result.get('count', 0)} queue entries discarded.")
    except Exception as e:
        handle_error(e)


def _require_queue(name: str) -> None:
    if not _kind(name).has_queue:
        raise typer.BadParameter(f"'{name}' has no queue: it works the access agreements directly.")
