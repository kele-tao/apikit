"""Tests for the shared ANSI styling helpers and the mock startup banner."""

from __future__ import annotations

import io
import re

from conftest import V1

from apikit.loader import Spec
from apikit.mock import MockOptions, MockState, _print_banner, create_server
from apikit.style import Style, color_enabled

ANSI = re.compile(r"\x1b\[[0-9;]*m")


class _Tty(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_disabled_style_returns_plain_text():
    style = Style(False)
    assert style.bold("boom") == "boom"
    assert style.red("boom") == "boom"
    assert style.severity("breaking") == "BREAKING"
    assert style.status(503) == "503"
    assert style.method("delete") == "delete"


def test_enabled_style_wraps_in_ansi():
    style = Style(True)
    assert style.bold("x") == "\x1b[1mx\x1b[0m"
    assert "\x1b[31m" in style.severity("breaking")
    assert "\x1b[33m" in style.severity("warning")
    assert "\x1b[34m" in style.severity("info")


def test_status_and_method_colours_follow_the_protocol_class():
    style = Style(True)
    assert "\x1b[32m200" in style.status(200)
    assert "\x1b[36m302" in style.status(302)
    assert "\x1b[33m404" in style.status(404)
    assert "\x1b[31m503" in style.status(503)
    assert style.status(0) == "0"
    assert "\x1b[36mget" in style.method("get")
    assert "\x1b[32mPOST" in style.method("POST")
    assert "\x1b[33mPATCH" in style.method("PATCH")
    assert "\x1b[31mDELETE" in style.method("DELETE")


def test_color_enabled_respects_environment(monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("FORCE_COLOR", raising=False)
    assert color_enabled(_Tty(), False) is True
    assert color_enabled(io.StringIO(), False) is False
    assert color_enabled(_Tty(), True) is False
    monkeypatch.setenv("NO_COLOR", "1")
    assert color_enabled(_Tty(), False) is False
    monkeypatch.setenv("FORCE_COLOR", "1")
    assert color_enabled(io.StringIO(), False) is True


def test_mock_access_log_paints_the_method_and_the_status():
    stream = io.StringIO()
    state = MockState(Spec.from_file(V1), MockOptions(color=True, log_stream=stream))
    state.log("GET", "/pets", 200, 1500.0)
    line = stream.getvalue()
    assert "\x1b[36mGET" in line
    assert "\x1b[32m200\x1b[0m" in line
    assert "1.5ms" in line
    assert line.endswith("\n")


def test_quiet_mock_writes_no_access_log():
    stream = io.StringIO()
    state = MockState(Spec.from_file(V1), MockOptions(quiet=True, log_stream=stream))
    state.log("GET", "/pets", 200, 1500.0)
    assert stream.getvalue() == ""


def test_mock_banner_is_a_box_that_names_both_urls(capsys):
    httpd = create_server(str(V1), port=0, options=MockOptions(seed=42, quiet=True))
    try:
        _print_banner(str(V1), "127.0.0.1", 8787, httpd.state, Style(False))
    finally:
        httpd.server_close()
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 8
    assert lines[0].startswith("+") and lines[-1] == lines[0]
    assert all(line.startswith("|") and line.endswith("|") for line in lines[1:-1])
    assert len({len(line) for line in lines}) == 1
    text = "\n".join(lines)
    assert "http://127.0.0.1:8787/__apikit" in text
    assert "http://127.0.0.1:8787" in text
    assert "Petstore" in text
    assert "seed 42" in text
    assert "4 paths" in text and "6 operations" in text


def test_coloured_mock_banner_stays_aligned(capsys):
    httpd = create_server(str(V1), port=0, options=MockOptions(seed=42, quiet=True))
    try:
        _print_banner(str(V1), "127.0.0.1", 8787, httpd.state, Style(True))
    finally:
        httpd.server_close()
    out = capsys.readouterr().out
    assert "\x1b[36m" in out
    plain = ANSI.sub("", out).splitlines()
    assert len({len(line) for line in plain}) == 1
    assert plain[0].startswith("+")
