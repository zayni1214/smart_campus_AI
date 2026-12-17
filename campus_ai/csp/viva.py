"""
viva.py   (Student 2 - CSP Scheduler)

Problem A: give groups G1 to G6 a viva slot under the diagram's constraints.
Confirmed groups keep their slots, so later requests can never break them.

Input: technique switches and any slots that are already fixed.
Output: a SolveResult that contains the group timetable.
"""
from __future__ import annotations

import operator
from typing import Any, Optional

from campus_ai.csp.bookings import load_csp_config
from campus_ai.csp.engine import Constraint, CSPSolver, SolveResult, SolverOptions

_TESTS = {"not_equal": (operator.ne, "!="), "less_than": (operator.lt, "<")}


def viva_constraints() -> list[Constraint]:
    """Build the nine constraints listed in data/csp_config.json."""
    constraints = []
    for item in load_csp_config()["viva_problem"]["constraints"]:
        test, sign = _TESTS[item["type"]]
        name = f"{item['a']} {sign} {item['b']} ({item['label']})"
        constraints.append(Constraint(name, (item["a"], item["b"]), test))
    return constraints


def group_domains(fixed: Optional[dict[str, int]] = None) -> dict[str, list[Any]]:
    """Return each group's possible slots; a fixed group has only its own slot."""
    csp_config = load_csp_config()
    fixed = fixed or {}
    return {group: [fixed[group]] if group in fixed else list(csp_config["slots"])
            for group in csp_config["viva_problem"]["groups"]}


def solve_groups(options: Optional[SolverOptions] = None,
                 fixed: Optional[dict[str, int]] = None) -> SolveResult:
    """
    Solve the diagram's timetable (slots only). The scheduler adds rooms to it.
    Input: technique switches and slots that are already fixed.
    Output: the full search result, including the replay log.
    """
    return CSPSolver(group_domains(fixed), viva_constraints(), options).solve()
