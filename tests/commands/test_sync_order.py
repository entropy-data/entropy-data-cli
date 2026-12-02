"""The order of apply dir (and sync): enablers before the content, rules after it."""

import json

import httpx
import respx
import yaml
from typer.testing import CliRunner

import entropy_data.config as cfg
from entropy_data.cli import app
from entropy_data.resources import FEATURE_POLICY_FIELDS, RESOURCE_ORDER

runner = CliRunner()
BASE_URL = "https://api.entropy-data.com"
FEATURES = f"{BASE_URL}/api/organization/features"
TAGS = f"{BASE_URL}/api/tags"
DATAPRODUCTS = f"{BASE_URL}/api/dataproducts"


def _setup(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")


def _write(root, name, filename, body):
    (root / name).mkdir(parents=True, exist_ok=True)
    (root / name / filename).write_text(yaml.safe_dump(body))


def test_organization_features_stays_last_and_names_its_policies():
    assert RESOURCE_ORDER[-1].name == "organization-features"
    assert "managedTagsPolicy" in FEATURE_POLICY_FIELDS


@respx.mock
def test_apply_writes_switches_first_and_policies_after_the_content(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    tree = tmp_path / "tree"
    _write(tree, "tags", "pii.yaml", {"id": "pii", "name": "PII"})
    _write(tree, "dataproducts", "orders.yaml", {"id": "orders", "name": "Orders"})
    _write(
        tree,
        "organization-features",
        "organization-features.yaml",
        {"managedTagsPolicy": "managed-tags-required", "qualityScoreEnabled": True},
    )

    target = {"managedTagsPolicy": None, "changeProcessMode": "direct-editing-allowed"}
    respx.get(FEATURES).mock(return_value=httpx.Response(200, json=target))
    features_put = respx.put(FEATURES).mock(return_value=httpx.Response(200, json={}))
    respx.put(f"{TAGS}/pii").mock(return_value=httpx.Response(200))
    respx.put(f"{DATAPRODUCTS}/orders").mock(return_value=httpx.Response(200))

    result = runner.invoke(app, ["apply", "dir", str(tree), "--include", "tags,dataproducts,organization-features"])
    assert result.exit_code == 0, result.output

    early, final = (json.loads(c.request.content) for c in features_put.calls)
    # Switches first; the target keeps the policies it has set until the content is in.
    assert early == {"qualityScoreEnabled": True, "changeProcessMode": "direct-editing-allowed"}
    assert final == {"managedTagsPolicy": "managed-tags-required", "qualityScoreEnabled": True}

    order = [c.request.url.path for c in respx.calls if c.request.method == "PUT"]
    assert order[0] == "/api/organization/features"
    assert order.index("/api/tags/pii") < order.index("/api/dataproducts/orders") < len(order) - 1
    assert order[-1] == "/api/organization/features"


@respx.mock
def test_apply_features_alone_writes_them_once(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    tree = tmp_path / "tree"
    _write(tree, "organization-features", "organization-features.yaml", {"qualityScoreEnabled": True})
    features_put = respx.put(FEATURES).mock(return_value=httpx.Response(200, json={}))
    result = runner.invoke(app, ["apply", "dir", str(tree), "--include", "organization-features"])
    assert result.exit_code == 0, result.output
    assert features_put.call_count == 1
