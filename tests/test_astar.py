"""Regression tests for the A* implementation in live_demo.py."""

import math
import sys
import unittest
from pathlib import Path

import networkx as nx
import osmnx as ox
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from live_demo import astar, max_speed_mps

GRAPH_PATH = ROOT / "rio_drive_graph.graphml"
PAIRS_PATH = ROOT / "demo_pairs.csv"


class TestAStar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = ox.project_graph(ox.load_graphml(GRAPH_PATH))
        cls.pairs = pd.read_csv(PAIRS_PATH)

    def test_heuristic_speed_bound_covers_all_edges(self):
        max_kph = max(float(d["speed_kph"]) for _, _, d in self.graph.edges(data=True))
        self.assertGreaterEqual(max_speed_mps(self.graph), max_kph / 3.6)
        for u, v, data in self.graph.edges(data=True):
            dx = float(self.graph.nodes[u]["x"]) - float(self.graph.nodes[v]["x"])
            dy = float(self.graph.nodes[u]["y"]) - float(self.graph.nodes[v]["y"])
            self.assertLessEqual(
                math.hypot(dx, dy) / max_speed_mps(self.graph),
                float(data["travel_time"]) + 1e-6,
                msg=f"heuristic overestimates edge ({u}, {v})",
            )

    def test_astar_matches_dijkstra_on_demo_pairs(self):
        for _, pair in self.pairs.iterrows():
            source = int(pair["source_node"])
            target = int(pair["target_node"])
            for weight in ("travel_time", "length"):
                with self.subTest(pair=pair["pair_id"], weight=weight):
                    route, expansion_order = astar(self.graph, source, target, weight)
                    self.assertEqual(route[0], source)
                    self.assertEqual(route[-1], target)
                    route_gdf = ox.routing.route_to_gdf(self.graph, route, weight=weight)
                    actual_cost = float(route_gdf[weight].sum())
                    optimal_cost = nx.shortest_path_length(self.graph, source, target, weight=weight)
                    self.assertAlmostEqual(actual_cost, optimal_cost, places=6)
                    self.assertEqual(expansion_order[-1], target)

    def test_astar_handles_same_source_and_target(self):
        node = int(self.pairs.iloc[0]["source_node"])
        route, expansion_order = astar(self.graph, node, node, "travel_time")
        self.assertEqual(route, [node])
        self.assertEqual(expansion_order, [node])

    def test_astar_raises_for_unreachable_target(self):
        graph = nx.MultiDiGraph()
        graph.add_node(1, x=0.0, y=0.0)
        graph.add_node(2, x=1.0, y=0.0)
        graph.add_node(3, x=2.0, y=0.0)
        graph.add_edge(1, 2, length=1.0, travel_time=1.0, speed_kph=3.6)
        with self.assertRaises(nx.NetworkXNoPath):
            astar(graph, 1, 3, "length")

    def test_max_speed_prefers_edge_speed_attribute(self):
        graph = nx.MultiDiGraph()
        graph.add_edge(1, 2, speed_kph=90.0)
        self.assertAlmostEqual(max_speed_mps(graph), 25.0)
        self.assertAlmostEqual(max_speed_mps(nx.MultiDiGraph()), 22.22)


if __name__ == "__main__":
    unittest.main()
