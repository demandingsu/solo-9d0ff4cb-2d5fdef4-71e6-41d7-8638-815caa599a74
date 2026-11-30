"""用标准库 wsgiref 起真实 HTTP 服务，加载 shim + 真实 app.py。

仅用于本机无 Flask 时的端到端冒烟；Docker 内由 gunicorn 承载真实 Flask。
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "app"))

import flask_shim  # noqa: E402

flask_shim.install(ROOT / "app" / "templates")

from app import create_app  # noqa: E402
from wsgiref.simple_server import make_server  # noqa: E402

if __name__ == "__main__":
    httpd = make_server("127.0.0.1", 8000, create_app())
    print("serving on http://127.0.0.1:8000")
    httpd.serve_forever()
