"""喷绘制模 Flask 应用：双纸模分孔求解。"""

from __future__ import annotations

from flask import Flask, jsonify, render_template, request

from solver import StencilError, solve


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.post("/api/solve")
    def api_solve():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify({"status": "error",
                            "message": "请求体需为 JSON 对象。"}), 400
        try:
            result = solve(
                payload.get("size"),
                payload.get("colored", []),
                payload.get("cutsA", []),
                payload.get("cutsB", []),
            )
        except StencilError as exc:
            return jsonify({"status": "error", "message": str(exc)}), 400
        except Exception as exc:  # noqa: BLE001 - 统一兜底，避免裸 500 页
            return jsonify({"status": "error",
                            "message": f"求解服务异常：{exc}"}), 500
        return jsonify(result)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
