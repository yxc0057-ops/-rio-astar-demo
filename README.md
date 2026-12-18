# Rio de Janeiro A* 路径规划演示

在巴西里约热内卢真实道路网络上运行并可视化 A* 路径搜索的离线桌面演示（v0.1.1）。

![里约热内卢 A* 路径规划演示](docs/rio_map_demo.png)

## 功能

- 使用 OpenStreetMap 真实有向机动车路网，覆盖 Centro、Lapa、Flamengo、Botafogo 和 Urca 一带。
- 在 `live_demo.py` 中用 Python 标准库 `heapq` 实现 A*，支持 `travel_time`（预计行程时间）和 `length`（距离）两种代价。
- 内置 10 组已吸附到路网节点的起终点，可切换路线并运行搜索。
- 使用 Tkinter + Matplotlib 展示搜索过程：探索节点按顺序出现，可拖动进度条或播放/暂停动画。
- 依赖安装完成后，运行期间只读取仓库内的固定地图资源，不请求在线地图服务。

![A* 搜索过程截图](docs/live_demo_screenshot.png)

## 数据概况

| 项目 | 数值 |
| --- | --- |
| 区域 | Centro, Lapa, Flamengo, Botafogo, Urca |
| 边界框（左、下、右、上） | `(-43.216, -22.96, -43.142, -22.892)` |
| 坐标参考系 | `EPSG:4326`（显示前由 OSMnx 投影） |
| 路网节点 | 2,701 |
| 有向边 | 4,860 |
| 预设起终点 | 10 组，均可成功规划 |
| 路网类型 | `drive`，取最大强连通分量 |

## 运行

已在 Windows、Python 3.13.5 环境测试。先克隆仓库并创建虚拟环境：

```powershell
git clone https://github.com/yxc0057-ops/-rio-astar-demo.git rio-astar-demo
cd rio-astar-demo

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe live_demo.py
```

Windows 下完成上面的环境创建和依赖安装后，也可以双击 `run_demo.bat` 启动。

## 测试

在仓库根目录运行（需先按上面的步骤安装依赖）：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

测试会加载 `rio_drive_graph.graphml`，检查：

- 启发式速度上界对图中每条边都满足可采纳条件；
- 10 组预设起终点在 `travel_time` 与 `length` 两种代价下的 A* 结果与 NetworkX 最短路径一致；
- 同起终点和不可达目标时的行为。

## 界面操作

1. 在 **Demo start / end** 中选择一组预设起终点。
2. 在 **Route cost** 中选择 **Travel time** 或 **Distance**。
3. 点击 **Run A\*** 运行搜索并查看探索节点数、路线距离、预计行程时间和运行耗时。
4. 拖动 **Search progress** 进度条逐步查看节点扩展顺序，或点击 **Play / Pause** 播放和暂停。

## A* 实现要点

- `live_demo.py` 中的 `astar(G, source, target, weight)` 直接接受有向多重图节点编号。
- 启发函数使用节点到目标的欧氏距离：按 `travel_time` 搜索时除以由边属性得到的最大速度上界（`speed_kph` 以及相邻节点欧氏距离/行程时间），按 `length` 搜索时直接使用投影后的距离。
- 搜索记录每个节点的累计代价 `g_score`、父节点 `parent`、已扩展集合和节点扩展顺序，界面据此回放最优路线和搜索过程。

## 仓库结构

```text
live_demo.py                    首版单图 A* 演示与 Tkinter 界面
usage_example.py                可选的 NetworkX 最短路径读取示例（不是界面入口）
rio_drive_graph.graphml          A* 使用的有向路网图
demo_pairs.csv                  10 组起终点及其吸附节点
rio_demo_background.png         与路网坐标对齐的演示底图
map_metadata.json               区域、统计值、来源与 OSM 署名
requirements.txt                已验证的 Python 依赖版本
run_demo.bat                    Windows 启动脚本
tests/test_astar.py             A* 启发式与最优性回归测试
docs/                           演示预览与界面截图
data/                           原始地图图层与预计算路线数据（运行时非必需）
```

`live_demo.py` 通过 `Path(__file__).resolve().parent` 读取同目录下的 `rio_drive_graph.graphml`、`demo_pairs.csv` 和 `rio_demo_background.png`，请保持这三个文件与脚本在同一级目录。

## 首版范围

本版本只包含里约热内卢单张地图、10 组预设起终点和 A* 搜索可视化；不包含任意起终点选择、实时路况、动态重规划或多城市切换。

## 版本更新

### v0.1.1（2026-12-18）

- 修复 `travel_time` 模式下 A* 启发函数的速度上界：从边属性与行程时间推导可采纳上界，避免对 90 km/h 道路高估剩余时间。
- 新增 `tests/test_astar.py`，覆盖启发式可采纳性、10 组预设路线的 A* / Dijkstra 最优代价一致性及边界情况。
- 补充测试运行说明，并修正带前导连字符的仓库克隆命令。

### v0.1.0

- 首个公开版本：仅里约热内卢单地图、10 组预设路线及 A* 搜索过程可视化。

## 数据来源与许可

本仓库的地图数据与派生地图资源来自 **© OpenStreetMap contributors**，按 [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/) 提供：

- OpenStreetMap 版权说明：<https://www.openstreetmap.org/copyright>
- `rio_drive_graph.graphml`、`data/` 中的 `rio_*` 图层与 `demo_routes.geojson` 保留 OSM 数据来源和署名。
- `rio_demo_background.png`、`docs/rio_map_demo.png`、`docs/rio_map_clean.png` 是由 OSM 数据渲染得到的派生地图资源，同样应保留 OSM 署名与 ODbL 说明。

转载、再分发或修改这些地图数据时，请遵守 ODbL 的署名和相同方式共享要求。
