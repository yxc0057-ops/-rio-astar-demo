from __future__ import annotations

import heapq
import math
import time
from pathlib import Path

from matplotlib import pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import networkx as nx
import osmnx as ox
import pandas as pd
import tkinter as tk
from tkinter import messagebox, ttk

HERE = Path(__file__).resolve().parent
GRAPH_PATH = HERE / "rio_drive_graph.graphml"
PAIRS_PATH = HERE / "demo_pairs.csv"
MAP_PATH = HERE / "rio_demo_background.png"


def max_speed_mps(G) -> float:
    """Return an upper bound on straight-line speed between adjacent nodes."""
    bound = 0.0
    for u, v, data in G.edges(data=True):
        speed_kph = data.get("speed_kph")
        if speed_kph is not None:
            bound = max(bound, float(speed_kph) / 3.6)
        travel_time = data.get("travel_time")
        if travel_time is not None and float(travel_time) > 0.0:
            dx = float(G.nodes[u]["x"]) - float(G.nodes[v]["x"])
            dy = float(G.nodes[u]["y"]) - float(G.nodes[v]["y"])
            bound = max(bound, math.hypot(dx, dy) / float(travel_time))
    if bound > 0.0:
        return bound
    return max(1.0, float(G.graph.get("max_speed_mps", 22.22)))


def astar(G, source: int, target: int, weight: str = "travel_time"):
    """Return route and node expansion order for a directed MultiDiGraph."""
    tx = float(G.nodes[target]["x"])
    ty = float(G.nodes[target]["y"])
    speed_bound = max_speed_mps(G)

    def heuristic(node: int) -> float:
        dx = float(G.nodes[node]["x"]) - tx
        dy = float(G.nodes[node]["y"]) - ty
        distance = math.hypot(dx, dy)
        return distance / speed_bound if weight == "travel_time" else distance

    counter = 0
    queue = [(heuristic(source), counter, source)]
    g_score = {source: 0.0}
    parent = {source: None}
    closed = set()
    expansion_order = []

    while queue:
        _, _, current = heapq.heappop(queue)
        if current in closed:
            continue
        closed.add(current)
        expansion_order.append(current)

        if current == target:
            break

        for _, neighbor, _, edge in G.out_edges(current, keys=True, data=True):
            edge_weight = edge.get(weight)
            if edge_weight is None:
                continue
            candidate = g_score[current] + float(edge_weight)
            if candidate < g_score.get(neighbor, math.inf):
                g_score[neighbor] = candidate
                parent[neighbor] = current
                counter += 1
                heapq.heappush(queue, (candidate + heuristic(neighbor), counter, neighbor))

    if target not in parent:
        raise nx.NetworkXNoPath(f"No route from {source} to {target}")

    route = []
    node = target
    while node is not None:
        route.append(node)
        node = parent[node]
    route.reverse()
    return route, expansion_order


class RioDemo:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("Rio de Janeiro | A* Live Demo")
        root.geometry("1460x900")
        root.configure(bg="#F5F1E8")

        self.G = ox.load_graphml(GRAPH_PATH)
        self.Gp = ox.project_graph(self.G)
        self.pairs = pd.read_csv(PAIRS_PATH)
        self.map_img = plt.imread(MAP_PATH)
        self.route_nodes = []
        self.expansion_order = []
        self.route_gdf = None
        self.playing = False
        self.speed_after_id = None

        self.pair_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="travel_time")
        self.step_var = tk.IntVar(value=0)
        self.stats_var = tk.StringVar(value="选择起终点后运行 A*")

        self.build_ui()

    def build_ui(self):
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill="both", expand=True)

        controls = ttk.Frame(outer, width=320)
        controls.pack(side="left", fill="y", padx=(0, 12))

        ttk.Label(controls, text="Rio de Janeiro", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        ttk.Label(
            controls,
            text="Centro · Flamengo · Botafogo · Urca",
            font=("Segoe UI", 10),
            foreground="#60717A",
        ).pack(anchor="w", pady=(0, 18))

        ttk.Label(controls, text="Demo start / end", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        pair_values = [f"{int(row.pair_id):02d}  {row['name']}" for _, row in self.pairs.iterrows()]
        self.pair_combo = ttk.Combobox(controls, values=pair_values, state="readonly", width=36)
        self.pair_combo.current(4)
        self.pair_combo.pack(fill="x", pady=(4, 16))

        ttk.Label(controls, text="Route cost", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        mode_frame = ttk.Frame(controls)
        mode_frame.pack(fill="x", pady=(4, 16))
        ttk.Radiobutton(mode_frame, text="Travel time", variable=self.mode_var, value="travel_time").pack(anchor="w")
        ttk.Radiobutton(mode_frame, text="Distance", variable=self.mode_var, value="length").pack(anchor="w")

        ttk.Button(controls, text="Run A*", command=self.run_search).pack(fill="x", pady=(0, 8))
        action_row = ttk.Frame(controls)
        action_row.pack(fill="x", pady=(0, 12))
        ttk.Button(action_row, text="Play", command=self.start_play).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ttk.Button(action_row, text="Pause", command=self.pause_play).pack(side="left", fill="x", expand=True, padx=(4, 0))

        ttk.Label(controls, text="Search progress", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.step_scale = tk.Scale(
            controls,
            from_=0,
            to=1,
            orient="horizontal",
            resolution=1,
            variable=self.step_var,
            command=self.on_step,
            bg="#F5F1E8",
            highlightthickness=0,
            length=280,
        )
        self.step_scale.pack(fill="x", pady=(2, 14))

        ttk.Label(controls, textvariable=self.stats_var, wraplength=290, justify="left").pack(anchor="w", fill="x")
        ttk.Label(
            controls,
            text="Offline demo. Data © OpenStreetMap contributors, ODbL.",
            foreground="#6C7A84",
            font=("Segoe UI", 8),
            wraplength=290,
        ).pack(side="bottom", anchor="w", pady=(30, 0))

        map_frame = ttk.Frame(outer)
        map_frame.pack(side="left", fill="both", expand=True)
        self.figure, self.ax = plt.subplots(figsize=(10, 8), dpi=110)
        self.figure.patch.set_facecolor("#F5F1E8")
        self.canvas = FigureCanvasTkAgg(self.figure, master=map_frame)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.draw_base()

    def draw_base(self):
        nodes, _ = ox.graph_to_gdfs(self.Gp)
        minx, miny, maxx, maxy = nodes.total_bounds
        pad_x, pad_y = (maxx - minx) * 0.025, (maxy - miny) * 0.025
        self.extent = (minx - pad_x, maxx + pad_x, miny - pad_y, maxy + pad_y)
        self.ax.clear()
        self.ax.imshow(self.map_img, extent=self.extent, origin="upper", zorder=0)
        self.ax.set_xlim(self.extent[0], self.extent[1])
        self.ax.set_ylim(self.extent[2], self.extent[3])
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        self.ax.set_title("A* path search on a real Rio de Janeiro road network", loc="left", fontsize=15, weight="bold")
        self.canvas.draw_idle()

    def selected_pair(self):
        idx = self.pair_combo.current()
        return self.pairs.iloc[idx]

    def run_search(self):
        self.pause_play()
        pair = self.selected_pair()
        source = int(pair["source_node"])
        target = int(pair["target_node"])
        weight = self.mode_var.get()
        started = time.perf_counter()
        try:
            self.route_nodes, self.expansion_order = astar(self.Gp, source, target, weight)
        except Exception as exc:
            messagebox.showerror("A* failed", str(exc))
            return
        runtime = time.perf_counter() - started
        self.route_gdf = ox.routing.route_to_gdf(self.Gp, self.route_nodes, weight=weight)
        length_m = float(self.route_gdf["length"].sum())
        time_s = float(self.route_gdf["travel_time"].sum())
        self.stats_var.set(
            f"Expanded nodes: {len(self.expansion_order):,}\n"
            f"Route distance: {length_m / 1000:.2f} km\n"
            f"Estimated travel time: {time_s / 60:.1f} min\n"
            f"A* runtime: {runtime * 1000:.1f} ms"
        )
        self.step_scale.configure(to=max(1, len(self.expansion_order)))
        self.step_var.set(0)
        self.update_plot(0)

    def on_step(self, value):
        self.update_plot(int(float(value)))

    def draw_route(self):
        if not self.route_gdf is None:
            for geom in self.route_gdf.geometry:
                if geom.geom_type == "LineString":
                    x, y = geom.xy
                    self.ax.plot(x, y, color="#168F8A", linewidth=4.2, solid_capstyle="round", zorder=8)

    def update_plot(self, step: int):
        self.draw_base()
        pair = self.selected_pair()
        sx = float(self.Gp.nodes[int(pair["source_node"])]["x"])
        sy = float(self.Gp.nodes[int(pair["source_node"])]["y"])
        tx = float(self.Gp.nodes[int(pair["target_node"])]["x"])
        ty = float(self.Gp.nodes[int(pair["target_node"])]["y"])
        self.ax.scatter([sx], [sy], s=105, c="#159C92", edgecolors="white", linewidths=1.2, zorder=11)
        self.ax.scatter([tx], [ty], s=95, c="#E0783F", marker="D", edgecolors="white", linewidths=1.2, zorder=11)
        self.ax.text(sx, sy, "S", color="white", ha="center", va="center", fontsize=7, weight="bold", zorder=12)
        self.ax.text(tx, ty, "E", color="white", ha="center", va="center", fontsize=7, weight="bold", zorder=12)

        if self.expansion_order and step > 0:
            shown = self.expansion_order[:step]
            xs = [float(self.Gp.nodes[n]["x"]) for n in shown]
            ys = [float(self.Gp.nodes[n]["y"]) for n in shown]
            self.ax.scatter(xs, ys, s=9, c="#F08B4B", alpha=0.55, edgecolors="none", zorder=6)
            cx = float(self.Gp.nodes[shown[-1]]["x"])
            cy = float(self.Gp.nodes[shown[-1]]["y"])
            self.ax.scatter([cx], [cy], s=85, c="#071A2B", edgecolors="white", linewidths=1.0, zorder=10)

        if self.route_nodes and step >= len(self.expansion_order):
            self.draw_route()

        self.ax.set_title(
            f"{pair['name']}  |  explored {step:,} / {len(self.expansion_order):,} nodes",
            loc="left",
            fontsize=14,
            weight="bold",
        )
        self.canvas.draw_idle()

    def start_play(self):
        if not self.expansion_order:
            self.run_search()
            if not self.expansion_order:
                return
        self.playing = True
        self.play_tick()

    def pause_play(self):
        self.playing = False
        if self.speed_after_id is not None:
            try:
                self.root.after_cancel(self.speed_after_id)
            except Exception:
                pass
            self.speed_after_id = None

    def play_tick(self):
        if not self.playing:
            return
        current = self.step_var.get()
        maximum = len(self.expansion_order)
        if current >= maximum:
            self.playing = False
            return
        increment = max(1, maximum // 100)
        self.step_var.set(min(maximum, current + increment))
        self.update_plot(self.step_var.get())
        self.speed_after_id = self.root.after(90, self.play_tick)


def main():
    root = tk.Tk()
    RioDemo(root)
    root.mainloop()


if __name__ == "__main__":
    main()
