"""Isaac Sim bridge client.

The normal web API runs in a regular Python environment. Isaac Sim runs in
its own Python environment, so this optional client communicates with a local
JSON bridge instead of importing Isaac Sim directly.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen


class IsaacSimBridgeError(RuntimeError):
    """Raised when the local Isaac Sim bridge cannot be reached."""


class IsaacSimAdapter:
    """Small client for the optional local Isaac Sim bridge."""

    mode = "isaac"

    def __init__(self, base_url: str = "http://127.0.0.1:8766", timeout: float = 5.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, path: str, method: str = "GET", payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body = None
        headers = {}
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(f"{self.base_url}{path}", data=body, headers=headers, method=method)
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except (OSError, URLError, json.JSONDecodeError) as error:
            raise IsaacSimBridgeError(f"Isaac Sim bridge 無法連線：{error}") from error

    def health(self) -> dict[str, Any]:
        return self._request("/health")

    def snapshot(self) -> dict[str, Any]:
        return self._request("/status")

    def command(self, command_name: str) -> dict[str, Any]:
        return self._request("/command", "POST", {"command": command_name})

    def set_target(self, x: float, y: float) -> dict[str, Any]:
        return self._request("/target", "POST", {"x": x, "y": y})

