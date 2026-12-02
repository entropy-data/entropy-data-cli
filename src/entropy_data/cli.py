"""Entropy Data CLI — main application entry point."""

import logging
import sys
from typing import Annotated, Optional
from urllib.parse import urlsplit
from urllib.request import getproxies, proxy_bypass

import httpx
import typer
from dotenv import find_dotenv, load_dotenv
from rich.console import Console

from entropy_data import __version__
from entropy_data.client import ApiError, EntropyDataClient
from entropy_data.config import ConfigurationError, resolve_connection
from entropy_data.output import OutputFormat, print_data

# Global state shared across commands
_connection_name: str | None = None
_cli_api_key: str | None = None
_cli_host: str | None = None
_output_format: OutputFormat = OutputFormat.table
_debug: bool = False
_timeout: int | None = None
_trust_env: bool = True

error_console = Console(stderr=True)


def get_client() -> EntropyDataClient:
    """Create an API client from the resolved connection config."""
    config = resolve_connection(
        connection_name=_connection_name,
        cli_api_key=_cli_api_key,
        cli_host=_cli_host,
    )
    return EntropyDataClient(config, timeout=_timeout, trust_env=_trust_env)


def client_for_connection(name: str) -> EntropyDataClient:
    """Create an API client for a specific named connection (for `sync --source/--target`).

    Resolves the connection by name only — the global --api-key/--host overrides
    target the primary connection and must not bleed into a second endpoint.
    """
    config = resolve_connection(connection_name=name)
    return EntropyDataClient(config, timeout=_timeout, trust_env=_trust_env)


def get_output_format() -> OutputFormat:
    return _output_format


def get_trust_env() -> bool:
    return _trust_env


def _configured_proxy(url: str | None) -> str | None:
    """The proxy the environment names for this URL, without its credentials. None if the host is reached directly."""
    if not url or not _trust_env:
        return None
    target = urlsplit(url)
    proxies = getproxies()
    proxy = proxies.get(target.scheme) or proxies.get("all")
    if not proxy or proxy_bypass(target.hostname or ""):
        return None
    parts = urlsplit(proxy if "://" in proxy else f"http://{proxy}")
    return f"{parts.scheme}://{parts.netloc.rpartition('@')[2]}"


def _request_url(e: httpx.RequestError) -> str | None:
    try:
        return str(e.request.url)
    except RuntimeError:
        return None


def _proxy_authentication_message(proxy: str | None) -> str:
    return (
        f"The proxy {proxy or 'in front of the API'} requires authentication (HTTP 407). "
        "Put the credentials into the proxy URL, for example http://user:password@proxy.example.com:8080."
    )


def handle_error(e: Exception) -> None:
    """Handle errors with appropriate output and exit codes.

    Errors always go to stderr. With -o json/yaml they are written as a structured
    document, so scripts and agents can parse failures the same way as results.
    """
    if _debug:
        raise e
    message = str(e)
    details: dict = {}
    if isinstance(e, ConfigurationError):
        kind, label, exit_code = "configuration_error", "Configuration error", 2
    elif isinstance(e, ApiError) and e.status_code == 407:
        kind, label, exit_code = "proxy_error", "Proxy error", 1
        proxy = _configured_proxy(e.url)
        message = _proxy_authentication_message(proxy)
        details = {"status": e.status_code, "url": e.url, "proxy": proxy}
    elif isinstance(e, ApiError):
        kind, label, exit_code = "api_error", "API error", 1
        details = {"status": e.status_code, "url": e.url}
    elif isinstance(e, httpx.ProxyError):
        kind, label, exit_code = "proxy_error", "Proxy error", 1
        url = _request_url(e)
        proxy = _configured_proxy(url)
        # For an https:// host the proxy answers the CONNECT request, so its 407 arrives as a failed tunnel.
        asks_for_credentials = str(e).startswith("407")
        message = (
            _proxy_authentication_message(proxy)
            if asks_for_credentials
            else f"The proxy {proxy or 'in front of the API'} refused the connection: {e}"
        )
        details = {"status": 407 if asks_for_credentials else None, "url": url, "proxy": proxy}
    elif isinstance(e, (httpx.ConnectError, httpx.ConnectTimeout)):
        kind, label, exit_code = "connection_error", "Connection error", 1
        url = _request_url(e)
        proxy = _configured_proxy(url)
        target = urlsplit(url) if url else None
        message = (
            f"Could not connect to {target.scheme}://{target.netloc}: {e}" if target else f"Could not connect: {e}"
        )
        if proxy:
            message += (
                f". A proxy is configured for this host ({proxy}): "
                "check that it is reachable, or list the host in NO_PROXY to connect directly."
            )
        details = {"url": url, "proxy": proxy}
    else:
        kind, label, exit_code = "error", "Error", 1
    if _output_format != OutputFormat.table:
        error: dict = {"type": kind, "message": message}
        error.update({key: value for key, value in details.items() if value is not None})
        print_data({"error": error}, _output_format, stream=sys.stderr)
    else:
        error_console.print(f"[red]{label}: {message}[/red]", highlight=False, soft_wrap=True)
    raise SystemExit(exit_code)


def version_callback(value: bool) -> None:
    if value:
        print(f"entropy-data {__version__}")
        raise typer.Exit()


def inject_system_truststore() -> None:
    """Verify TLS using the operating system's certificate trust store instead of the
    bundled CA certificates. This lets the CLI work behind corporate proxies or with
    internal CAs whose root certificates are installed in the OS trust store but not in
    the certifi bundle that httpx uses by default."""
    try:
        import truststore
    except ImportError:
        error_console.print("[red]--system-truststore requires the 'truststore' package, which is not installed.[/red]")
        raise typer.Exit(code=1)
    truststore.inject_into_ssl()


app = typer.Typer(
    name="entropy-data",
    help="CLI for Entropy Data.",
    no_args_is_help=True,
    rich_markup_mode="rich",
)


@app.callback()
def main(
    version: Annotated[
        Optional[bool],
        typer.Option("--version", "-v", help="Show version and exit.", callback=version_callback, is_eager=True),
    ] = None,
    connection: Annotated[Optional[str], typer.Option("--connection", "-c", help="Named connection to use.")] = None,
    api_key: Annotated[Optional[str], typer.Option("--api-key", help="API key (overrides config and env).")] = None,
    host: Annotated[Optional[str], typer.Option("--host", help="API host URL (overrides config and env).")] = None,
    output: Annotated[OutputFormat, typer.Option("--output", "-o", help="Output format.")] = OutputFormat.table,
    debug: Annotated[bool, typer.Option("--debug", help="Enable debug output.")] = False,
    timeout: Annotated[
        Optional[int],
        typer.Option(
            "--timeout",
            min=1,
            help="Seconds to wait for each API response (default 30, or longer where a command needs it, "
            "e.g. datacontracts test). Raise it for large documents such as a whole semantic ontology.",
            envvar="ENTROPY_DATA_TIMEOUT",
        ),
    ] = None,
    system_truststore: Annotated[
        bool,
        typer.Option(
            "--system-truststore",
            help="Verify TLS using the operating system's certificate trust store "
            "instead of the bundled CA certificates (e.g. behind a corporate proxy or internal CA).",
            envvar="ENTROPY_DATA_SYSTEM_TRUSTSTORE",
        ),
    ] = False,
    trust_env: Annotated[
        bool,
        typer.Option(
            "--trust-env/--no-trust-env",
            help="Honor the proxy and certificate environment variables (HTTP_PROXY, HTTPS_PROXY, ALL_PROXY, "
            "NO_PROXY, SSL_CERT_FILE, SSL_CERT_DIR). Use --no-trust-env to ignore them and connect directly.",
            envvar="ENTROPY_DATA_TRUST_ENV",
        ),
    ] = True,
) -> None:
    """Entropy Data CLI — manage your data platform from the command line."""
    global _connection_name, _cli_api_key, _cli_host, _output_format, _debug, _timeout, _trust_env
    # usecwd: find the .env where the user runs the CLI, not next to the installed package.
    load_dotenv(find_dotenv(usecwd=True))
    _connection_name = connection
    _cli_api_key = api_key
    _cli_host = host
    _output_format = output
    _debug = debug
    _timeout = timeout
    _trust_env = trust_env
    if debug:
        logging.basicConfig(level=logging.DEBUG, stream=sys.stderr)
    if system_truststore:
        inject_system_truststore()


# Register command groups
from entropy_data.commands.access import access_app  # noqa: E402
from entropy_data.commands.api_keys import api_keys_app  # noqa: E402
from entropy_data.commands.assets import assets_app  # noqa: E402
from entropy_data.commands.certifications import certifications_app  # noqa: E402
from entropy_data.commands.classifications import classifications_app  # noqa: E402
from entropy_data.commands.connection import connection_app  # noqa: E402
from entropy_data.commands.connectors import connectors_app  # noqa: E402
from entropy_data.commands.costs import costs_app  # noqa: E402
from entropy_data.commands.custom_quality_checks import custom_quality_checks_app  # noqa: E402
from entropy_data.commands.datacontracts import datacontracts_app  # noqa: E402
from entropy_data.commands.dataproductbuilders import dataproductbuilders_app  # noqa: E402
from entropy_data.commands.dataproducts import dataproducts_app  # noqa: E402
from entropy_data.commands.definitions import definitions_app  # noqa: E402
from entropy_data.commands.events import events_app  # noqa: E402
from entropy_data.commands.example_data import example_data_app  # noqa: E402
from entropy_data.commands.import_export import apply_app, export_app, import_app  # noqa: E402
from entropy_data.commands.insights import insights_app  # noqa: E402
from entropy_data.commands.integrations import integrations_app  # noqa: E402
from entropy_data.commands.lineage import lineage_app  # noqa: E402
from entropy_data.commands.organization import organization_app  # noqa: E402
from entropy_data.commands.policies import policies_app  # noqa: E402
from entropy_data.commands.schemas import schemas_app  # noqa: E402
from entropy_data.commands.search import search_app  # noqa: E402
from entropy_data.commands.semanticmodels import semanticmodels_app  # noqa: E402
from entropy_data.commands.semantics import semantics_app  # noqa: E402
from entropy_data.commands.settings import settings_app  # noqa: E402
from entropy_data.commands.sourcesystems import sourcesystems_app  # noqa: E402
from entropy_data.commands.sync import sync_command  # noqa: E402
from entropy_data.commands.tags import tags_app  # noqa: E402
from entropy_data.commands.teams import teams_app  # noqa: E402
from entropy_data.commands.test_results import test_results_app  # noqa: E402
from entropy_data.commands.usage import usage_app  # noqa: E402
from entropy_data.commands.usecases import usecases_app  # noqa: E402

app.add_typer(connection_app, name="connection", help="Manage connections.")
app.add_typer(teams_app, name="teams", help="Manage teams.")
app.add_typer(dataproducts_app, name="dataproducts", help="Manage data products.")
app.add_typer(datacontracts_app, name="datacontracts", help="Manage data contracts.")
app.add_typer(access_app, name="access", help="Manage access (data usage agreements).")
app.add_typer(sourcesystems_app, name="sourcesystems", help="Manage source systems.")
app.add_typer(definitions_app, name="definitions", help="Manage definitions.")
app.add_typer(certifications_app, name="certifications", help="Manage certifications.")
app.add_typer(classifications_app, name="classifications", help="Manage classification schemes.")
app.add_typer(policies_app, name="policies", help="Manage policies.")
app.add_typer(
    dataproductbuilders_app,
    name="dataproductbuilders",
    help="EXPERIMENTAL Manage data product builders.",
)
app.add_typer(example_data_app, name="example-data", help="Manage example data.")
app.add_typer(usecases_app, name="usecases", help="PREVIEW Manage use cases.")
app.add_typer(
    custom_quality_checks_app,
    name="custom-quality-checks",
    help="Get custom quality checks as the YAML files datacontract-cli reads.",
)
app.add_typer(test_results_app, name="test-results", help="Manage test results.")
app.add_typer(costs_app, name="costs", help="Manage costs.")
app.add_typer(assets_app, name="assets", help="Manage data assets.")
app.add_typer(tags_app, name="tags", help="Manage tags.")
app.add_typer(api_keys_app, name="api-keys", help="Manage API keys.")
app.add_typer(connectors_app, name="connectors", help="Manage connectors.")
app.add_typer(integrations_app, name="integrations", help="Manage native data-platform integrations.")
app.add_typer(organization_app, name="organization", help="Get organization details.")
app.add_typer(settings_app, name="settings", help="Manage organization settings.")
app.add_typer(events_app, name="events", help="Poll events.")
app.add_typer(lineage_app, name="lineage", help="Manage lineage (OpenLineage events).")
app.add_typer(
    schemas_app,
    name="schemas",
    help="Get the JSON Schemas that data contracts (ODCS) and data products (ODPS) validate against.",
)
app.add_typer(search_app, name="search", help="Search across resources.")
app.add_typer(insights_app, name="insights", help="EXPERIMENTAL Insights dashboards and semantic models.")
app.add_typer(semantics_app, name="semantics", help="EXPERIMENTAL semantics API.")
app.add_typer(
    semanticmodels_app, name="semanticmodels", help="Manage semantic models, their branches and git connection."
)
app.add_typer(usage_app, name="usage", help="Manage usage (OpenTelemetry traces).")
app.add_typer(import_app, name="import", help="Import organization exports.")
app.add_typer(export_app, name="export", help="Export organization state to a local YAML tree.")
app.add_typer(
    apply_app,
    name="apply",
    help="Apply a local export directory tree to an instance (folder name = resource kind).",
)

from entropy_data.resources import RESOURCE_ORDER as _RESOURCE_ORDER  # noqa: E402

_SYNC_HELP = (
    "Sync selected portable organization state from a source to a target connection.\n\n"
    "Nothing is copied unless named with --include (sync copies nothing by default).\n\n"
    "Supported resources: " + ", ".join(r.name for r in _RESOURCE_ORDER) + ".\n\n"
    "Not synced — users & team members, API keys, git credentials, integration and connector "
    "credentials, usage, costs, test results, events, and lineage (per-instance identity, secrets, "
    "or telemetry); the vanity URL, host, plan, and SSO of an organization stay with the instance. "
    "SCIM mapping, notification channels, connectors, and integrations are not supported yet.\n\n"
    "Order: enablers before content, rules after it. organization-settings and team-roles come first, "
    "and the switches of organization-features are written before the content; the whole "
    "organization-features document (with its policies, such as managedTagsPolicy) and the "
    "customization follow after it, so neither rejects the content being copied."
)
app.command(name="sync", help=_SYNC_HELP)(sync_command)
