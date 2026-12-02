"""organization put / set, and settings documents printed unwrapped."""

import json

import httpx
import respx
import yaml
from typer.testing import CliRunner

import entropy_data.config as cfg
from entropy_data.cli import app

runner = CliRunner()
BASE_URL = "https://api.entropy-data.com"
SETTINGS = f"{BASE_URL}/api/organization/settings"
CUSTOMIZATION = f"{BASE_URL}/api/settings/customization"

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


def _setup(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")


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


LOGO = f"{BASE_URL}/api/organization/logo"


@respx.mock
def test_organization_set_logo_file_uploads_the_image(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    logo = tmp_path / "logo.svg"
    logo.write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    upload = respx.put(LOGO).mock(return_value=httpx.Response(200, json={}))
    result = runner.invoke(app, ["organization", "set", "--logo-file", str(logo)])
    assert result.exit_code == 0, result.output
    request = upload.calls.last.request
    assert request.headers["content-type"] == "image/svg+xml"
    assert request.content == logo.read_bytes()
    assert "logo (uploaded)" in result.output


@respx.mock
def test_organization_set_saves_other_fields_before_the_logo_upload(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    logo = tmp_path / "logo.png"
    logo.write_bytes(b"\x89PNG\r\n\x1a\n")
    respx.get(SETTINGS).mock(return_value=httpx.Response(200, json=ORG_SETTINGS))
    respx.put(SETTINGS).mock(return_value=httpx.Response(200, json={}))
    upload = respx.put(LOGO).mock(return_value=httpx.Response(200, json={}))
    result = runner.invoke(app, ["organization", "set", "--full-name", "Acme Group", "--logo-file", str(logo)])
    assert result.exit_code == 0, result.output
    assert upload.calls.last.request.headers["content-type"] == "image/png"
    paths = [c.request.url.path for c in respx.calls if c.request.method == "PUT"]
    assert paths == ["/api/organization/settings", "/api/organization/logo"]


def test_organization_set_logo_file_and_url_together_fails(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    logo = tmp_path / "logo.png"
    logo.write_bytes(b"x")
    result = runner.invoke(app, ["organization", "set", "--logo-file", str(logo), "--logo-url", "https://x"])
    assert result.exit_code == 2
    assert "either --logo-file or --logo-url" in result.output
