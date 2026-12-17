"""
uninformed.py   (Student 1 - Search and Navigation)

Algorithms that use no heuristic: BFS, DFS, DLS, IDS, Bidirectional BFS and UCS.
Input: a CampusGraph, a source and a goal. Output: the standard search object.
"Expanded" counts every node an algorithm takes out and examines, goal included.
"""
from __future__ import annotations

import heapq
from collections import deque
from typing import Optional

from campus_ai import config
from campus_ai.search.base import Path, rebuild_path, search_algorithm
from campus_ai.search.graph import CampusGraph


@search_algorithm("BFS")
def bfs(graph: CampusGraph, source: str, goal: str, expanded: list[str]) -> Path:
    """Breadth-First Search: explore level by level, which gives the fewest hops."""
    parents: dict[str, Optional[str]] = {source: None}
    frontier = deque([source])
    while frontier:
        node = frontier.popleft()
        expanded.append(node)
        if node == goal:
            return rebuild_path(parents, node)
        for neighbor, _ in graph.neighbors(node):
            if neighbor not in parents:
                parents[neighbor] = node
                frontier.append(neighbor)
    return None


@search_algorithm("DFS")
def dfs(graph: CampusGraph, source: str, goal: str, expanded: list[str]) -> Path:
    """Depth-First Search: follow one branch to its end first; finds a route, not the best."""
    stack = [[source]]
    visited: set[str] = set()
    while stack:
        path = stack.pop()
        node = path[-1]
        if node in visited:
            continue
        visited.add(node)
        expanded.append(node)
        if node == goal:
            return path
        # Push in reverse so the alphabetically first neighbour is explored first.
        for neighbor, _ in reversed(graph.neighbors(node)):
            if neighbor not in visited:
                stack.append(path + [neighbor])
    return None


def _depth_limited(graph: CampusGraph, path: list[str], goal: str, limit: int,
                   expanded: list[str]) -> tuple[Path, bool]:
    """
    Search below the end of `path` using at most `limit` more roads.
    Output: (path or None, cutoff). Cutoff is True if the limit hid part of the map.
    """
    node = path[-1]
    expanded.append(node)
    if node == goal:
        return path, False
    if limit == 0:
        return None, True
    cutoff = False
    for neighbor, _ in graph.neighbors(node):
        if neighbor in path:
            continue
        found, was_cut = _depth_limited(graph, path + [neighbor], goal, limit - 1, expanded)
        if found:
            return found, False
        cutoff = cutoff or was_cut
    return None, cutoff


@search_algorithm("DLS")
def dls(graph: CampusGraph, source: str, goal: str, expanded: list[str],
        limit: int = config.DEFAULT_DEPTH_LIMIT) -> Path:
    """Depth-Limited Search: DFS that never goes deeper than `limit` roads."""
    path, _ = _depth_limited(graph, [source], goal, limit, expanded)
    return path


@search_algorithm("IDS")
def ids(graph: CampusGraph, source: str, goal: str, expanded: list[str]) -> Path:
    """
    Iterative Deepening Search: repeat DLS with limits 0, 1, 2, ...
    Every repeated visit is counted, because that repetition is the real cost of IDS.
    """
    for limit in range(len(graph)):
        path, cutoff = _depth_limited(graph, [source], goal, limit, expanded)
        if path or not cutoff:
            return path
    return None


def _expand_level(graph: CampusGraph, level: list[str], parents: dict[str, Optional[str]],
                  other_side: dict[str, Optional[str]],
                  expanded: list[str]) -> tuple[list[str], list[str]]:
    """Expand one full BFS level; return (next level, nodes where both searches meet)."""
    next_level: list[str] = []
    for node in level:
        expanded.append(node)
        for neighbor, _ in graph.neighbors(node):
            if neighbor not in parents:
                parents[neighbor] = node
                next_level.append(neighbor)
    return next_level, [node for node in next_level if node in other_side]


@search_algorithm("Bidirectional BFS")
def bidirectional_bfs(graph: CampusGraph, source: str, goal: str,
                      expanded: list[str]) -> Path:
    """
    Bidirectional BFS: search from both ends, one full level at a time, until they meet.
    All meeting points of that level are compared, so the route has the fewest hops.
    """
    if source == goal:
        expanded.append(source)
        return [source]
    front: dict[str, Optional[str]] = {source: None}
    back: dict[str, Optional[str]] = {goal: None}
    front_level, back_level = [source], [goal]
    while front_level and back_level:
        if len(front_level) <= len(back_level):
            front_level, meetings = _expand_level(graph, front_level, front, back, expanded)
        else:
            back_level, meetings = _expand_level(graph, back_level, back, front, expanded)
        if meetings:
            routes = [rebuild_path(front, node) + rebuild_path(back, node)[::-1][1:]
                      for node in meetings]
            return min(routes, key=len)
    return None


@search_algorithm("UCS")
def ucs(graph: CampusGraph, source: str, goal: str, expanded: list[str]) -> Path:
    """Uniform-Cost Search: always expand the cheapest route so far; optimal, no heuristic."""
    frontier: list[tuple[int, list[str]]] = [(0, [source])]
    best_cost = {source: 0}
    while frontier:
        cost, path = heapq.heappop(frontier)
        node = path[-1]
        if cost > best_cost[node]:
            continue  # a cheaper route to this node was already expanded
        expanded.append(node)
        if node == goal:
            return path
        for neighbor, weight in graph.neighbors(node):
            new_cost = cost + weight
            if new_cost < best_cost.get(neighbor, float("inf")):
                best_cost[neighbor] = new_cost
                heapq.heappush(frontier, (new_cost, path + [neighbor]))
    return None
