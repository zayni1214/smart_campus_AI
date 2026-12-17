"""
informed.py   (Student 1 - Search and Navigation)

Algorithms guided by the heuristic: Greedy Best-First Search, A* and RBFS.
Input: a CampusGraph, a source and a goal. Output: the standard search object.
"""
from __future__ import annotations

import heapq
import math

from campus_ai.search.base import Path, search_algorithm
from campus_ai.search.graph import CampusGraph


@search_algorithm("Greedy Best-First")
def greedy_best_first(graph: CampusGraph, source: str, goal: str,
                      expanded: list[str]) -> Path:
    """Greedy Best-First: go where the goal looks closest; ignores the cost so far."""
    frontier = [(graph.heuristic(source, goal), [source])]
    visited: set[str] = set()
    while frontier:
        _, path = heapq.heappop(frontier)
        node = path[-1]
        if node in visited:
            continue
        visited.add(node)
        expanded.append(node)
        if node == goal:
            return path
        for neighbor, _ in graph.neighbors(node):
            if neighbor not in visited:
                heapq.heappush(frontier, (graph.heuristic(neighbor, goal), path + [neighbor]))
    return None


@search_algorithm("A*")
def a_star(graph: CampusGraph, source: str, goal: str, expanded: list[str]) -> Path:
    """A*: expand the lowest f = cost so far + heuristic; optimal as the heuristic is admissible."""
    frontier = [(graph.heuristic(source, goal), 0, [source])]
    best_cost = {source: 0}
    while frontier:
        _, cost, path = heapq.heappop(frontier)
        node = path[-1]
        if cost > best_cost[node]:
            continue  # a cheaper route to this node was already expanded
        expanded.append(node)
        if node == goal:
            return path
        for neighbor, weight in graph.neighbors(node):
            new_cost = cost + weight
            if new_cost < best_cost.get(neighbor, math.inf):
                best_cost[neighbor] = new_cost
                f_value = new_cost + graph.heuristic(neighbor, goal)
                heapq.heappush(frontier, (f_value, new_cost, path + [neighbor]))
    return None


def _rbfs_visit(graph: CampusGraph, path: list[str], goal: str, cost: int, f_value: float,
                f_limit: float, expanded: list[str]) -> tuple[Path, float]:
    """
    Explore below the end of `path` while its f-value stays within f_limit.
    Output: (path or None, backed-up f-value) so the caller remembers how good
    this branch was after leaving it.
    """
    node = path[-1]
    expanded.append(node)
    if node == goal:
        return path, f_value
    # Each child is [f, name, cost]; a child is never better than its parent.
    children = [[max(cost + weight + graph.heuristic(name, goal), f_value), name, cost + weight]
                for name, weight in graph.neighbors(node) if name not in path]
    while children:
        children.sort()
        best = children[0]
        if best[0] > f_limit or best[0] == math.inf:
            return None, best[0]
        alternative = children[1][0] if len(children) > 1 else math.inf
        found, best[0] = _rbfs_visit(graph, path + [best[1]], goal, best[2], best[0],
                                     min(f_limit, alternative), expanded)
        if found:
            return found, best[0]
    return None, math.inf


@search_algorithm("RBFS")
def rbfs(graph: CampusGraph, source: str, goal: str, expanded: list[str]) -> Path:
    """Recursive Best-First Search: optimal like A*, but keeps only one branch in memory."""
    path, _ = _rbfs_visit(graph, [source], goal, 0, graph.heuristic(source, goal),
                          math.inf, expanded)
    return path
