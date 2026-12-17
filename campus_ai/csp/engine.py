"""
engine.py   (Student 2 - CSP Scheduler)

A reusable constraint-satisfaction engine. It knows nothing about rooms or
vivas: it receives variables, domains and constraints, and searches with
backtracking. MRV, DH, LCV and forward checking can each be switched on or off.

Input: domains, constraints, technique switches and preferred values.
Output: a SolveResult with the assignment, counters and ordered steps.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional

Assignment = dict[str, Any]
Domains = dict[str, list[Any]]


@dataclass(frozen=True)
class Constraint:
    """A named rule over some variables. `test` receives their values in scope order."""

    name: str
    scope: tuple[str, ...]
    test: Callable[..., bool]

    def is_satisfied(self, assignment: Assignment) -> bool:
        """Return True if the rule holds, or cannot be checked yet."""
        if any(variable not in assignment for variable in self.scope):
            return True
        return self.test(*(assignment[variable] for variable in self.scope))


@dataclass(frozen=True)
class SolverOptions:
    """Which techniques the solver uses."""

    mrv: bool = True
    degree: bool = True
    lcv: bool = True
    forward_checking: bool = True


@dataclass
class SolveResult:
    """The assignment (None if impossible), the counters and the ordered step log."""

    assignment: Optional[Assignment] = None
    nodes_explored: int = 0
    backtracks: int = 0
    prunings: int = 0
    steps: list[dict[str, Any]] = field(default_factory=list)

    def add(self, other: "SolveResult") -> None:
        """Add another search to this one: keep its assignment and join counters and steps."""
        self.assignment = other.assignment
        self.nodes_explored += other.nodes_explored
        self.backtracks += other.backtracks
        self.prunings += other.prunings
        self.steps += other.steps

    def statistics(self) -> dict[str, int]:
        """Return the three search counters."""
        return {"nodes_explored": self.nodes_explored, "backtracks": self.backtracks,
                "prunings": self.prunings}


class CSPSolver:
    """Backtracking search for one constraint problem."""

    def __init__(self, domains: Domains, constraints: list[Constraint],
                 options: Optional[SolverOptions] = None,
                 preferences: Optional[dict[str, list[Any]]] = None) -> None:
        """
        Prepare a problem.
        Input: variable domains, constraints, technique switches, and optional
        preferred value orders (these come before LCV, for example a user's slot).
        """
        self.domains = domains
        self.options = options or SolverOptions()
        self.preferences = preferences or {}
        self._rules_for = {variable: [c for c in constraints if variable in c.scope]
                           for variable in domains}
        self.result = SolveResult()

    def solve(self) -> SolveResult:
        """Run the search and return its result, counters and step log."""
        start = {variable: list(values) for variable, values in self.domains.items()}
        self.result = SolveResult()
        self.result.assignment = self._backtrack({}, start)
        self._log("solution" if self.result.assignment else "failure", None, None,
                  self.result.assignment or {}, start,
                  "All constraints are satisfied." if self.result.assignment
                  else "No assignment satisfies every constraint.")
        return self.result

    def _backtrack(self, assignment: Assignment, domains: Domains) -> Optional[Assignment]:
        """Assign one more variable, recurse, and undo the choice if it fails."""
        if len(assignment) == len(domains):
            return assignment
        variable = self._select_variable(assignment, domains)
        for value in self._order_values(variable, assignment, domains):
            self.result.nodes_explored += 1
            trial = {**assignment, variable: value}
            broken = self._broken_rule(variable, trial)
            if broken:
                self._log("reject", variable, value, assignment, domains,
                          f"{variable}={value} violates: {broken}")
                continue
            self._log("assign", variable, value, trial, domains, f"Try {variable}={value}")
            reduced = self._propagate(variable, trial, domains)
            solution = self._backtrack(trial, reduced) if reduced else None
            if solution:
                return solution
            self.result.backtracks += 1
            self._log("backtrack", variable, value, assignment, domains,
                      f"Undo {variable}={value}")
        return None

    def _select_variable(self, assignment: Assignment, domains: Domains) -> str:
        """Choose the next variable using MRV, then DH, then the given order."""

        def rank(variable: str) -> tuple[int, int]:
            """Return the sort key; smaller is chosen first."""
            size = len(domains[variable]) if self.options.mrv else 0
            degree = (-len(self._open_neighbors(variable, assignment))
                      if self.options.degree else 0)
            return size, degree

        return min((v for v in domains if v not in assignment), key=rank)

    def _order_values(self, variable: str, assignment: Assignment,
                      domains: Domains) -> list[Any]:
        """Order values by user preference first and then by LCV."""
        preferred = self.preferences.get(variable, [])

        def rank(value: Any) -> tuple[int, int]:
            """Return the sort key; smaller is tried first."""
            position = preferred.index(value) if value in preferred else len(preferred)
            removed = (self._count_removed({**assignment, variable: value}, variable, domains)
                       if self.options.lcv else 0)
            return position, removed

        return sorted(domains[variable], key=rank)

    def _open_neighbors(self, variable: str, assignment: Assignment) -> list[str]:
        """Return the unassigned variables that share a constraint with this one."""
        linked = {other for rule in self._rules_for[variable] for other in rule.scope}
        return [other for other in self.domains
                if other in linked and other != variable and other not in assignment]

    def _broken_rule(self, variable: str, assignment: Assignment) -> Optional[str]:
        """Return the name of the first violated rule, or None."""
        return next((rule.name for rule in self._rules_for[variable]
                     if not rule.is_satisfied(assignment)), None)

    def _count_removed(self, trial: Assignment, variable: str, domains: Domains) -> int:
        """Count the neighbour values that this choice would rule out (used by LCV)."""
        return sum(1 for other in self._open_neighbors(variable, trial)
                   for value in domains[other]
                   if self._broken_rule(other, {**trial, other: value}))

    def _propagate(self, variable: str, trial: Assignment,
                   domains: Domains) -> Optional[Domains]:
        """
        Fix the chosen value and, with forward checking, prune the neighbours.
        Output: new domains, or None if some neighbour has no value left.
        """
        reduced = {name: list(values) for name, values in domains.items()}
        reduced[variable] = [trial[variable]]
        if not self.options.forward_checking:
            return reduced
        for other in self._open_neighbors(variable, trial):
            kept = [value for value in reduced[other]
                    if not self._broken_rule(other, {**trial, other: value})]
            removed = [value for value in reduced[other] if value not in kept]
            reduced[other] = kept
            if removed:
                self.result.prunings += len(removed)
                self._log("prune", other, removed, trial, reduced,
                          f"Remove {removed} from {other}")
            if not kept:
                return None
        return reduced

    def _log(self, action: str, variable: Optional[str], value: Any,
             assignment: Assignment, domains: Domains, detail: str) -> None:
        """Add one step, with a snapshot of the state, to the replay log."""
        self.result.steps.append({
            "action": action, "variable": variable, "value": value, "detail": detail,
            "assignment": dict(assignment),
            "domains": {name: list(values) for name, values in domains.items()}})
