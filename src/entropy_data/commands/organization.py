"""Organization commands."""

import base64
import json
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.table import Table

from entropy_data.output import (
    OutputFormat,
    console,
    print_data,
    print_error,
    print_resource,
    print_resource_list,
    print_success,
)
from entropy_data.util import read_body

organization_app = typer.Typer(no_args_is_help=True)
members_app = typer.Typer(no_args_is_help=True)
features_app = typer.Typer(no_args_is_help=True)
FEATURES_PATH = "/api/organization/features"


@organization_app.command("get")
def get_organization(
    output: Annotated[Optional[OutputFormat], typer.Option("--output", "-o", help="Output format.")] = None,
) -> None:
    """Get settings of the organization the current API key is bound to."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        data = get_client().http.get_json("/api/organization/settings")
        if fmt != OutputFormat.table:
            print_data(data, fmt)
            return

        table = Table(show_header=False)
        table.add_column("Field", style="cyan")
        table.add_column("Value")
        for key in ("vanityUrl", "host", "fullName", "logoUrl", "supportEmailAddress", "language", "brand", "plan"):
            value = data.get(key)
            if value:
                table.add_row(key, str(value))
        sso = data.get("sso")
        if sso:
            table.add_row("sso.issuer", sso.get("issuer", ""))
            if sso.get("tenant"):
                table.add_row("sso.tenant", sso["tenant"])
            if sso.get("autoJoin") is not None:
                table.add_row("sso.autoJoin", str(sso["autoJoin"]))
        console.print(table)
    except Exception as e:
        handle_error(e)


SETTINGS_PATH = "/api/organization/settings"
# Media types of a logo by file extension, for its data URL; the server checks the bytes themselves.
LOGO_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
}
# What `put` and `set` change. The vanity URL, host, brand, plan, and SSO are read-only here.
SETTABLE_FIELDS = ("fullName", "logoUrl", "supportEmailAddress", "language")


@organization_app.command("put")
def put_organization(
    file: Annotated[Path, typer.Option("--file", "-f", help="JSON or YAML file (use - for stdin).")] = ...,
) -> None:
    """Replace the organization's name, logo, support email address, and language.

    The body is the document `get --output yaml` prints; only fullName, logoUrl,
    supportEmailAddress, and language are sent, everything else in it is ignored. A field the file
    leaves out is cleared (fullName is required). To change one field, use `set`. Needs an
    organization-scoped API key of an organization owner.

    logoUrl takes a URL, or the logo itself as a base64 data URL (data:image/svg+xml;base64,…),
    which the server stores like a logo uploaded on the settings page.
    """
    from entropy_data.cli import get_client, handle_error

    try:
        body = read_body(file)
        get_client().http.put_json(SETTINGS_PATH, {k: body.get(k) for k in SETTABLE_FIELDS})
        print_success("Organization settings saved.")
    except Exception as e:
        handle_error(e)


@organization_app.command("set")
def set_organization(
    full_name: Annotated[Optional[str], typer.Option("--full-name", help="Display name of the organization.")] = None,
    logo_url: Annotated[Optional[str], typer.Option("--logo-url", help="URL of the logo ('' removes it).")] = None,
    logo_file: Annotated[
        Optional[Path],
        typer.Option(
            "--logo-file",
            help="Upload a logo from a file (PNG, JPEG, GIF, or SVG, at most 1 MB); stored like a logo uploaded on the settings page.",
            exists=True,
            dir_okay=False,
            readable=True,
        ),
    ] = None,
    support_email: Annotated[
        Optional[str], typer.Option("--support-email", help="Support email address ('' removes it).")
    ] = None,
    language: Annotated[
        Optional[str], typer.Option("--language", help="Language tag, e.g. de ('' follows the instance default).")
    ] = None,
) -> None:
    """Change single organization settings, keeping the others.

    Reads the current settings, changes the fields given, and writes them back, e.g.
    `entropy-data organization set --full-name "Acme Corp" --logo-file logo.svg`.

    --logo-file sends the file as a base64 data URL in logoUrl; the server stores it like a logo
    uploaded on the settings page and sets logoUrl to the stored image. --logo-url links an image
    hosted elsewhere.
    """
    from entropy_data.cli import get_client, handle_error

    changes = {
        k: v
        for k, v in {
            "fullName": full_name,
            "logoUrl": logo_url,
            "supportEmailAddress": support_email,
            "language": language,
        }.items()
        if v is not None
    }
    if logo_file is not None:
        if logo_url is not None:
            print_error("Give either --logo-file or --logo-url, not both.")
            raise typer.Exit(2)
        changes["logoUrl"] = logo_data_url(logo_file)
    if not changes:
        print_error(
            "Nothing to change: give at least one of --full-name, --logo-url, --logo-file, --support-email, --language."
        )
        raise typer.Exit(2)
    try:
        client = get_client()
        current = client.http.get_json(SETTINGS_PATH) or {}
        body = {k: current.get(k) for k in SETTABLE_FIELDS}
        body.update({k: (v or None) for k, v in changes.items()})
        client.http.put_json(SETTINGS_PATH, body)
        saved = ["logo (uploaded)" if k == "logoUrl" and logo_file is not None else k for k in sorted(changes)]
        print_success("Organization settings saved: " + ", ".join(saved) + ".")
    except Exception as e:
        handle_error(e)


def logo_data_url(file: Path) -> str:
    """The file as a base64 data URL, the form in which the API takes an uploaded logo."""
    media_type = LOGO_TYPES.get(file.suffix.lower(), "application/octet-stream")
    return f"data:{media_type};base64," + base64.b64encode(file.read_bytes()).decode("ascii")


@members_app.command("list")
def list_members(
    page: Annotated[int, typer.Option("--page", "-p", help="Page number (0-indexed).")] = 0,
    output: Annotated[Optional[OutputFormat], typer.Option("--output", "-o", help="Output format.")] = None,
) -> None:
    """List organization members."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        client = get_client()
        data, has_next = client.list_resources("organization/members", params={"p": page})
        print_resource_list(data, "organization-members", fmt, has_next_page=has_next, page=page)
    except Exception as e:
        handle_error(e)


@members_app.command("get")
def get_member(
    email_address: Annotated[str, typer.Argument(help="Email address of the member.")],
    output: Annotated[Optional[OutputFormat], typer.Option("--output", "-o", help="Output format.")] = None,
) -> None:
    """Get an organization member by email address."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        client = get_client()
        data = client.get_resource("organization/members", email_address)
        print_resource(data, "organization-members", fmt)
    except Exception as e:
        handle_error(e)


organization_app.add_typer(members_app, name="members", help="Manage organization members.")


@features_app.command("get")
def get_features(
    output: Annotated[Optional[OutputFormat], typer.Option("--output", "-o", help="Output format.")] = None,
) -> None:
    """Show the organization's feature configuration.

    Policies and switches such as the change process, managed tags, auto-approval, Use Cases, MCP
    and the Quality Score. An empty value means the feature uses its default. `--output yaml`
    prints the document `put` takes.
    """
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        data = get_client().http.get_json(FEATURES_PATH)
        if fmt != OutputFormat.table:
            print_data(data, fmt)
            return

        table = Table(show_header=False)
        table.add_column("Feature", style="cyan")
        table.add_column("Value")
        for key, value in data.items():
            if isinstance(value, (list, dict)):
                value = json.dumps(value)
            table.add_row(key, "" if value is None else str(value))
        console.print(table)
    except Exception as e:
        handle_error(e)


@features_app.command("put")
def put_features(
    file: Annotated[Path, typer.Option("--file", "-f", help="JSON or YAML file (use - for stdin).")] = ...,
) -> None:
    """Replace the organization's feature configuration.

    The body is the document `get --output yaml` prints. It replaces the whole configuration: a
    feature the file leaves out goes back to its default. To change one feature, `get`, edit and
    `put` the whole document. The data contract test runner credentials are never changed.
    """
    from entropy_data.cli import get_client, handle_error

    try:
        body = read_body(file)
        get_client().http.put_json(FEATURES_PATH, body)
        print_success("Organization features saved.")
    except Exception as e:
        handle_error(e)


organization_app.add_typer(
    features_app,
    name="features",
    help="Get or set the organization's feature configuration (policies and feature switches).",
)


from entropy_data.commands.git_credentials import make_git_credentials_app  # noqa: E402

organization_app.add_typer(
    make_git_credentials_app("organization"),
    name="git-credentials",
    help="Manage organization-level git credentials.",
)
