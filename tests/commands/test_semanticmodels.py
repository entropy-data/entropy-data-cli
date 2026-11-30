"""Tests for the semantic model commands, their branches and git connection."""

import json

import httpx
import respx
from typer.testing import CliRunner

import entropy_data.config as cfg
from entropy_data.cli import app

runner = CliRunner()
BASE_URL = "https://api.entropy-data.com"
PATH = f"{BASE_URL}/api/semanticmodels"

CRM = {"version": "0.3.0.dev0", "name": "crm", "datasets": [{"name": "CUSTOMERS", "source": "crm.public.customers"}]}
BRANCH = {
    "name": "add-aov",
    "semantic_model_id": "crm",
    "change_count": 1,
    "behind_model": False,
    "conflicted": False,
    "conflicts": [],
}


def _setup(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")


def _models(*args):
    return runner.invoke(app, ["semanticmodels", *args])


@respx.mock
def test_list_get_and_yaml(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    respx.get(PATH).mock(return_value=httpx.Response(200, json=[CRM]))
    respx.get(f"{PATH}/crm").mock(return_value=httpx.Response(200, json=CRM))
    respx.get(f"{PATH}/crm/semantic_model.yaml").mock(return_value=httpx.Response(200, text="name: crm\n"))
    respx.get(f"{PATH}/crm/branches/add-aov/semantic_model.yaml").mock(
        return_value=httpx.Response(200, text="name: crm\n# branch\n")
    )

    result = _models("list", "--page", "2", "-o", "json")
    assert result.exit_code == 0, result.output
    assert "p=2" in str(respx.calls[0].request.url)
    assert json.loads(result.output)[0]["name"] == "crm"

    result = _models("get", "crm", "-o", "json")
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["datasets"][0]["name"] == "CUSTOMERS"

    result = _models("yaml", "crm")
    assert result.exit_code == 0 and "name: crm" in result.output
    out = tmp_path / "crm.yaml"
    result = _models("yaml", "crm", "--branch", "add-aov", "--file", str(out))
    assert result.exit_code == 0 and "# branch" in out.read_text()


@respx.mock
def test_put_sends_the_document_as_written_and_shows_warnings(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    respx.put(f"{PATH}/crm").mock(
        return_value=httpx.Response(
            200,
            json={"warnings": ["The concept crm/customer does not exist."]},
            headers={"location-html": "https://app.entropy-data.com/acme/semanticmodels/crm"},
        )
    )
    file = tmp_path / "crm.yaml"
    file.write_text("id: customers\nversion: 0.3.0.dev0\nname: Customers\ndatasets: []\n")

    result = _models("put", "crm", "--file", str(file))
    assert result.exit_code == 0, result.output
    # A document with another id renames the model, so the id is sent as it is in the file.
    assert json.loads(respx.calls[0].request.content)["id"] == "customers"
    assert "does not exist" in result.output and "semanticmodels/crm" in result.output


@respx.mock
def test_delete_and_import_from_git(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    delete = respx.delete(f"{PATH}/crm").mock(return_value=httpx.Response(204))
    respx.post(f"{PATH}/import/git").mock(return_value=httpx.Response(201, json={}))

    assert _models("delete", "crm").exit_code == 0 and delete.called
    result = _models(
        "import-from-git",
        "--repository-url",
        "https://github.com/acme/models",
        "--repository-path",
        "crm/semantic_model.yaml",
        "--git-credential-external-id",
        "github",
    )
    assert result.exit_code == 0, result.output
    assert json.loads(respx.calls[1].request.content) == {
        "repositoryUrl": "https://github.com/acme/models",
        "repositoryPath": "crm/semantic_model.yaml",
        "gitCredentialExternalId": "github",
    }
    assert _models("import-from-git", "--repository-url", "https://github.com/acme/models").exit_code != 0


@respx.mock
def test_gitconnection_reads_and_pulls(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    connection = {"repositoryUrl": "https://github.com/acme/models", "repositoryPath": "crm/semantic_model.yaml"}
    respx.get(f"{PATH}/crm/gitconnection").mock(return_value=httpx.Response(200, json=connection))
    pull = respx.post(f"{PATH}/crm/gitconnection/pull").mock(return_value=httpx.Response(200, json=connection))

    result = _models("gitconnection", "get", "crm", "-o", "json")
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["repositoryPath"] == "crm/semantic_model.yaml"
    result = _models("gitconnection", "pull", "crm")
    assert result.exit_code == 0 and pull.called, result.output


@respx.mock
def test_a_branch_is_created_written_reviewed_and_merged(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    branch = f"{PATH}/crm/branches/add-aov"
    respx.get(f"{PATH}/crm/branches").mock(return_value=httpx.Response(200, json=[BRANCH]))
    respx.post(f"{PATH}/crm/branches").mock(return_value=httpx.Response(201, json=BRANCH))
    respx.get(branch).mock(return_value=httpx.Response(200, json=BRANCH))
    respx.get(f"{branch}/semantic_model.yaml").mock(return_value=httpx.Response(200, text="name: crm\n# branch\n"))
    respx.put(f"{branch}/document").mock(return_value=httpx.Response(200, json=BRANCH))
    change = {"key": "metric:aov", "element_type": "metric", "name": "aov", "op": "add", "impact": "additive"}
    respx.get(f"{branch}/changes").mock(return_value=httpx.Response(200, json=[{**change, "fields": []}]))
    respx.post(f"{branch}/merge").mock(return_value=httpx.Response(200, json={"changed": ["metric:aov"]}))
    delete = respx.delete(branch).mock(return_value=httpx.Response(204))

    result = _models("branches", "list", "crm", "-o", "json")
    assert result.exit_code == 0 and json.loads(result.output)[0]["name"] == "add-aov", result.output

    result = _models("branches", "create", "crm", "add-aov", "-o", "json")
    assert result.exit_code == 0, result.output
    assert json.loads(respx.calls[1].request.content) == {"name": "add-aov"}

    assert _models("branches", "get", "crm", "add-aov", "-o", "json").exit_code == 0
    result = _models("branches", "yaml", "crm", "add-aov")
    assert result.exit_code == 0 and "# branch" in result.output, result.output

    file = tmp_path / "crm.json"
    file.write_text(json.dumps(CRM))
    result = _models("branches", "put", "crm", "add-aov", "--file", str(file))
    assert result.exit_code == 0, result.output
    assert json.loads(respx.calls[4].request.content) == CRM

    result = _models("branches", "changes", "crm", "add-aov")
    assert result.exit_code == 0 and "metric:aov" in result.output, result.output

    result = _models("branches", "merge", "crm", "add-aov", "-o", "json")
    assert result.exit_code == 0 and json.loads(result.output) == {"changed": ["metric:aov"]}, result.output
    assert _models("branches", "delete", "crm", "add-aov").exit_code == 0 and delete.called


@respx.mock
def test_rebase_reports_conflicts_and_sends_their_resolutions(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    branch = f"{PATH}/crm/branches/add-aov"
    conflict = {"key": "metric:revenue", "element_type": "metric", "name": "revenue", "reason": "both changed"}
    conflicted = {**BRANCH, "conflicted": True, "conflicts": [{**conflict, "values": []}]}
    rebase = respx.post(f"{branch}/rebase").mock(
        side_effect=[httpx.Response(200, json=conflicted), httpx.Response(200, json=BRANCH)]
    )
    respx.get(f"{branch}/conflicts").mock(return_value=httpx.Response(200, json=[{**conflict, "values": []}]))

    result = _models("branches", "rebase", "crm", "add-aov")
    assert result.exit_code == 0 and "conflicts with" in result.output, result.output
    assert rebase.calls[0].request.content == b""

    result = _models("branches", "conflicts", "crm", "add-aov")
    assert result.exit_code == 0 and "metric:revenue" in result.output, result.output

    result = _models(
        "branches", "rebase", "crm", "add-aov", "--mine", "metric:revenue", "--theirs", "field:CUSTOMERS::email"
    )
    assert result.exit_code == 0 and "updated from" in result.output, result.output
    assert json.loads(rebase.calls[1].request.content) == {
        "resolutions": {"metric:revenue": "mine", "field:CUSTOMERS::email": "theirs"}
    }

    result = _models("branches", "rebase", "crm", "add-aov", "--mine", "metric:revenue", "--theirs", "metric:revenue")
    assert result.exit_code != 0
    assert rebase.call_count == 2
