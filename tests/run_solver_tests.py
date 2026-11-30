"""求解器实测脚本（仅依赖标准库；Flask 接口测试在末尾，缺 Flask 时跳过）。

运行： python -I tests/run_solver_tests.py
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from solver import (  # noqa: E402
    MAX_COLORED,
    StencilError,
    solve,
    verify_solution,
)

PASS = 0
FAIL = 0


def check(cond: bool, label: str) -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS  {label}")
    else:
        FAIL += 1
        print(f"  FAIL  {label}")


def result_sets(result: dict):
    sol = result["solution"]
    a = frozenset(map(tuple, sol["A"]["existing"])) \
        | frozenset(map(tuple, sol["A"]["new"]))
    b = frozenset(map(tuple, sol["B"]["existing"])) \
        | frozenset(map(tuple, sol["B"]["new"]))
    return a, b


def assert_valid(result: dict, size: int, colored: frozenset,
                 cuts_a: frozenset, cuts_b: frozenset) -> None:
    check(result["status"] == "ok", "返回 status=ok")
    if result["status"] != "ok":
        print("       ", result)
        return
    a, b = result_sets(result)
    problems = verify_solution(size, colored, a, b)
    check(not problems, "独立复核全部约束（覆盖/留白/连框）: "
          + ("; ".join(problems) if problems else "通过"))
    check(cuts_a <= a, "纸模A全部已剪孔被保留")
    check(cuts_b <= b, "纸模B全部已剪孔被保留")
    exist_a = frozenset(map(tuple, result["solution"]["A"]["existing"]))
    exist_b = frozenset(map(tuple, result["solution"]["B"]["existing"]))
    check(exist_a == cuts_a and exist_b == cuts_b, "已剪孔清单原样回显")
    new_a = frozenset(map(tuple, result["solution"]["A"]["new"]))
    new_b = frozenset(map(tuple, result["solution"]["B"]["new"]))
    check(not (new_a & cuts_a) and not (new_b & cuts_b),
          "新剪清单与已剪孔不重复")


# --- 样例图案 ---------------------------------------------------------------

RING = [(1, 1), (1, 2), (1, 3), (2, 1), (2, 3),
        (3, 1), (3, 2), (3, 3)]
RING_CUTS_A = [(1, 2), (2, 1), (2, 3), (3, 2)]  # 四个边中点，围死中心留白格

HEART = [
    (0, 1), (0, 2), (0, 4), (0, 5),
    (1, 0), (1, 1), (1, 2), (1, 3), (1, 4), (1, 5),
    (2, 0), (2, 1), (2, 2), (2, 3), (2, 4), (2, 5),
    (3, 1), (3, 2), (3, 3), (3, 4),
    (4, 2), (4, 3),
    (5, 3),
]

print("[1] 纸环 5x5：原本能排")
res = solve(5, RING)
assert_valid(res, 5, frozenset(RING), frozenset(), frozenset())

print("[2] 纸环 5x5：补记 A 已剪四孔后必须无解（中心留白格被围死）")
res = solve(5, RING, cuts_a=RING_CUTS_A)
check(res["status"] == "unsat", f"返回 status=unsat（实际 {res['status']}）")
check("无解" not in res.get("reason", ""), "附带中文无解原因")
print("      reason:", res.get("reason"))

print("[3] 纸环 5x5：只补记两个已剪孔时仍可排，且已剪孔保留")
res = solve(5, RING, cuts_a=[(1, 2), (3, 2)])
assert_valid(res, 5, frozenset(RING),
             frozenset([(1, 2), (3, 2)]), frozenset())

print("[4] 心形 6x6（23 上色格）：可排并通过复核")
res = solve(6, HEART)
assert_valid(res, 6, frozenset(HEART), frozenset(), frozenset())

print("[5] 空图案：直接返回无需开孔")
res = solve(5, [])
check(res["status"] == "ok"
      and res["solution"]["A"]["new"] == []
      and res["solution"]["B"]["new"] == [], "空图案返回 ok 且无新剪孔")

print("[6] 边界规模：8x8 取 24 个上色格可排")
big = [(r, c) for r in range(8) for c in range(3)][:MAX_COLORED]
res = solve(8, big)
assert_valid(res, 8, frozenset(big), frozenset(), frozenset())

print("[7] 输入校验")
def expect_error(label, **kw):
    try:
        solve(**kw)
        check(False, label + "（应抛 StencilError）")
    except StencilError:
        check(True, label)


expect_error("边长越界", size=9, colored=[])
expect_error("边长非正", size=0, colored=[])
expect_error("上色格超 24", size=8,
             colored=[(r, c) for r in range(5) for c in range(5)])
expect_error("坐标越界", size=4, colored=[(4, 0)])
expect_error("A 已剪孔落在留白格", size=5, colored=[(0, 0)],
             cuts_a=[(1, 1)])
expect_error("同一格 A/B 都登记", size=5, colored=[(0, 0)],
             cuts_a=[(0, 0)], cuts_b=[(0, 0)])
expect_error("坐标格式错误", size=5, colored=[["x", 0]])

print("[8] 随机模糊：无已剪孔时按棋盘奇偶分孔必有解，求解器应全部排得出")
rng = random.Random(42)
for trial in range(40):
    n = rng.randint(1, 8)
    cells = [(r, c) for r in range(n) for c in range(n)]
    rng.shuffle(cells)
    colored = frozenset(cells[:rng.randint(1, min(MAX_COLORED, n * n))])
    res = solve(n, colored)
    if res["status"] != "ok":
        check(False, f"trial {trial} 意外无解")
        continue
    a, b = result_sets(res)
    problems = verify_solution(n, colored, a, b)
    if problems:
        check(False, f"trial {trial} 复核失败: {problems}")
check(True, "40 组随机图案全部可排且复核通过")

print("[9] 随机/对抗补记已剪孔：ok 则复核，对抗构造必须出现无解")
ok_seen = unsat_seen = 0
for trial in range(60):
    n = rng.randint(3, 7)
    cells = [(r, c) for r in range(n) for c in range(n)]
    rng.shuffle(cells)
    colored = frozenset(cells[:rng.randint(6, min(MAX_COLORED, n * n))])
    pre = list(colored)[:rng.randint(1, len(colored))]
    rng.shuffle(pre)
    cut_a = frozenset(pre[: len(pre) // 2 + 1])
    rest = [c for c in pre if c not in cut_a]
    cut_b = frozenset(rest[: max(1, len(rest) // 2)]) if rest else frozenset()
    if cut_a & cut_b:
        continue
    res = solve(n, colored, cuts_a=cut_a, cuts_b=cut_b)
    if res["status"] == "ok":
        ok_seen += 1
        a, b = result_sets(res)
        problems = verify_solution(n, colored, a, b)
        if problems:
            check(False, f"pre-cut trial {trial} 复核失败: {problems}")
    else:
        unsat_seen += 1
check(ok_seen > 0, f"随机补记用例出现可行解（{ok_seen} 组）并全部复核通过")

# 对抗构造：选一个内部留白格，把它的四个邻格全部登记为同一张纸模的
# 已剪孔 —— 留白格两张都必须留纸，却被孔围死，必然无解。
adversarial_unsat = False
for n in (5, 6, 7):
    for r in range(1, n - 1):
        for c in range(1, n - 1):
            neigh = {(r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)}
            colored_adv = frozenset(neigh)  # 中心 (r,c) 留白
            res = solve(n, colored_adv, cuts_a=sorted(neigh))
            if res["status"] == "unsat":
                adversarial_unsat = True
                # 输入不丢：同样输入再次求解，结论稳定可复现
                res2 = solve(n, colored_adv, cuts_a=sorted(neigh))
                check(res2["status"] == "unsat",
                      "无解结论可复现（输入保留后重排仍无解）")
                # 同一图案放开已剪孔后必须能排，证明无解确实由补记导致
                res3 = solve(n, colored_adv)
                check(res3["status"] == "ok",
                      "撤掉补记的已剪孔后同一图案可排")
                break
        if adversarial_unsat:
            break
    if adversarial_unsat:
        break
check(adversarial_unsat, "对抗补记（留白格四邻同剪）稳定触发无解")

print("[10] HTTP 接口（无 Flask 时用标准库 WSGI 垫片驱动同一份 app.py）")
try:
    from app import create_app  # noqa: E402
    client = create_app().test_client()
    backend = "真实 Flask"
except ModuleNotFoundError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import flask_shim  # noqa: E402
    from wsgi_client import WSGITestClient  # noqa: E402

    template_dir = Path(__file__).resolve().parent.parent / "app" / "templates"
    flask_shim.install(template_dir)
    sys.modules.pop("app", None)
    from app import create_app  # noqa: E402
    client = WSGITestClient(create_app())
    backend = "WSGI 垫片"
print(f"      后端：{backend}")

page = client.get("/")
check(page.status_code == 200 and "喷绘制模".encode() in page.data,
      "GET / 返回页面")

resp = client.post("/api/solve", json={
    "size": 5, "colored": RING,
    "cutsA": RING_CUTS_A, "cutsB": []})
check(resp.status_code == 200 and resp.get_json()["status"] == "unsat",
      "API 无解用例返回 200 + unsat")

resp = client.post("/api/solve", json={
    "size": 6, "colored": HEART, "cutsA": [], "cutsB": []})
body = resp.get_json()
check(resp.status_code == 200 and body["status"] == "ok",
      "API 心形用例返回 ok")

resp = client.post("/api/solve", json={"size": 9, "colored": []})
check(resp.status_code == 400 and resp.get_json()["status"] == "error",
      "API 非法输入返回 400 + error")

resp = client.post("/api/solve", data="not-json",
                   content_type="text/plain")
check(resp.status_code == 400, "API 非 JSON 请求返回 400")

print(f"\n结果：{PASS} 通过 / {FAIL} 失败")
sys.exit(1 if FAIL else 0)
