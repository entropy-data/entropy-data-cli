"""Tests for the warnings that the server returns for a saved data product or data contract."""

import httpx
import pytest
import respx
from typer.testing import CliRunner

import entropy_data.config as cfg
from entropy_data.cli import app

runner = CliRunner()
BASE_URL = "https://api.entropy-data.com"
MESSAGE = "The property 'outputPorts[0].contractID' is unknown and was not saved."


@pytest.fixture(autouse=True)
def _setup(monkeypatch, tmp_path):
    monkeypatch.setattr(cfg, "CONFIG_FILE", tmp_path / "config.toml")
    monkeypatch.setenv("ENTROPY_DATA_API_KEY", "test-key")


def _put(resource, tmp_path, response):
    respx.put(f"{BASE_URL}/api/{resource}/orders").mock(return_value=response)
    file = tmp_path / "orders.yaml"
    file.write_text("id: orders\n")
    result = runner.invoke(app, [resource, "put", "orders", "--file", str(file)])
    assert result.exit_code == 0, result.output
    assert "saved" in result.output
    return result.output


def _warnings(*messages):
    return httpx.Response(200, json={"warnings": [{"message": message, "path": "/x"} for message in messages]})


@pytest.mark.parametrize("resource", ["dataproducts", "datacontracts"])
@respx.mock
def test_put_shows_each_warning_as_sent(resource, tmp_path):
    # Square brackets are markup for Rich, which would drop [order_id].
    output = _put(resource, tmp_path, _warnings(MESSAGE, "schema[order_id]: wrong"))

    assert f"Warning: {MESSAGE}\n" in output
    assert "Warning: schema[order_id]: wrong\n" in output


@pytest.mark.parametrize("resource", ["dataproducts", "datacontracts"])
@pytest.mark.parametrize("response", [httpx.Response(200), httpx.Response(200, json={"warnings": []})])
@respx.mock
def test_put_shows_nothing_without_warnings(resource, response, tmp_path):
    assert "arning" not in _put(resource, tmp_path, response)


@respx.mock
def test_put_shows_at_most_20_warnings(tmp_path):
    output = _put("datacontracts", tmp_path, _warnings(*[f"Problem {i}." for i in range(25)]))

    assert output.count("Warning: ") == 20
    assert "... and 5 more warnings." in output


@respx.mock
def test_apply_dir_shows_warnings_below_the_resource(tmp_path):
    (tmp_path / "dataproducts").mkdir()
    (tmp_path / "dataproducts" / "orders.yaml").write_text("id: orders\n")
    respx.put(f"{BASE_URL}/api/dataproducts/orders").mock(return_value=_warnings(MESSAGE))

    result = runner.invoke(app, ["apply", "dir", str(tmp_path)])

    assert result.exit_code == 0, result.output
    assert f"orders\n         Warning: {MESSAGE}\n" in result.output
