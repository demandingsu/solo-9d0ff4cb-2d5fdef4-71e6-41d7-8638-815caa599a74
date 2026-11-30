"""WSGI 测试客户端（标准库实现），配合 flask_shim 驱动真实 app.py。"""

from __future__ import annotations

import json as json_module
from io import BytesIO


class WSGIResponse:
    def __init__(self, status, headers, chunks):
        self.status_code = int(status.split(" ", 1)[0])
        self.headers = headers
        self.data = b"".join(chunks)

    def get_json(self):
        return json_module.loads(self.data.decode("utf-8"))


class WSGITestClient:
    def __init__(self, app):
        self.app = app

    def _run(self, method, path, body=b"", content_type=None):
        captured = {}

        def start_response(status, headers, exc_info=None):
            captured["status"] = status
            captured["headers"] = headers

        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": "",
            "CONTENT_TYPE": content_type or "",
            "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": BytesIO(body),
            "wsgi.errors": BytesIO(),
            "SERVER_NAME": "test",
            "SERVER_PORT": "80",
            "wsgi.url_scheme": "http",
        }
        chunks = self.app(environ, start_response)
        return WSGIResponse(captured["status"], captured["headers"], chunks)

    def get(self, path):
        return self._run("GET", path)

    def post(self, path, json=None, data=None, content_type=None):
        if json is not None:
            payload = json
            return self._run(
                "POST", path,
                json_module.dumps(payload, ensure_ascii=False).encode("utf-8"),
                "application/json; charset=utf-8",
            )
        raw = data if data is not None else b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        return self._run("POST", path, raw, content_type or "text/plain")
