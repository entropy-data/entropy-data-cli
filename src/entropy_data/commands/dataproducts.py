"""Data products commands."""

from pathlib import Path
from typing import Annotated, Optional

import typer

from entropy_data.output import (
    OutputFormat,
    console,
    print_data,
    print_link,
    print_resource,
    print_resource_list,
    print_success,
    print_warnings,
)
from entropy_data.util import read_body

dataproducts_app = typer.Typer(no_args_is_help=True)
RESOURCE_PATH = "dataproducts"
RESOURCE_TYPE = "dataproducts"


@dataproducts_app.command("list")
def list_dataproducts(
    page: Annotated[int, typer.Option("--page", "-p", help="Page number (0-indexed).")] = 0,
    query: Annotated[Optional[str], typer.Option("--query", "-q", help="Search term.")] = None,
    status: Annotated[Optional[str], typer.Option("--status", help="Filter by status.")] = None,
    tag: Annotated[Optional[str], typer.Option("--tag", help="Filter by tag.")] = None,
    team: Annotated[
        Optional[list[str]],
        typer.Option("--team", help="Filter by owning team ID. Repeat for several teams."),
    ] = None,
    domain: Annotated[
        Optional[list[str]],
        typer.Option("--domain", help="Filter by domain ID. Repeat for several domains."),
    ] = None,
    type: Annotated[
        Optional[list[str]],
        typer.Option("--type", help="Filter by data product type (e.g. source-aligned). Repeat for several types."),
    ] = None,
    sort: Annotated[Optional[str], typer.Option("--sort", help="Sort field.")] = None,
    output: Annotated[Optional[OutputFormat], typer.Option("--output", "-o", help="Output format.")] = None,
) -> None:
    """List all data products."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        client = get_client()
        params = {"p": page}
        if query:
            params["q"] = query
        if status:
            params["status"] = status
        if tag:
            params["tag"] = tag
        if team:
            params["teamId"] = team
        if domain:
            params["domainId"] = domain
        if type:
            params["type"] = type
        if sort:
            params["sort"] = sort
        data, has_next = client.list_resources(RESOURCE_PATH, params=params)
        print_resource_list(data, RESOURCE_TYPE, fmt, has_next_page=has_next, page=page)
    except Exception as e:
        handle_error(e)


@dataproducts_app.command("get")
def get_dataproduct(
    id: Annotated[str, typer.Argument(help="Data product ID.")],
    output: Annotated[Optional[OutputFormat], typer.Option("--output", "-o", help="Output format.")] = None,
) -> None:
    """Get a data product by ID."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        client = get_client()
        data = client.get_resource(RESOURCE_PATH, id)
        print_resource(data, RESOURCE_TYPE, fmt)
    except Exception as e:
        handle_error(e)


@dataproducts_app.command("put")
def put_dataproduct(
    id: Annotated[str, typer.Argument(help="Data product ID.")],
    file: Annotated[Path, typer.Option("--file", "-f", help="JSON or YAML file (use - for stdin).")] = ...,
) -> None:
    """Create or update a data product."""
    from entropy_data.cli import get_client, handle_error

    try:
        body = read_body(file)
        client = get_client()
        location, data = client.put_resource_with_response(RESOURCE_PATH, id, body)
        print_success(f"Data product '{id}' saved.")
        print_warnings(data)
        print_link(location)
    except Exception as e:
        handle_error(e)


@dataproducts_app.command("delete")
def delete_dataproduct(
    id: Annotated[str, typer.Argument(help="Data product ID.")],
) -> None:
    """Delete a data product."""
    from entropy_data.cli import get_client, handle_error

    try:
        client = get_client()
        client.delete_resource(RESOURCE_PATH, id)
        print_success(f"Data product '{id}' deleted.")
    except Exception as e:
        handle_error(e)


@dataproducts_app.command("import-from-git")
def import_dataproduct_from_git(
    file: Annotated[
        Optional[Path],
        typer.Option("--file", "-f", help="JSON or YAML file with the GitImportRequest body (use - for stdin)."),
    ] = None,
    repository_url: Annotated[
        Optional[str], typer.Option("--repository-url", help="URL of the Git repository.")
    ] = None,
    repository_path: Annotated[
        Optional[str], typer.Option("--repository-path", help="Path to the YAML file in the repository.")
    ] = None,
    repository_branch: Annotated[
        Optional[str], typer.Option("--repository-branch", help="Branch. Defaults to 'main'.")
    ] = None,
    git_connection_type: Annotated[
        Optional[str],
        typer.Option(
            "--git-connection-type",
            help="github | gitlab | bitbucket | azuredevops. Required without --git-credential-external-id.",
        ),
    ] = None,
    host: Annotated[Optional[str], typer.Option("--host", help="Host of a self-hosted git provider.")] = None,
    git_credential_external_id: Annotated[
        Optional[str],
        typer.Option(
            "--git-credential-external-id",
            help="External ID of a stored git credential to use.",
        ),
    ] = None,
) -> None:
    """Import a data product from a Git repository."""
    from entropy_data.cli import get_client, handle_error
    from entropy_data.commands.datacontracts import _build_git_import_body

    body = _build_git_import_body(
        file=file,
        repository_url=repository_url,
        repository_path=repository_path,
        repository_branch=repository_branch,
        git_connection_type=git_connection_type,
        host=host,
        git_credential_external_id=git_credential_external_id,
    )

    try:
        client = get_client()
        client.post_resource("dataproducts/import/git", body)
        print_success("Data product imported from Git.")
    except Exception as e:
        handle_error(e)


@dataproducts_app.command("import-from-assets")
def import_dataproduct_from_assets(
    asset: Annotated[
        Optional[list[str]],
        typer.Option(
            "--asset",
            "-a",
            help=(
                "ID of an asset to import. Repeatable. A schema stands for all its tables; "
                "otherwise name tables of one schema, or one Power BI report or semantic model."
            ),
        ),
    ] = None,
    owner: Annotated[Optional[str], typer.Option("--owner", help="ID of the team that owns the data product.")] = None,
    id: Annotated[
        Optional[str],
        typer.Option("--id", help="ID of the data product. Left out, it is derived from the name of the asset."),
    ] = None,
    name: Annotated[
        Optional[str], typer.Option("--name", help="Name of the data product. Left out, the name of the asset.")
    ] = None,
    description: Annotated[
        Optional[str], typer.Option("--description", help="Description of the data product.")
    ] = None,
    type: Annotated[
        Optional[str],
        typer.Option("--type", help="ID of the data product type. Left out, the default of the organization."),
    ] = None,
    related_asset: Annotated[
        Optional[list[str]],
        typer.Option(
            "--related-asset",
            help=(
                "ID of a related Power BI artifact to import as a data product of its own. Repeatable. "
                "A dry run lists the candidates; none is imported unless named."
            ),
        ),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Show what the import would create, and write nothing."),
    ] = False,
    file: Annotated[
        Optional[Path],
        typer.Option(
            "--file",
            "-f",
            help="JSON or YAML file with the request body (use - for stdin). The options above override its values.",
        ),
    ] = None,
    output: Annotated[Optional[OutputFormat], typer.Option("--output", "-o", help="Output format.")] = None,
) -> None:
    """Import assets of the catalog as a data product, as the wizard "Import from Asset" does.

    Creates the data product with one output port over the assets, a data contract with the same ID built
    from their columns, and, for a semantic model of another tool, its semantic model. Find the assets with
    'entropy-data assets list', check the selection with --dry-run, then import:

        entropy-data assets list --source snowflake --type snowflake_schema --query sales -o json
        entropy-data dataproducts import-from-assets --asset snowflake-prod.SALES.ORDERS --owner sales --dry-run
        entropy-data dataproducts import-from-assets --asset snowflake-prod.SALES.ORDERS --owner sales --id orders

    The import never overwrites: an ID that a data product or data contract already has is refused. Change
    the imported data product afterwards with 'entropy-data dataproducts put'.
    """
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        body = _build_asset_import_body(
            file=file,
            assets=asset,
            owner=owner,
            id=id,
            name=name,
            description=description,
            type=type,
            related_assets=related_asset,
            dry_run=dry_run,
        )
        client = get_client()
        response = client.http.request("POST", "/api/dataproducts/import/assets", json=body)
        result = response.json()
        if fmt != OutputFormat.table:
            print_data(result, fmt)
            return
        _print_asset_import(result)
        print_link(response.headers.get("location-html"))
    except Exception as e:
        handle_error(e)


def _build_asset_import_body(
    file: Optional[Path],
    assets: Optional[list[str]],
    owner: Optional[str],
    id: Optional[str],
    name: Optional[str],
    description: Optional[str],
    type: Optional[str],
    related_assets: Optional[list[str]],
    dry_run: bool,
) -> dict:
    """Assemble the body of POST /api/dataproducts/import/assets from --file, with the options on top."""
    body: dict = read_body(file) if file is not None else {}
    options = {
        "assets": assets or None,
        "owner": owner,
        "id": id,
        "name": name,
        "description": description,
        "type": type,
        "relatedAssets": related_assets or None,
    }
    body.update({key: value for key, value in options.items() if value is not None})
    # --dry-run only ever turns a dry run on, so that a file with dryRun: true stays one.
    if dry_run:
        body["dryRun"] = True
    if not body.get("assets") or not body.get("owner"):
        raise typer.BadParameter("Provide at least one --asset and the --owner, or a --file that has them.")
    return body


def _print_asset_import(result: dict) -> None:
    """Say in a few lines what the import created, or with a dry run what it would create."""
    data_product = result["dataProduct"]
    dry_run = bool(result.get("dryRun"))
    created, also = ("would be imported", "would be created") if dry_run else ("imported", "created")
    if dry_run:
        console.print("[yellow]Dry run: nothing was written.[/yellow]")
    print_success(
        f"Data product '{data_product['id']}' ({data_product['name']}) {created} "
        f"with status {data_product['status']}, owned by {data_product['owner']}."
    )
    if data_product.get("type"):
        console.print(f"Type: {data_product['type']}")
    if result.get("dataContractId"):
        console.print(f"Data contract '{result['dataContractId']}' {also}.")
    if result.get("semanticModelSourceAsset"):
        console.print(f"Semantic model {also} from asset '{result['semanticModelSourceAsset']}', if it converts.")
    console.print(f"Output port assets: {', '.join(result.get('outputPortAssets') or [])}")
    for related in result.get("relatedAssets") or []:
        label = f"Related asset '{related['id']}' ({related.get('type')})"
        if related.get("skipped"):
            console.print(f"{label}: skipped, a data product '{related['dataProductId']}' exists.")
        elif related.get("selected"):
            console.print(f"{label}: {created} as data product '{related['dataProductId']}'.")
        else:
            console.print(f"{label}: not imported. Add --related-asset {related['id']} to import it too.")


@dataproducts_app.command("star")
def star_dataproduct(
    id: Annotated[str, typer.Argument(help="Data product ID.")],
) -> None:
    """Star a data product (requires a user-scoped API key)."""
    from entropy_data.cli import get_client, handle_error

    try:
        get_client().sdk.data_products.star(id)
        print_success(f"Starred data product '{id}'.")
    except Exception as e:
        handle_error(e)


@dataproducts_app.command("unstar")
def unstar_dataproduct(
    id: Annotated[str, typer.Argument(help="Data product ID.")],
) -> None:
    """Remove your star from a data product (requires a user-scoped API key)."""
    from entropy_data.cli import get_client, handle_error

    try:
        get_client().sdk.data_products.unstar(id)
        print_success(f"Unstarred data product '{id}'.")
    except Exception as e:
        handle_error(e)


@dataproducts_app.command("star-status")
def star_status_dataproduct(
    id: Annotated[str, typer.Argument(help="Data product ID.")],
    output: Annotated[Optional[OutputFormat], typer.Option("--output", "-o", help="Output format.")] = None,
) -> None:
    """Show the star count and whether you starred a data product."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        print_resource(get_client().sdk.data_products.get_star(id), "star-status", fmt)
    except Exception as e:
        handle_error(e)


@dataproducts_app.command("stargazers")
def stargazers_dataproduct(
    id: Annotated[str, typer.Argument(help="Data product ID.")],
    output: Annotated[Optional[OutputFormat], typer.Option("--output", "-o", help="Output format.")] = None,
) -> None:
    """List the users who starred a data product (organization owners only)."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        print_resource_list(get_client().sdk.data_products.stargazers(id), "stargazers", fmt)
    except Exception as e:
        handle_error(e)


from entropy_data.commands.gitconnections import make_gitconnection_app  # noqa: E402

dataproducts_app.add_typer(
    make_gitconnection_app(RESOURCE_PATH, "Data product"),
    name="gitconnection",
    help="Manage the git connection.",
)
