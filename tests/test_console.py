"""Tests for the browser console served by the mock server."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import pytest
from conftest import V1, minimal_spec

from apikit.cli import build_examples
from apikit.console import CONSOLE_PATH, MANIFEST_PATH, build_manifest, is_console_path
from apikit.loader import Spec
from apikit.mock import MockOptions, create_server


@pytest.fixture()
def server():
    options = MockOptions(seed=42, quiet=True)
    httpd = create_server(str(V1), port=0, options=options)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address[:2]
    try:
        yield f"http://{host}:{port}"
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=2)


def get(url: str) -> tuple[int, bytes, dict[str, str]]:
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return response.status, response.read(), dict(response.headers)
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), dict(exc.headers)


def test_console_page_is_served_as_html(server):
    status, body, headers = get(server + CONSOLE_PATH)
    assert status == 200
    assert headers["Content-Type"].startswith("text/html")
    assert headers.get("Cache-Control") == "no-store"
    text = body.decode("utf-8")
    assert "apikit mock console" in text
    assert MANIFEST_PATH in text
    assert "http://" not in text
    assert "https://" not in text


def test_console_manifest_lists_every_operation(server):
    status, body, headers = get(server + MANIFEST_PATH)
    assert status == 200
    assert headers["Content-Type"].startswith("application/json")
    manifest = json.loads(body.decode("utf-8"))
    assert manifest["title"] == "Petstore"
    assert manifest["version"] == "1.4.0"
    assert len(manifest["operations"]) == 6
    assert manifest["server"]["seed"] == 42
    by_key = {item["key"]: item for item in manifest["operations"]}
    created = by_key["POST /pets"]
    assert created["hasBody"] is True
    assert json.loads(created["bodyExample"])["name"]
    listed = by_key["GET /pets"]
    tag = next(item for item in listed["parameters"] if item["name"] == "tag")
    assert tag["in"] == "query"
    assert tag["enum"] == ["dog", "cat", "bird"]
    assert tag["example"] in tag["enum"]


def test_console_rejects_non_get_methods(server):
    request = urllib.request.Request(server + CONSOLE_PATH, method="POST")
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        urllib.request.urlopen(request, timeout=10)
    assert excinfo.value.code == 405
    assert excinfo.value.headers.get("Allow") == "GET, HEAD"


def test_unknown_root_points_to_the_console(server):
    status, body, _ = get(server + "/")
    assert status == 404
    assert CONSOLE_PATH in json.loads(body.decode("utf-8"))["detail"]


def test_console_manifest_body_matches_examples_command():
    manifest = build_manifest(Spec.from_file(V1))
    created = next(item for item in manifest["operations"] if item["key"] == "POST /pets")
    body = json.loads(created["bodyExample"])
    snippets = build_examples(str(V1), "http://127.0.0.1:8787")
    snippet = next(item for item in snippets if item["operationId"] == "createPet")
    compact = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    assert snippet["curl"].endswith("-d '" + compact + "'")


def test_manifest_parameter_examples_follow_the_schema():
    document = minimal_spec()
    document["paths"]["/items/{itemId}"] = {
        "get": {
            "operationId": "getItem",
            "parameters": [
                {"name": "itemId", "in": "path", "required": True, "schema": {"type": "integer"}},
                {"name": "active", "in": "query", "schema": {"type": "boolean"}},
                {"name": "x-trace", "in": "header",
                 "schema": {"type": "string", "example": "abc"}},
                {"name": "cursor", "in": "cookie", "schema": {"type": "string"}},
            ],
            "responses": {"200": {"description": "ok"}},
        }
    }
    manifest = build_manifest(Spec(document), {"seed": 7})
    assert manifest["title"] == "T"
    assert manifest["server"] == {"seed": 7}
    operation = next(item for item in manifest["operations"] if item["operationId"] == "getItem")
    params = {item["name"]: item for item in operation["parameters"]}
    assert "cursor" not in params
    assert params["itemId"]["required"] is True
    assert params["itemId"]["example"].lstrip("-").isdigit()
    assert params["active"]["example"] in ("true", "false")
    assert params["x-trace"]["example"] == "abc"
    assert params["x-trace"]["in"] == "header"


def test_manifest_of_a_spec_without_operations():
    manifest = build_manifest(Spec(minimal_spec(paths={})))
    assert manifest["operations"] == []
    assert manifest["title"] == "T"
    assert manifest["server"] == {}


def test_is_console_path_only_reserves_its_own_routes():
    assert is_console_path(CONSOLE_PATH)
    assert is_console_path(CONSOLE_PATH + "/")
    assert is_console_path(MANIFEST_PATH)
    assert not is_console_path("/__apikit/other")
    assert not is_console_path("/pets")
