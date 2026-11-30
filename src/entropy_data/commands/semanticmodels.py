"""Semantic models: the Ossie documents of the organization, with their branches and git connection."""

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
)
from entropy_data.util import read_body

semanticmodels_app = typer.Typer(no_args_is_help=True)
branches_app = typer.Typer(no_args_is_help=True)

RESOURCE_PATH = "semanticmodels"
RESOURCE_TYPE = "semanticmodels"
BRANCHES_TYPE = "semanticmodel-branches"
CHANGES_TYPE = "semanticmodel-branch-changes"
CONFLICTS_TYPE = "semanticmodel-branch-conflicts"

ID_HELP = "Semantic model ID."
BRANCH_HELP = "Branch name."
FILE_HELP = "Ossie document as JSON or YAML (use - for stdin)."

IdArgument = Annotated[str, typer.Argument(help=ID_HELP)]
BranchArgument = Annotated[str, typer.Argument(help=BRANCH_HELP)]
OutputOption = Annotated[Optional[OutputFormat], typer.Option("--output", "-o", help="Output format.")]


def _model_path(id: str) -> str:
    from entropy_data.client import _validate_resource_id

    _validate_resource_id(id)
    return f"{RESOURCE_PATH}/{id}"


def _branches_path(id: str) -> str:
    return f"{_model_path(id)}/branches"


def _branch_path(id: str, branch: str) -> str:
    from entropy_data.client import _validate_resource_id

    _validate_resource_id(branch)
    return f"{_branches_path(id)}/{branch}"


def _print_warnings(data: object) -> None:
    """What did not block the save, such as links to the ontology that do not resolve."""
    for warning in (data.get("warnings") if isinstance(data, dict) else None) or []:
        console.print(f"[yellow]Warning: {warning}[/yellow]")


@semanticmodels_app.command("list")
def list_semanticmodels(
    page: Annotated[int, typer.Option("--page", "-p", help="Page number (0-indexed).")] = 0,
    output: OutputOption = None,
) -> None:
    """List all semantic models."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        data, has_next = get_client().list_resources(RESOURCE_PATH, params={"p": page})
        print_resource_list(data, RESOURCE_TYPE, fmt, has_next_page=has_next, page=page)
    except Exception as e:
        handle_error(e)


@semanticmodels_app.command("get")
def get_semanticmodel(id: IdArgument, output: OutputOption = None) -> None:
    """Get a semantic model as its Ossie document."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        data = get_client().get_resource(RESOURCE_PATH, id)
        print_resource(data, RESOURCE_TYPE, fmt)
    except Exception as e:
        handle_error(e)


@semanticmodels_app.command("yaml")
def yaml_semanticmodel(
    id: IdArgument,
    out_file: Annotated[
        Optional[Path], typer.Option("--file", "-f", help="Write YAML to this file. Defaults to stdout.")
    ] = None,
    branch: Annotated[
        Optional[str], typer.Option("--branch", "-b", help="Read this branch instead of the semantic model itself.")
    ] = None,
) -> None:
    """Get a semantic model as semantic_model.yaml."""
    from entropy_data.cli import get_client, handle_error

    try:
        path = _model_path(id) if branch is None else _branch_path(id, branch)
        text = get_client().http.get_text(f"/api/{path}/semantic_model.yaml")
        if out_file is not None:
            out_file.write_text(text)
            print_success(f"Semantic model '{id}' written to {out_file}.")
        else:
            print(text)
    except Exception as e:
        handle_error(e)


@semanticmodels_app.command("put")
def put_semanticmodel(
    id: IdArgument,
    file: Annotated[Path, typer.Option("--file", "-f", help=FILE_HELP)] = ...,
) -> None:
    """Create or update a semantic model with a complete Ossie document.

    The owner team is the `owner` in the root ENTROPY_DATA extension of the document. A document with another ID
    renames an existing semantic model.
    """
    from entropy_data.cli import get_client, handle_error

    try:
        # Not put_resource: it would set the document's id to the one in the path, and a rename is a document with another id.
        response = get_client().http.put_json(f"/api/{_model_path(id)}", read_body(file))
        print_success(f"Semantic model '{id}' saved.")
        _print_warnings(response.data)
        print_link(response.location_html)
    except Exception as e:
        handle_error(e)


@semanticmodels_app.command("delete")
def delete_semanticmodel(id: IdArgument) -> None:
    """Delete a semantic model."""
    from entropy_data.cli import get_client, handle_error

    try:
        get_client().delete_resource(RESOURCE_PATH, id)
        print_success(f"Semantic model '{id}' deleted.")
    except Exception as e:
        handle_error(e)


@semanticmodels_app.command("import-from-git")
def import_semanticmodel_from_git(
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
        typer.Option("--git-credential-external-id", help="External ID of a stored git credential to use."),
    ] = None,
) -> None:
    """Import a semantic model from a Git repository."""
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
        get_client().post_resource(f"{RESOURCE_PATH}/import/git", body)
        print_success("Semantic model imported from Git.")
    except Exception as e:
        handle_error(e)


# ─── Branches ────────────────────────────────────────────────────────────────


@branches_app.command("list")
def list_branches(id: IdArgument, output: OutputOption = None) -> None:
    """List the branches of a semantic model."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        data, _ = get_client().list_resources(_branches_path(id))
        print_resource_list(data, BRANCHES_TYPE, fmt, title=f"Branches of {id}")
    except Exception as e:
        handle_error(e)


@branches_app.command("create")
def create_branch(id: IdArgument, branch: BranchArgument, output: OutputOption = None) -> None:
    """Cut a branch from a semantic model. The branch starts as a copy of its document."""
    from entropy_data.cli import get_client, get_output_format, handle_error
    from entropy_data.client import _validate_resource_id

    fmt = output or get_output_format()
    try:
        _validate_resource_id(branch)
        data = get_client().http.request("POST", f"/api/{_branches_path(id)}", json={"name": branch}).json()
        if fmt == OutputFormat.table:
            print_success(f"Branch '{branch}' of semantic model '{id}' created.")
        print_resource(data, BRANCHES_TYPE, fmt)
    except Exception as e:
        handle_error(e)


@branches_app.command("get")
def get_branch(id: IdArgument, branch: BranchArgument, output: OutputOption = None) -> None:
    """Show a branch: how much it changes, whether the model moved since, and whether it conflicts."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        data = get_client().get_resource(_branches_path(id), branch)
        print_resource(data, BRANCHES_TYPE, fmt)
    except Exception as e:
        handle_error(e)


@branches_app.command("delete")
def delete_branch(id: IdArgument, branch: BranchArgument) -> None:
    """Delete a branch and everything authored on it. The semantic model is untouched."""
    from entropy_data.cli import get_client, handle_error

    try:
        get_client().delete_resource(_branches_path(id), branch)
        print_success(f"Branch '{branch}' of semantic model '{id}' deleted.")
    except Exception as e:
        handle_error(e)


@branches_app.command("yaml")
def yaml_branch(
    id: IdArgument,
    branch: BranchArgument,
    out_file: Annotated[
        Optional[Path], typer.Option("--file", "-f", help="Write YAML to this file. Defaults to stdout.")
    ] = None,
) -> None:
    """Get the branch's document as semantic_model.yaml."""
    from entropy_data.cli import get_client, handle_error

    try:
        text = get_client().http.get_text(f"/api/{_branch_path(id, branch)}/semantic_model.yaml")
        if out_file is not None:
            out_file.write_text(text)
            print_success(f"Branch '{branch}' of semantic model '{id}' written to {out_file}.")
        else:
            print(text)
    except Exception as e:
        handle_error(e)


@branches_app.command("put")
def put_branch(
    id: IdArgument,
    branch: BranchArgument,
    file: Annotated[Path, typer.Option("--file", "-f", help=FILE_HELP)] = ...,
) -> None:
    """Replace the branch's document with a complete Ossie document. The semantic model itself is untouched."""
    from entropy_data.cli import get_client, handle_error

    try:
        get_client().http.put_json(f"/api/{_branch_path(id, branch)}/document", read_body(file))
        print_success(f"Branch '{branch}' of semantic model '{id}' updated.")
    except Exception as e:
        handle_error(e)


@branches_app.command("changes")
def changes_of_branch(id: IdArgument, branch: BranchArgument, output: OutputOption = None) -> None:
    """List what the branch changes against the semantic model, element by element."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        data, _ = get_client().list_resources(f"{_branch_path(id, branch)}/changes")
        print_resource_list(data, CHANGES_TYPE, fmt, title=f"Changes on {branch}")
    except Exception as e:
        handle_error(e)


@branches_app.command("conflicts")
def conflicts_of_branch(id: IdArgument, branch: BranchArgument, output: OutputOption = None) -> None:
    """List the elements that the branch and the semantic model changed in different ways."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        data, _ = get_client().list_resources(f"{_branch_path(id, branch)}/conflicts")
        print_resource_list(data, CONFLICTS_TYPE, fmt, title=f"Conflicts on {branch}")
    except Exception as e:
        handle_error(e)


@branches_app.command("rebase")
def rebase_branch(
    id: IdArgument,
    branch: BranchArgument,
    mine: Annotated[
        Optional[list[str]],
        typer.Option("--mine", help="Element key of a conflict the branch wins. Repeat for several."),
    ] = None,
    theirs: Annotated[
        Optional[list[str]],
        typer.Option("--theirs", help="Element key of a conflict the semantic model wins. Repeat for several."),
    ] = None,
    output: OutputOption = None,
) -> None:
    """Update the branch from the semantic model. Conflicts are reported; resolve them with --mine and --theirs."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    both = sorted(set(mine or []) & set(theirs or []))
    if both:
        raise typer.BadParameter(f"A conflict takes one side, not both: {', '.join(both)}.")

    fmt = output or get_output_format()
    resolutions = {key: "mine" for key in mine or []} | {key: "theirs" for key in theirs or []}
    try:
        body = {"resolutions": resolutions} if resolutions else None
        data = get_client().post_action_json(_branches_path(id), branch, "rebase", body=body)
        if fmt == OutputFormat.table:
            if data.get("conflicted"):
                console.print(f"[yellow]Branch '{branch}' conflicts with semantic model '{id}'.[/yellow]")
            else:
                print_success(f"Branch '{branch}' updated from semantic model '{id}'.")
        print_resource(data, BRANCHES_TYPE, fmt)
    except Exception as e:
        handle_error(e)


@branches_app.command("merge")
def merge_branch(id: IdArgument, branch: BranchArgument, output: OutputOption = None) -> None:
    """Merge the branch: save its document as the semantic model and delete the branch."""
    from entropy_data.cli import get_client, get_output_format, handle_error

    fmt = output or get_output_format()
    try:
        response = get_client().http.post_json(f"/api/{_branch_path(id, branch)}/merge")
        if fmt == OutputFormat.table:
            print_success(f"Branch '{branch}' merged into semantic model '{id}'.")
            _print_warnings(response.data)
            print_link(response.location_html)
        else:
            print_data(response.data or {}, fmt)
    except Exception as e:
        handle_error(e)


from entropy_data.commands.gitconnections import make_gitconnection_app  # noqa: E402

semanticmodels_app.add_typer(
    make_gitconnection_app(RESOURCE_PATH, "Semantic model"),
    name="gitconnection",
    help="Manage the git connection of a semantic model.",
)
semanticmodels_app.add_typer(
    branches_app,
    name="branches",
    help="Branches of a semantic model: cut, author, review and merge a draft of its document.",
)
