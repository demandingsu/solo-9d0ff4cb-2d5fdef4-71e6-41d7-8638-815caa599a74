"""无 Flask 环境下的 WSGI 垫片：仅实现 app.py 实际用到的 Flask 表面。

用途：本机没有 pip/venv 无法安装 Flask 时，用标准库驱动真实 app.py
的路由与 JSON 处理，做 HTTP 端到端实测。Docker 内仍使用真正的 Flask。
"""

from __future__ import annotations

import json
from io import BytesIO


class _Request:
    def __init__(self, environ):
        self.environ = environ
        length = int(environ.get("CONTENT_LENGTH") or 0)
        self._body = environ["wsgi.input"].read(length) if length else b""
        self.content_type = environ.get("CONTENT_TYPE", "")

    def get_json(self, silent=False):
        if "application/json" not in self.content_type:
            if silent:
                return None
            raise RuntimeError("non-json content type")
        if not self._body:
            return None if silent else json.loads(b"")
        try:
            return json.loads(self._body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            if silent:
                return None
            raise


def _make_response(payload, status=200):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return _Response(body, status,
                     [("Content-Type", "application/json; charset=utf-8")])


class _Response:
    def __init__(self, body=b"", status=200, headers=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.body = body
        self.status_code = status
        self.headers = headers or []

    def get_json(self):
        return json.loads(self._body_text())

    def _body_text(self):
        return self.body.decode("utf-8") if isinstance(self.body, bytes) \
            else self.body

    def __call__(self, environ, start_response):
        reason = {200: "OK", 400: "BAD REQUEST", 404: "NOT FOUND",
                  405: "METHOD NOT ALLOWED"}.get(self.status_code, "OK")
        start_response(f"{self.status_code} {reason}", list(self.headers))
        return [self.body]


class Flask:
    def __init__(self, name):
        self.name = name
        self._routes = {}

    def get(self, rule):
        return self._route(rule, "GET")

    def post(self, rule):
        return self._route(rule, "POST")

    def _route(self, rule, method):
        def register(view):
            self._routes[(rule, method)] = view
            return view
        return register

    def render_template(self, name, **ctx):
        path = self.template_dir / name
        return _Response(path.read_bytes(), 200,
                         [("Content-Type", "text/html; charset=utf-8")])

    def jsonify(self, payload):
        return _make_response(payload)

    def wsgi_app(self, environ, start_response):
        method = environ["REQUEST_METHOD"]
        path = environ["PATH_INFO"] or "/"
        view = self._routes.get((path, method))
        if view is None:
            allowed = {m for (p, m) in self._routes if p == path}
            if allowed:
                resp = _Response(b"method not allowed", 405)
            else:
                resp = _Response(b"not found", 404)
            return resp(environ, start_response)
        from flask import request  # type: ignore  # shim global below
        request_obj = _Request(environ)
        self._request_stack.append(request_obj)
        try:
            resp = view()
        finally:
            self._request_stack.pop()
        if isinstance(resp, tuple):
            resp, status = resp
            resp.status_code = status
        return resp(environ, start_response)

    def __call__(self, environ, start_response):
        return self.wsgi_app(environ, start_response)

    _request_stack = []
    template_dir = None


def render_template(name, **ctx):
    return _app_holder.render_template(name, **ctx)


def jsonify(payload):
    return _make_response(payload)


class _RequestProxy:
    def __getattr__(self, item):
        return getattr(Flask._request_stack[-1], item)


request = _RequestProxy()
_app_holder = None


def install(template_dir):
    """把垫片注册为假的 flask 模块并返回模块对象。"""
    import sys as _sys
    import types
    mod = types.ModuleType("flask")
    app = Flask("shim")
    app.template_dir = template_dir
    mod.Flask = Flask
    mod.request = request
    mod.render_template = render_template
    mod.jsonify = jsonify
    globals()["_app_holder"] = app
    _sys.modules["flask"] = mod
    return mod
