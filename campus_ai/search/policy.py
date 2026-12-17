"""
policy.py   (Student 1 - Search and Navigation)

The official operational policy. In operational mode exactly one algorithm runs
and one route is returned:
    unweighted graph                      -> BFS
    weighted graph, heuristic available   -> A*
    weighted graph, heuristic unavailable -> UCS

Input: two nodes, the graph type and whether a heuristic may be used.
Output: the standard search object for the route.
"""
from __future__ import annotations

from typing import Any, Optional

from campus_ai import config
from campus_ai.search.base import SearchFunction
from campus_ai.search.graph import CampusGraph, load_graph
from campus_ai.search.informed import a_star, greedy_best_first, rbfs
from campus_ai.search.uninformed import bfs, bidirectional_bfs, dfs, dls, ids, ucs

ALGORITHMS: dict[str, SearchFunction] = {
    "BFS": bfs, "DFS": dfs, "DLS": dls, "IDS": ids, "Bidirectional BFS": bidirectional_bfs,
    "UCS": ucs, "Greedy Best-First": greedy_best_first, "A*": a_star, "RBFS": rbfs,
}
GRAPH_FAMILIES: dict[str, list[str]] = {
    "unweighted": ["BFS", "DFS", "DLS", "IDS", "Bidirectional BFS"],
    "weighted": ["UCS", "Greedy Best-First", "A*", "RBFS"],
}


def select_algorithm(graph_type: str, heuristic_available: bool) -> str:
    """Return the algorithm name that the official policy chooses."""
    if graph_type not in config.GRAPH_TYPES:
        raise ValueError("Graph type must be one of: " + ", ".join(config.GRAPH_TYPES))
    if graph_type == "unweighted":
        return "BFS"
    return "A*" if heuristic_available else "UCS"


def find_route(source: str, destination: str,
               graph_type: str = config.DEFAULT_GRAPH_TYPE,
               use_heuristic: bool = True,
               graph: Optional[CampusGraph] = None) -> dict[str, Any]:
    """
    Find the one operational route.
    Input: two nodes, the graph type, whether a heuristic may be used, and an
    optional custom map (used by tests).
    Output: the standard search object plus the graph type that was used.
    Raises SearchError if there is no route.
    """
    campus = graph or load_graph(graph_type)
    name = select_algorithm(campus.graph_type, use_heuristic and campus.heuristic_available)
    return {**ALGORITHMS[name](campus, source, destination), "graph_type": campus.graph_type}


def run_algorithm(name: str, source: str, destination: str,
                  graph_type: Optional[str] = None) -> dict[str, Any]:
    """
    Run one named algorithm for the academic demo mode.
    Without a graph type, the algorithm runs on the family it belongs to.
    Raises ValueError for an unknown algorithm.
    """
    if name not in ALGORITHMS:
        raise ValueError("Algorithm must be one of: " + ", ".join(ALGORITHMS))
    family = next(kind for kind, names in GRAPH_FAMILIES.items() if name in names)
    chosen_type = graph_type or family
    result = ALGORITHMS[name](load_graph(chosen_type), source, destination)
    return {**result, "graph_type": chosen_type}
