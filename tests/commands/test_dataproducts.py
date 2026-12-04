"""Tests for dataproducts commands."""

import json

import httpx
import respx
from typer.testing import CliRunner

import entropy_data.config as cfg
from entropy_data.cli import app

runner = CliRunner()
BASE_URL = "https://api.entropy-data.com"


@respx.mock
def test_dataproducts_import_from_git_flags(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    respx.post(f"{BASE_URL}/api/dataproducts/import/git").mock(
        return_value=httpx.Response(201, json={"gitConnectionId": "abc"})
    )
    result = runner.invoke(
        app,
        [
            "dataproducts",
            "import-from-git",
            "--repository-url",
            "https://github.com/x/y",
            "--repository-path",
            "products/orders.yaml",
            "--git-connection-type",
            "github",
            "--repository-branch",
            "develop",
        ],
    )
    assert result.exit_code == 0
    body = json.loads(respx.calls[0].request.content)
    assert body == {
        "repositoryUrl": "https://github.com/x/y",
        "repositoryPath": "products/orders.yaml",
        "gitConnectionType": "github",
        "repositoryBranch": "develop",
    }


@respx.mock
def test_dataproducts_import_from_git_file(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    respx.post(f"{BASE_URL}/api/dataproducts/import/git").mock(
        return_value=httpx.Response(201, json={"gitConnectionId": "abc"})
    )
    body_file = tmp_path / "import.json"
    body_file.write_text(
        json.dumps(
            {
                "repositoryUrl": "https://github.com/x/y",
                "repositoryPath": "products/orders.yaml",
                "gitConnectionType": "github",
            }
        )
    )
    result = runner.invoke(app, ["dataproducts", "import-from-git", "--file", str(body_file)])
    assert result.exit_code == 0


ASSET_IMPORT_RESULT = {
    "dryRun": False,
    "dataProduct": {"id": "orders", "name": "Orders", "owner": "sales", "type": "source-aligned", "status": "draft"},
    "dataContractId": "orders",
    "outputPortAssets": ["sf.SALES.ORDERS.ORDER_LINES", "sf.SALES.ORDERS.CUSTOMERS"],
    "relatedAssets": [],
}


@respx.mock
def test_dataproducts_import_from_assets_sends_the_selection_and_says_what_was_created(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    respx.post(f"{BASE_URL}/api/dataproducts/import/assets").mock(
        return_value=httpx.Response(
            201,
            json=ASSET_IMPORT_RESULT,
            headers={"location-html": "https://app.entropy-data.com/acme/dataproducts/orders"},
        )
    )
    result = runner.invoke(
        app,
        [
            "dataproducts",
            "import-from-assets",
            "--asset",
            "sf.SALES.ORDERS",
            "--owner",
            "sales",
            "--id",
            "orders",
            "--name",
            "Orders",
        ],
    )
    assert result.exit_code == 0
    assert json.loads(respx.calls[0].request.content) == {
        "assets": ["sf.SALES.ORDERS"],
        "owner": "sales",
        "id": "orders",
        "name": "Orders",
    }
    output = " ".join(result.output.split())
    assert "Data product 'orders' (Orders) imported with status draft, owned by sales." in output
    assert "Data contract 'orders' created." in output
    assert "sf.SALES.ORDERS.ORDER_LINES, sf.SALES.ORDERS.CUSTOMERS" in output
    assert "https://app.entropy-data.com/acme/dataproducts/orders" in output


@respx.mock
def test_dataproducts_import_from_assets_dry_run_writes_nothing_and_offers_related_assets(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    dry_run = {
        "dryRun": True,
        "dataProduct": {
            "id": "finance-report",
            "name": "Finance Report",
            "owner": "finance",
            "type": "powerbi-report",
            "status": "active",
        },
        "outputPortAssets": ["pbi.report"],
        "relatedAssets": [
            {
                "id": "pbi.model",
                "name": "Finance Model",
                "type": "powerbi_semantic_model",
                "dataProductId": "finance-model",
                "selected": False,
                "skipped": False,
            }
        ],
    }
    respx.post(f"{BASE_URL}/api/dataproducts/import/assets").mock(return_value=httpx.Response(200, json=dry_run))
    result = runner.invoke(
        app, ["dataproducts", "import-from-assets", "-a", "pbi.report", "--owner", "finance", "--dry-run"]
    )
    assert result.exit_code == 0
    assert json.loads(respx.calls[0].request.content) == {"assets": ["pbi.report"], "owner": "finance", "dryRun": True}
    output = " ".join(result.output.split())
    assert "Dry run: nothing was written." in output
    assert "Data product 'finance-report' (Finance Report) would be imported with status active" in output
    assert "Data contract" not in output
    assert "Add --related-asset pbi.model to import it too." in output


@respx.mock
def test_dataproducts_import_from_assets_json_prints_the_response(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    respx.post(f"{BASE_URL}/api/dataproducts/import/assets").mock(
        return_value=httpx.Response(201, json=ASSET_IMPORT_RESULT)
    )
    result = runner.invoke(
        app,
        ["dataproducts", "import-from-assets", "--asset", "sf.SALES.ORDERS", "--owner", "sales", "-o", "json"],
    )
    assert result.exit_code == 0
    assert json.loads(result.output) == ASSET_IMPORT_RESULT


@respx.mock
def test_dataproducts_import_from_assets_file_with_options_on_top(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    respx.post(f"{BASE_URL}/api/dataproducts/import/assets").mock(
        return_value=httpx.Response(201, json=ASSET_IMPORT_RESULT)
    )
    body_file = tmp_path / "import.yaml"
    body_file.write_text("assets:\n  - pbi.report\nowner: finance\nrelatedAssets:\n  - pbi.model\ndryRun: true\n")
    result = runner.invoke(
        app, ["dataproducts", "import-from-assets", "--file", str(body_file), "--owner", "controlling"]
    )
    assert result.exit_code == 0
    assert json.loads(respx.calls[0].request.content) == {
        "assets": ["pbi.report"],
        "owner": "controlling",
        "relatedAssets": ["pbi.model"],
        # The file asks for a dry run; leaving out --dry-run does not turn it off
        "dryRun": True,
    }


@respx.mock
def test_dataproducts_import_from_assets_needs_an_asset_and_an_owner(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    route = respx.post(f"{BASE_URL}/api/dataproducts/import/assets").mock(return_value=httpx.Response(201))
    result = runner.invoke(app, ["dataproducts", "import-from-assets", "--asset", "sf.SALES.ORDERS"])
    assert result.exit_code != 0
    assert not route.called


@respx.mock
def test_dataproducts_import_from_assets_reports_a_refusal(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    respx.post(f"{BASE_URL}/api/dataproducts/import/assets").mock(
        return_value=httpx.Response(
            409, json={"status": 409, "detail": "A data product with the id 'orders' already exists"}
        )
    )
    result = runner.invoke(
        app, ["dataproducts", "import-from-assets", "--asset", "sf.SALES.ORDERS", "--owner", "sales"]
    )
    assert result.exit_code == 1
    assert "A data product with the id 'orders' already exists" in " ".join(result.output.split())


@respx.mock
def test_dataproducts_star(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    respx.put(f"{BASE_URL}/api/dataproducts/orders/star").mock(return_value=httpx.Response(204))
    result = runner.invoke(app, ["dataproducts", "star", "orders"])
    assert result.exit_code == 0
    assert "Starred" in result.output


@respx.mock
def test_dataproducts_unstar(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    respx.delete(f"{BASE_URL}/api/dataproducts/orders/star").mock(return_value=httpx.Response(204))
    result = runner.invoke(app, ["dataproducts", "unstar", "orders"])
    assert result.exit_code == 0
    assert "Unstarred" in result.output


@respx.mock
def test_dataproducts_star_status(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    respx.get(f"{BASE_URL}/api/dataproducts/orders/star").mock(
        return_value=httpx.Response(200, json={"count": 7, "starredByMe": True})
    )
    result = runner.invoke(app, ["dataproducts", "star-status", "orders", "--output", "json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert data == {"count": 7, "starredByMe": True}


@respx.mock
def test_dataproducts_stargazers(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")
    respx.get(f"{BASE_URL}/api/dataproducts/orders/stargazers").mock(
        return_value=httpx.Response(
            200, json=[{"userId": "alice", "fullName": "Alice A"}, {"userId": "bob", "fullName": "Bob B"}]
        )
    )
    result = runner.invoke(app, ["dataproducts", "stargazers", "orders"])
    assert result.exit_code == 0
    assert "alice" in result.output
    assert "Bob B" in result.output


def test_dataproducts_help():
    result = runner.invoke(app, ["dataproducts", "--help"])
    assert result.exit_code == 0
    assert "import-from-git" in result.output
    assert "gitconnection" in result.output
    assert "star" in result.output
    assert "stargazers" in result.output
