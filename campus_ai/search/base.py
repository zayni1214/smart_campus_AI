"""
base.py   (Student 1 - Search and Navigation)

Parts shared by all nine algorithms: the error types and a decorator that
validates the nodes, times the run and builds the standard search object.
An algorithm therefore only contains its own search idea.

Input: a path-finding function; the finished algorithm takes a map and two nodes.
Output: the standard search object, or a SearchError.
"""
from __future__ import annotations

import functools
import time
from typing import Any, Callable, Optional

from campus_ai.schemas import SEARCH_OUTPUT_TEMPLATE, build_from_template
from campus_ai.search.graph import CampusGraph

Path = Optional[list[str]]
PathFinder = Callable[..., Path]
SearchFunction = Callable[..., dict[str, Any]]


class SearchError(ValueError):
    """Base class for route-finding failures (rejection stage D)."""


class InvalidNodeError(SearchError):
    """The source or destination is not on the campus map."""


class NoRouteError(SearchError):
    """The algorithm finished without finding a route."""


def search_algorithm(name: str) -> Callable[[PathFinder], SearchFunction]:
    """
    Turn a path finder into a complete algorithm.
    Input: the display name. The decorated function receives
    (graph, source, goal, expanded) and appends every node it visits to `expanded`.
    Output: a function (graph, source, goal) that returns the standard search object
    plus nodes_expanded, execution_time_ms and exploration_order.
    """

    def decorate(find_path: PathFinder) -> SearchFunction:
        """Wrap one path finder."""

        @functools.wraps(find_path)
        def run(graph: CampusGraph, source: str, goal: str, **options: Any) -> dict[str, Any]:
            """Validate both nodes, time the search and package its result."""
            for node in (source, goal):
                if node not in graph:
                    raise InvalidNodeError(f"'{node}' is not a known campus location.")
            expanded: list[str] = []
            started = time.perf_counter()
            path = find_path(graph, source, goal, expanded, **options)
            elapsed_ms = (time.perf_counter() - started) * 1000
            if path is None:
                raise NoRouteError(f"{name} found no valid route from {source} to {goal}.")
            result = build_from_template(
                SEARCH_OUTPUT_TEMPLATE, algorithm_used=name, path=path,
                cost=graph.path_cost(path), steps=len(path) - 1)
            result.update(nodes_expanded=len(expanded),
                          execution_time_ms=round(elapsed_ms, 4),
                          exploration_order=expanded)
            return result

        return run

    return decorate


def rebuild_path(parents: dict[str, Optional[str]], node: Optional[str]) -> list[str]:
    """Follow parent links back from a node; return the path from the root to that node."""
    path: list[str] = []
    while node is not None:
        path.append(node)
        node = parents[node]
    return path[::-1]
