"""organization-settings, team-roles, and customization in export / apply, and the write order:
enablers before the content, rules after it."""

import json

import httpx
import respx
import yaml
from typer.testing import CliRunner

import entropy_data.config as cfg
from entropy_data.cli import app
from entropy_data.resources import RESOURCE_BY_NAME, RESOURCE_ORDER

runner = CliRunner()
BASE_URL = "https://api.entropy-data.com"
SETTINGS = f"{BASE_URL}/api/organization/settings"
TEAM_ROLES = f"{BASE_URL}/api/settings/team-roles"
CUSTOMIZATION = f"{BASE_URL}/api/settings/customization"
FEATURES = f"{BASE_URL}/api/organization/features"
TAGS = f"{BASE_URL}/api/tags"
DATAPRODUCTS = f"{BASE_URL}/api/dataproducts"

ORG_SETTINGS = {
    "vanityUrl": "acme",
    "host": "https://acme.example.com",
    "fullName": "Acme Corp",
    "logoUrl": "https://example.com/logo.svg",
    "supportEmailAddress": "data@example.com",
    "language": "fr",
    "brand": "ENTROPY_DATA",
    "plan": "enterprise",
    "sso": {"issuer": "https://login.example.com"},
    "ssoConnections": [],
}
CUSTOM_ROLES = {
    "mode": "custom-team-roles",
    "teamRoles": [{"name": "Steward", "description": "Owns the data", "rank": 1, "permissions": ["DATAPRODUCT_EDIT"]}],
}
CUSTOMIZATION_DOC = {
    "dataProduct": {
        "description": {"standardProperties": [{"property": "purpose", "required": True}]},
    }
}


def _setup(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")


def _write(root, name, filename, body):
    (root / name).mkdir(parents=True, exist_ok=True)
    (root / name / filename).write_text(yaml.safe_dump(body))


def _put_paths():
    return [c.request.url.path for c in respx.calls if c.request.method == "PUT"]


# --- order -------------------------------------------------------------------------


def test_order_enablers_first_rules_last():
    names = [r.name for r in RESOURCE_ORDER]
    assert names[:3] == ["organization-settings", "team-roles", "teams"]
    assert names[-2:] == ["organization-features", "customization"]
    for name in ("organization-settings", "team-roles", "customization"):
        assert RESOURCE_BY_NAME[name].singleton


# --- organization-settings -----------------------------------------------------------


@respx.mock
def test_export_organization_settings_keeps_only_what_travels(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    respx.get(SETTINGS).mock(return_value=httpx.Response(200, json=ORG_SETTINGS))
    dest = tmp_path / "export"
    result = runner.invoke(app, ["export", "dir", str(dest), "--include", "organization-settings"])
    assert result.exit_code == 0, result.output
    body = yaml.safe_load((dest / "organization-settings" / "organization-settings.yaml").read_text())
    assert body == {
        "fullName": "Acme Corp",
        "logoUrl": "https://example.com/logo.svg",
        "supportEmailAddress": "data@example.com",
        "language": "fr",
    }


@respx.mock
def test_apply_organization_settings_never_sends_the_vanity_url(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    tree = tmp_path / "tree"
    # A hand-made tree may carry more than export writes: only the portable fields go out.
    _write(tree, "organization-settings", "organization-settings.yaml", ORG_SETTINGS)
    put = respx.put(SETTINGS).mock(return_value=httpx.Response(200, json={}))
    result = runner.invoke(app, ["apply", "dir", str(tree), "--include", "organization-settings"])
    assert result.exit_code == 0, result.output
    sent = json.loads(put.calls.last.request.content)
    assert set(sent) == {"fullName", "logoUrl", "supportEmailAddress", "language"}
    assert sent["fullName"] == "Acme Corp"


# --- team-roles ---------------------------------------------------------------------


@respx.mock
def test_export_team_roles_skips_the_default_roles(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    respx.get(TEAM_ROLES).mock(return_value=httpx.Response(200, json={"mode": "DEFAULT", "teamRoles": None}))
    dest = tmp_path / "export"
    result = runner.invoke(app, ["export", "dir", str(dest), "--include", "team-roles"])
    assert result.exit_code == 0, result.output
    assert not (dest / "team-roles").exists()
    assert "not configured on the source" in result.output


@respx.mock
def test_export_and_apply_custom_team_roles(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    respx.get(TEAM_ROLES).mock(return_value=httpx.Response(200, json=CUSTOM_ROLES))
    dest = tmp_path / "export"
    result = runner.invoke(app, ["export", "dir", str(dest), "--include", "team-roles"])
    assert result.exit_code == 0, result.output
    put = respx.put(TEAM_ROLES).mock(return_value=httpx.Response(200, json=CUSTOM_ROLES))
    result = runner.invoke(app, ["apply", "dir", str(dest), "--include", "team-roles"])
    assert result.exit_code == 0, result.output
    assert json.loads(put.calls.last.request.content) == CUSTOM_ROLES


# --- customization and the order of the writes --------------------------------------


@respx.mock
def test_export_customization(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    respx.get(CUSTOMIZATION).mock(return_value=httpx.Response(200, json=CUSTOMIZATION_DOC))
    dest = tmp_path / "export"
    result = runner.invoke(app, ["export", "dir", str(dest), "--include", "customization"])
    assert result.exit_code == 0, result.output
    assert yaml.safe_load((dest / "customization" / "customization.yaml").read_text()) == CUSTOMIZATION_DOC


@respx.mock
def test_apply_writes_switches_first_and_policies_and_customization_after_the_content(monkeypatch, tmp_path):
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
    _write(tree, "customization", "customization.yaml", CUSTOMIZATION_DOC)

    target = {"managedTagsPolicy": None, "changeProcessMode": "direct-editing-allowed"}
    respx.get(FEATURES).mock(return_value=httpx.Response(200, json=target))
    features_put = respx.put(FEATURES).mock(return_value=httpx.Response(200, json={}))
    respx.put(f"{TAGS}/pii").mock(return_value=httpx.Response(200))
    respx.put(f"{DATAPRODUCTS}/orders").mock(return_value=httpx.Response(200))
    customization_put = respx.put(CUSTOMIZATION).mock(return_value=httpx.Response(200))

    result = runner.invoke(
        app, ["apply", "dir", str(tree), "--include", "tags,dataproducts,organization-features,customization"]
    )
    assert result.exit_code == 0, result.output

    early, final = (json.loads(c.request.content) for c in features_put.calls)
    # Switches first; the target keeps its own policies until the content is in.
    assert early == {"qualityScoreEnabled": True, "changeProcessMode": "direct-editing-allowed"}
    assert final == {"managedTagsPolicy": "managed-tags-required", "qualityScoreEnabled": True}
    assert json.loads(customization_put.calls.last.request.content) == CUSTOMIZATION_DOC

    order = _put_paths()
    first_features = order.index("/api/organization/features")
    last_features = len(order) - 1 - order[::-1].index("/api/organization/features")
    assert first_features < order.index("/api/tags/pii") < order.index("/api/dataproducts/orders")
    assert order.index("/api/dataproducts/orders") < last_features < order.index("/api/settings/customization")


@respx.mock
def test_apply_features_alone_writes_them_once(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    tree = tmp_path / "tree"
    _write(tree, "organization-features", "organization-features.yaml", {"qualityScoreEnabled": True})
    features_put = respx.put(FEATURES).mock(return_value=httpx.Response(200, json={}))
    result = runner.invoke(app, ["apply", "dir", str(tree), "--include", "organization-features"])
    assert result.exit_code == 0, result.output
    assert features_put.call_count == 1


# --- printing documents ----------------------------------------------------------------


@respx.mock
def test_get_customization_yaml_is_written_unwrapped(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    long_value = "Die Region, in der die Daten gespeichert und verarbeitet werden, " * 3
    document = f"dataProduct:\n  root:\n    description@de: {long_value.strip()}\n    note: '[not markup]'\n"
    respx.get(CUSTOMIZATION).mock(
        return_value=httpx.Response(200, text=document, headers={"content-type": "application/yaml"})
    )
    result = runner.invoke(app, ["settings", "get-customization", "-o", "yaml"])
    assert result.exit_code == 0, result.output
    assert result.output == document
    assert yaml.safe_load(result.output)["dataProduct"]["root"]["note"] == "[not markup]"


# --- organization put / set ------------------------------------------------------------


@respx.mock
def test_organization_set_changes_only_the_given_fields(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    respx.get(SETTINGS).mock(return_value=httpx.Response(200, json=ORG_SETTINGS))
    put = respx.put(SETTINGS).mock(return_value=httpx.Response(200, json={}))
    result = runner.invoke(
        app, ["organization", "set", "--full-name", "Acme Group", "--logo-url", "https://example.com/new.svg"]
    )
    assert result.exit_code == 0, result.output
    assert json.loads(put.calls.last.request.content) == {
        "fullName": "Acme Group",
        "logoUrl": "https://example.com/new.svg",
        "supportEmailAddress": "data@example.com",
        "language": "fr",
    }


@respx.mock
def test_organization_set_empty_value_clears_the_field(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    respx.get(SETTINGS).mock(return_value=httpx.Response(200, json=ORG_SETTINGS))
    put = respx.put(SETTINGS).mock(return_value=httpx.Response(200, json={}))
    result = runner.invoke(app, ["organization", "set", "--logo-url", ""])
    assert result.exit_code == 0, result.output
    assert json.loads(put.calls.last.request.content)["logoUrl"] is None


def test_organization_set_without_changes_fails(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    result = runner.invoke(app, ["organization", "set"])
    assert result.exit_code == 2
    assert "Nothing to change" in result.output


@respx.mock
def test_organization_put_sends_only_the_settable_fields(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    f = tmp_path / "org.yaml"
    f.write_text(yaml.safe_dump(ORG_SETTINGS))
    put = respx.put(SETTINGS).mock(return_value=httpx.Response(200, json={}))
    result = runner.invoke(app, ["organization", "put", "--file", str(f)])
    assert result.exit_code == 0, result.output
    assert set(json.loads(put.calls.last.request.content)) == {
        "fullName",
        "logoUrl",
        "supportEmailAddress",
        "language",
    }
