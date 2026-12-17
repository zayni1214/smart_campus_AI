"""
graph.py   (Student 1 - Search and Navigation)

The predefined campus map. Input: data/campus_graph.json. Output: CampusGraph
objects that answer "who are the neighbours?", "what does this road cost?" and
"how far does the goal look?" (the heuristic). The unweighted map is the same
topology with every road costing 1.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from typing import Any

from campus_ai import config


class CampusGraph:
    """An undirected campus map with optional node coordinates."""

    def __init__(self, nodes: dict[str, dict[str, float]],
                 edges: list[dict[str, Any]], graph_type: str = "weighted") -> None:
        """
        Build the adjacency lists.
        Input: node coordinates, edge records {a, b, weight}, and the graph type.
        Raises ValueError for an unknown type or an edge that uses an unknown node.
        """
        if graph_type not in config.GRAPH_TYPES:
            raise ValueError("Graph type must be one of: " + ", ".join(config.GRAPH_TYPES))
        self.graph_type = graph_type
        self.nodes = nodes
        self.edges = [
            {**edge, "weight": edge["weight"] if graph_type == "weighted" else 1}
            for edge in edges
        ]
        self._adjacency: dict[str, dict[str, int]] = {node: {} for node in nodes}
        for edge in self.edges:
            if edge["a"] not in nodes or edge["b"] not in nodes:
                raise ValueError(f"Edge uses an unknown node: {edge['a']} - {edge['b']}")
            self._adjacency[edge["a"]][edge["b"]] = edge["weight"]
            self._adjacency[edge["b"]][edge["a"]] = edge["weight"]
        self._heuristic_scale = self._smallest_cost_per_length()

    def __contains__(self, node: object) -> bool:
        """Return True if the node exists on this map."""
        return node in self._adjacency

    def __len__(self) -> int:
        """Return the number of nodes."""
        return len(self._adjacency)

    def neighbors(self, node: str) -> list[tuple[str, int]]:
        """Return (neighbour, cost) pairs in alphabetical order so runs are repeatable."""
        return sorted(self._adjacency[node].items())

    def path_cost(self, path: list[str]) -> int:
        """Return the total road cost along a list of connected nodes."""
        return sum(self._adjacency[a][b] for a, b in zip(path, path[1:]))

    @property
    def heuristic_available(self) -> bool:
        """Return True if every node has coordinates, so a heuristic can be computed."""
        return all("x" in node and "y" in node for node in self.nodes.values())

    def heuristic(self, node: str, goal: str) -> float:
        """
        Estimate the remaining cost from node to goal.
        The straight-line distance is scaled by the cheapest cost-per-length road.
        No road can beat that rate, so the estimate never exceeds the true cost
        (admissible) and obeys the triangle inequality (consistent).
        """
        return self._heuristic_scale * self._length(node, goal)

    def _length(self, a: str, b: str) -> float:
        """Return the straight-line distance between two nodes."""
        first, second = self.nodes[a], self.nodes[b]
        return math.hypot(first["x"] - second["x"], first["y"] - second["y"])

    def _smallest_cost_per_length(self) -> float:
        """Return the smallest weight/length ratio over all roads (0 without coordinates)."""
        if not self.heuristic_available:
            return 0.0
        ratios = [edge["weight"] / self._length(edge["a"], edge["b"])
                  for edge in self.edges if self._length(edge["a"], edge["b"]) > 0]
        return min(ratios, default=0.0)


@lru_cache(maxsize=None)
def load_graph(graph_type: str = config.DEFAULT_GRAPH_TYPE) -> CampusGraph:
    """Load the campus map once per graph type and reuse it (it is never modified)."""
    data = json.loads(config.GRAPH_FILE.read_text(encoding="utf-8"))
    return CampusGraph(data["nodes"], data["edges"], graph_type)
