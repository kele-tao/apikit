"""ANSI styling shared by the CLI renderers and the mock server banner."""

from __future__ import annotations

import os
from typing import Any


class Style:
    """ANSI styling that degrades to plain text when colour is off."""

    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def _wrap(self, text: str, code: str) -> str:
        return "\x1b[" + code + "m" + text + "\x1b[0m" if self.enabled else text

    def bold(self, text: str) -> str:
        return self._wrap(text, "1")

    def dim(self, text: str) -> str:
        return self._wrap(text, "2")

    def red(self, text: str) -> str:
        return self._wrap(text, "31")

    def green(self, text: str) -> str:
        return self._wrap(text, "32")

    def yellow(self, text: str) -> str:
        return self._wrap(text, "33")

    def blue(self, text: str) -> str:
        return self._wrap(text, "34")

    def cyan(self, text: str) -> str:
        return self._wrap(text, "36")

    def severity(self, severity: str) -> str:
        if severity == "breaking":
            return self.red(self.bold("BREAKING"))
        if severity == "warning":
            return self.yellow("WARNING ")
        return self.blue("INFO    ")

    def method(self, method: str) -> str:
        """Colour an HTTP verb so the access log is scannable at a glance.

        The text is returned exactly as given (callers pass pre-padded columns);
        only the colour is chosen from the verb, ignoring surrounding blanks.
        """
        name = method.strip().upper()
        codes = {"GET": "36", "POST": "32", "PUT": "33", "PATCH": "33", "DELETE": "31"}
        code = codes.get(name)
        if code is None:
            return self.dim(method)
        return self._wrap(method, code)

    def status(self, code: int) -> str:
        """Colour a status code by class: 2xx ok, 3xx info, 4xx client, 5xx server."""
        text = str(code)
        if text.startswith("2"):
            return self.green(text)
        if text.startswith("3"):
            return self.cyan(text)
        if text.startswith("4"):
            return self.yellow(text)
        if text.startswith("5"):
            return self.red(text)
        return text


def color_enabled(stream: Any, no_color: bool) -> bool:
    """Colour when the stream is a TTY, and obey NO_COLOR / FORCE_COLOR."""
    if no_color:
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    if os.environ.get("NO_COLOR"):
        return False
    return bool(getattr(stream, "isatty", lambda: False)())
