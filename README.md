# 喷绘制模 · 双纸模分孔试排（Flask）

师傅在 N×N 网格（N ≤ 8）上画单色图（上色格 ≤ 24），系统把每个上色格
分配到两张纸模 A/B 之一开孔，并保证：

- 每个上色格恰好在一张纸模上开孔；
- 留白格两张纸模都留纸；
- 每张纸模的余纸沿格边（四邻接）连通到网格外圈的固定纸框，
  不允许出现被已开孔格围死的孤岛纸；
- 师傅预先登记的已剪孔必须保留；
- 改图或补记开孔会撤下旧版结果，按新输入重新试排；
- 排不出时保留输入并提示无解。

## 启动（Docker Compose）

```bash
docker compose up --build
# 浏览器打开 http://localhost:8000
```

页面内置三个样例：心形 6×6（可排）、纸环 5×5（可排）、
纸环补记已剪孔（无解，演示输入保留与无解提示）。

## 本地无 Docker 时直接运行

```bash
pip install -r requirements.txt
python app/app.py          # http://127.0.0.1:8000
```

## 求解算法

`app/solver.py` 采用带回溯的约束搜索：

1. 每个待分配上色格取值 A/B；
2. 约束传播：对每张纸模，从网格外圈做 BFS，计算不经过本张确定孔的
   可达区域。确定留纸格（全部留白格 + 分配给另一张的上色格）若落在
   可达区域外即冲突剪枝；不可达区域内的待分配格被强制在本张开孔；
3. 启发式选格（优先靠外圈）+ DFS，找到第一个可行方案即返回，
   并区分「已剪孔 existing」与「本版新剪 new」。

## 实测

```bash
python -I tests/run_solver_tests.py
```

覆盖：纸环原样可排、补记四邻已剪孔后无解、松绑后恢复可排、
心形 23 格、8×8/24 格边界规模、7 类输入校验、100 组随机模糊
（可行解独立复核 + 对抗构造稳定无解）、HTTP 接口（真实 Flask；
本机无 Flask 时用标准库 WSGI 垫片驱动同一份 `app.py`）。

## 目录

```
app/
  app.py              Flask 路由与 JSON 接口
  solver.py           求解器（无第三方依赖，可单独导入）
  templates/index.html 单页前端（点格画图、登记已剪孔、双纸模结果图）
tests/
  run_solver_tests.py 实测脚本
  flask_shim.py       无 Flask 环境下的最小 WSGI 垫片
  wsgi_client.py      垫片配套测试客户端
  serve_smoke.py      标准库 HTTP 冒烟服务
Dockerfile / docker-compose.yml / requirements.txt
```
