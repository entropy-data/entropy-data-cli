"""Tests for the commands of the writing integrations of every kind."""

import json

import httpx
import pytest
import respx
from typer.testing import CliRunner

import entropy_data.config as cfg
from entropy_data.cli import app
from entropy_data.commands.integration_writers import KINDS
from tests import openapi_spec

runner = CliRunner()
BASE_URL = "https://api.entropy-data.com"

DISCOVER = {
    "externalId": "discover",
    "name": "Discover",
    "enabled": True,
    "parentDomain": "Acme",
    "namespaces": ["sales"],
}
DISCOVER_DETAIL = {
    **DISCOVER,
    "credential": {"databricksHost": "adb-1.azuredatabricks.net", "databricksClientId": "app-id"},
    "status": {"inSync": 3, "unresolved": 0, "failed": 1, "waitingEvents": 2, "taskRunning": False},
}


def _setup(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")


def _writers(*args):
    return runner.invoke(app, ["integrations", "writers", *args])


def test_kinds_lists_every_kind():
    result = _writers("kinds", "-o", "json")
    assert result.exit_code == 0, result.output
    assert [row["kind"] for row in json.loads(result.output)] == list(KINDS)


# A kind whose API is merged but not deployed is not in tests/openapi.yaml yet; ./update-openapi brings it in.
DEPLOYED_KINDS = sorted(kind for kind in KINDS if f"/api/integrations/{kind}" in openapi_spec.spec()["paths"])


def test_most_kinds_are_in_the_spec():
    assert len(DEPLOYED_KINDS) >= len(KINDS) - 1


@respx.mock
@pytest.mark.parametrize("kind", DEPLOYED_KINDS)
def test_list_and_get_use_the_resource_of_the_kind(monkeypatch, tmp_path, kind):
    _setup(monkeypatch, tmp_path)
    path = f"{BASE_URL}/api/integrations/{kind}"
    respx.get(path).mock(return_value=httpx.Response(200, json=[DISCOVER]))
    respx.get(f"{path}/discover").mock(return_value=httpx.Response(200, json=DISCOVER_DETAIL))

    result = _writers("list", kind, "--disabled", "-o", "json")
    assert result.exit_code == 0, result.output
    assert "enabled=false" in str(respx.calls[0].request.url)
    assert json.loads(result.output)[0]["externalId"] == "discover"

    result = _writers("get", kind, "discover", "-o", "json")
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["status"]["waitingEvents"] == 2


@respx.mock
def test_put_sends_the_file_without_the_status_and_with_the_options(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    path = f"{BASE_URL}/api/integrations/fabric-ontology/discover"
    respx.put(path).mock(return_value=httpx.Response(200, json=DISCOVER_DETAIL))
    file = tmp_path / "discover.yaml"
    file.write_text(
        "name: Discover\nnamespaces: [sales]\nstatus:\n  inSync: 3\n"
        "credential:\n  tenantId: tenant\n  clientId: app-id\n"
    )

    result = _writers("put", "fabric-ontology", "discover", "-f", str(file), "--name", "Prod", "--disabled")
    assert result.exit_code == 0, result.output
    assert json.loads(respx.calls[0].request.content) == {
        "name": "Prod",
        "namespaces": ["sales"],
        "credential": {"tenantId": "tenant", "clientId": "app-id"},
        "enabled": False,
    }

    result = _writers("put", "fabric-ontology", "discover", "--name", "Renamed")
    assert result.exit_code == 0, result.output
    assert json.loads(respx.calls[1].request.content) == {"name": "Renamed"}

    result = _writers("put", "fabric-ontology", "discover")
    assert result.exit_code != 0
    assert len(respx.calls) == 2


@respx.mock
def test_written_takes_the_first_list_of_the_kind_or_the_one_named(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    path = f"{BASE_URL}/api/integrations/glue-business-context/glue"
    tables = respx.get(f"{path}/tables").mock(
        return_value=httpx.Response(200, json=[{"tableFullName": "sales.orders", "state": "failed", "notes": ["x"]}])
    )
    glossaries = respx.get(f"{path}/glossaries").mock(return_value=httpx.Response(200, json=[{"name": "Sales"}]))

    result = _writers("written", "glue-business-context", "glue", "--state", "failed")
    assert result.exit_code == 0, result.output
    assert tables.called and "state=failed" in str(respx.calls[0].request.url)
    assert "sales.orders" in result.output and "notes" not in result.output

    result = _writers("written", "glue-business-context", "glue", "--what", "glossaries", "-o", "json")
    assert result.exit_code == 0, result.output
    assert glossaries.called and json.loads(result.output) == [{"name": "Sales"}]

    result = _writers("written", "glue-business-context", "glue", "--what", "items")
    assert result.exit_code != 0


@respx.mock
def test_queue_retry_discard_and_delete(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    path = f"{BASE_URL}/api/integrations/fabric-ontology/ontology"
    entry = {"eventType": "SemanticConceptUpdatedEvent", "externalId": "sales", "since": "2026-11-30T08:00:00Z"}
    respx.get(f"{path}/queue").mock(return_value=httpx.Response(200, json=[{**entry, "attempts": 1}]))
    retry = respx.post(f"{path}/items/retry-failed").mock(
        return_value=httpx.Response(200, json={"integrationExternalId": "ontology", "count": 2, "message": "2 again"})
    )
    discard = respx.post(f"{path}/queue/discard").mock(
        return_value=httpx.Response(200, json={"integrationExternalId": "ontology", "count": 1, "message": "1 gone"})
    )
    delete = respx.delete(path).mock(return_value=httpx.Response(204))

    result = _writers("queue", "fabric-ontology", "ontology", "-o", "json")
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)[0]["externalId"] == "sales"

    result = _writers("retry-failed", "fabric-ontology", "ontology")
    assert result.exit_code == 0 and retry.called and "2 again" in result.output
    result = _writers("discard-queue", "fabric-ontology", "ontology")
    assert result.exit_code == 0 and discard.called and "1 gone" in result.output
    result = _writers("delete", "fabric-ontology", "ontology")
    assert result.exit_code == 0 and delete.called


@respx.mock
def test_the_access_writer_retries_its_agreements_and_has_no_queue(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    path = f"{BASE_URL}/api/integrations/unity-catalog-access/grants"
    retry = respx.post(f"{path}/access-agreements/retry-failed").mock(
        return_value=httpx.Response(200, json={"integrationExternalId": "grants", "count": 1, "message": "1 again"})
    )

    result = _writers("retry-failed", "unity-catalog-access", "grants")
    assert result.exit_code == 0 and retry.called
    result = _writers("queue", "unity-catalog-access", "grants")
    assert result.exit_code != 0
    assert len(respx.calls) == 1


def test_an_unknown_kind_is_refused_without_a_request(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    result = _writers("list", "oracle-metadata")
    assert result.exit_code != 0
