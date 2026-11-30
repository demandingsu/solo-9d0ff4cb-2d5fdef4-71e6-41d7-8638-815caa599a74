"""双纸模喷绘制版求解器。

问题模型
========
师傅在 N x N 网格（N <= 8）上画单色图，上色格最多 24 个。要做两张
纸模 A、B：

* 每个上色格恰好在一张纸模上开孔（两次喷涂合起来得到完整单色图）；
* 留白格两张纸模都必须留纸；
* 每张纸模的余纸必须沿格边（四邻接）连通到网格外圈的固定纸框，
  即任一张纸模上都不能出现被已开孔格围死的孤岛纸；
* 师傅可以预先标出两张纸模上已经剪好的孔，求解时必须保留。

求解采用带回溯的约束搜索：每个待分配上色格取值 A/B，剪枝条件为
“必定留纸的格（留白格 + 分配给另一张纸模的格）必须能沿四邻接、
且不经过本张纸模的确定孔，走到网格外圈”。被围住区域内的待分配格
会被强制赋值（否则孤岛无法消除），传播到冲突即可剪枝。
"""

from __future__ import annotations

from collections import deque
from typing import Iterable

MAX_SIZE = 8
MAX_COLORED = 24
SEARCH_NODE_LIMIT = 500_000

PAPER_A = "A"
PAPER_B = "B"


class StencilError(ValueError):
    """输入数据不合法（区别于“无解”）。"""


def _key(r: int, c: int) -> tuple[int, int]:
    return (r, c)


def validate_payload(size: int,
                     colored: Iterable[tuple[int, int]],
                     cuts_a: Iterable[tuple[int, int]],
                     cuts_b: Iterable[tuple[int, int]]) -> tuple[
                         int,
                         frozenset[tuple[int, int]],
                         frozenset[tuple[int, int]],
                         frozenset[tuple[int, int]]]:
    """校验前端入参，返回规整后的集合。"""
    if not isinstance(size, int) or not (1 <= size <= MAX_SIZE):
        raise StencilError(f"网格边长需为 1~{MAX_SIZE} 的整数。")

    def norm(cells: Iterable[tuple[int, int]], name: str) -> frozenset:
        result = set()
        for cell in cells:
            if (not isinstance(cell, (list, tuple)) or len(cell) != 2
                    or not all(isinstance(v, int) and not isinstance(v, bool)
                               for v in cell)):
                raise StencilError(f"{name}的格坐标格式应为 [行, 列]。")
            r, c = cell
            if not (0 <= r < size and 0 <= c < size):
                raise StencilError(f"{name}包含越界格 ({r}, {c})。")
            result.add(_key(r, c))
        return frozenset(result)

    colored_s = norm(colored, "上色格")
    cuts_a_s = norm(cuts_a, "纸模A已剪孔")
    cuts_b_s = norm(cuts_b, "纸模B已剪孔")

    if len(colored_s) > MAX_COLORED:
        raise StencilError(f"上色格最多 {MAX_COLORED} 个，当前 {len(colored_s)} 个。")

    outside_a = cuts_a_s - colored_s
    outside_b = cuts_b_s - colored_s
    if outside_a:
        raise StencilError(f"纸模A的已剪孔必须是上色格：{sorted(outside_a)}")
    if outside_b:
        raise StencilError(f"纸模B的已剪孔必须是上色格：{sorted(outside_b)}")

    overlap = cuts_a_s & cuts_b_s
    if overlap:
        raise StencilError(f"同一格不能在两张纸模上都开孔：{sorted(overlap)}")

    return size, colored_s, cuts_a_s, cuts_b_s


def _reachable_from_border(size: int, holes: frozenset) -> frozenset:
    """从网格外圈出发、不经过 holes 的四邻接可达格集合。

    余纸要连到外圈固定纸框，等价于每张纸模的所有非孔格都属于该集合。
    """
    seen = [[False] * size for _ in range(size)]
    queue: deque[tuple[int, int]] = deque()
    for r in range(size):
        for c in range(size):
            if (r == 0 or c == 0 or r == size - 1 or c == size - 1) \
                    and (r, c) not in holes and not seen[r][c]:
                seen[r][c] = True
                queue.append((r, c))
    while queue:
        r, c = queue.popleft()
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if (0 <= nr < size and 0 <= nc < size
                    and not seen[nr][nc] and (nr, nc) not in holes):
                seen[nr][nc] = True
                queue.append((nr, nc))
    return frozenset(
        (r, c) for r in range(size) for c in range(size) if seen[r][c]
    )


def _propagate(size: int,
               colored: frozenset,
               assign: dict) -> tuple[dict, bool] | None:
    """约束传播：检查孤岛并强制围住区域内的待分配格。

    本张纸模上的确定留纸格 = 全部留白格（两张都必须留纸）
    + 分配给另一张纸模的上色格。它们若到不了外圈即构成孤岛。
    返回 (新分配表, 是否发生变更)；冲突返回 None。
    """
    assign = dict(assign)
    changed = False
    all_cells = frozenset(
        (r, c) for r in range(size) for c in range(size)
    )
    white_cells = all_cells - colored

    for sheet, other in ((PAPER_A, PAPER_B), (PAPER_B, PAPER_A)):
        fixed_holes = frozenset(
            cell for cell in colored if assign.get(cell) == sheet
        )
        reachable = _reachable_from_border(size, fixed_holes)
        definite_paper = white_cells | frozenset(
            cell for cell in colored if assign.get(cell) == other
        )
        trapped_paper = definite_paper - reachable
        if trapped_paper:
            return None  # 确定留纸的格已被本张纸模的孔围死，无解
        for cell in colored - reachable:
            # 该格在本张纸模上若留纸就是孤岛，因此必须在本张开孔
            forced = sheet
            old = assign.get(cell)
            if old is not None and old != forced:
                return None
            if old is None:
                assign[cell] = forced
                changed = True
    return assign, changed


def solve(size: int,
          colored: Iterable[tuple[int, int]],
          cuts_a: Iterable[tuple[int, int]] = (),
          cuts_b: Iterable[tuple[int, int]] = ()) -> dict:
    """求解并返回方案；无可行方案时 status 为 ``unsat``。"""
    size, colored, cuts_a, cuts_b = validate_payload(
        size, colored, cuts_a, cuts_b
    )

    if not colored:
        return {
            "status": "ok",
            "size": size,
            "solution": {
                "A": {"existing": [], "new": []},
                "B": {"existing": [], "new": []},
            },
            "note": "没有上色格，两张纸模都无需开孔。",
        }

    initial: dict = {}
    for cell in cuts_a:
        initial[cell] = PAPER_A
    for cell in cuts_b:
        initial[cell] = PAPER_B

    propagated = _propagate(size, colored, initial)
    if propagated is None:
        return {"status": "unsat", "size": size,
                "reason": "已剪孔会把留白格或另一张纸模的余纸围死。"}
    state, _ = propagated

    node_count = 0

    def dfs(assign: dict) -> dict | None:
        nonlocal node_count
        node_count += 1
        if node_count > SEARCH_NODE_LIMIT:
            raise StencilError("搜索次数超限，请缩小图案后重试。")

        unassigned = colored - assign.keys()
        if not unassigned:
            return assign

        # 启发：优先选最靠外圈的待分配格（更可能触发包围传播）
        best_cell = max(
            unassigned,
            key=lambda cell: -min(cell[0], cell[1],
                                  size - 1 - cell[0], size - 1 - cell[1]),
        )

        for choice in (PAPER_A, PAPER_B):
            trial = dict(assign)
            trial[best_cell] = choice
            result = _propagate(size, colored, trial)
            if result is None:
                continue
            next_assign, _ = result
            found = dfs(next_assign)
            if found is not None:
                return found
        return None
    solution = dfs(state)
    if solution is None:
        return {
            "status": "unsat",
            "size": size,
            "reason": "保留全部已剪孔后，找不到满足余纸连框约束的分孔方案。",
        }

    holes_a = frozenset(cell for cell, v in solution.items() if v == PAPER_A)
    holes_b = colored - holes_a
    return {
        "status": "ok",
        "size": size,
        "solution": {
            "A": {
                "existing": sorted(map(list, cuts_a)),
                "new": sorted(map(list, holes_a - cuts_a)),
            },
            "B": {
                "existing": sorted(map(list, cuts_b)),
                "new": sorted(map(list, holes_b - cuts_b)),
            },
        },
        "nodes": node_count,
    }


def verify_solution(size: int,
                    colored: frozenset,
                    holes_a: frozenset,
                    holes_b: frozenset) -> list[str]:
    """独立复核一个方案，返回违规说明列表（空列表表示通过）。"""
    problems: list[str] = []
    if holes_a | holes_b != colored:
        problems.append("两张纸模的孔没有恰好覆盖全部上色格。")
    if holes_a & holes_b:
        problems.append("存在两张纸模都开孔的格。")
    whites = {(r, c) for r in range(size) for c in range(size)} - colored
    if (holes_a | holes_b) & whites:
        problems.append("留白格上被开了孔。")
    for name, holes in (("A", holes_a), ("B", holes_b)):
        reachable = _reachable_from_border(size, frozenset(holes))
        isolated = ({(r, c) for r in range(size) for c in range(size)}
                    - frozenset(holes) - reachable)
        if isolated:
            problems.append(f"纸模{name}存在无法连到外圈纸框的余纸："
                            f"{sorted(isolated)}")
    return problems
