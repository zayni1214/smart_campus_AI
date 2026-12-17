"""
comparison.py   (Student 1 - Search and Navigation)

Academic comparison mode: run every algorithm of one graph family on the same
problem and report cost, steps, expanded nodes, time and optimality.

Input: two nodes and the graph type.
Output: one table with a row for each algorithm.
"""
from __future__ import annotations

from typing import Any

from campus_ai.search.base import NoRouteError
from campus_ai.search.graph import load_graph
from campus_ai.search.policy import ALGORITHMS, GRAPH_FAMILIES, select_algorithm
from campus_ai.search.uninformed import ucs


def compare_algorithms(source: str, destination: str,
                       graph_type: str = "weighted") -> dict[str, Any]:
    """
    Compare all algorithms that apply to a graph type.
    Input: two nodes and the graph type.
    Output: the operational choice, the true optimal cost and one row per algorithm.
    A row's cost is "optimal" if it equals the UCS cost on the same graph.
    Raises SearchError for an invalid node or if no route exists at all.
    """
    graph = load_graph(graph_type)
    operational = select_algorithm(graph_type, graph.heuristic_available)
    best_cost = ucs(graph, source, destination)["cost"]
    rows = []
    for name in GRAPH_FAMILIES[graph_type]:
        try:
            result = ALGORITHMS[name](graph, source, destination)
            result.update(found=True, optimal=result["cost"] == best_cost)
        except NoRouteError as problem:  # for example DLS with a limit that is too small
            result = {"algorithm_used": name, "found": False, "optimal": False,
                      "note": str(problem)}
        rows.append({**result, "operational": name == operational})
    return {"source": source, "destination": destination, "graph_type": graph_type,
            "operational_algorithm": operational, "optimal_cost": best_cost, "rows": rows}
