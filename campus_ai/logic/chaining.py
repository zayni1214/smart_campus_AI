"""
chaining.py   (Student 2 - Logic / Knowledge Base)

The two FOL inference methods. Forward chaining derives everything the facts
imply. Backward chaining starts from a question and looks for a proof.
Both return an ordered trace so every answer can be explained.

Input: ground facts, Horn rules and, for backward chaining, a goal.
Output: derived facts with their steps, or a proof tree with its trace.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Iterator, Optional, Sequence

from campus_ai.logic.fol import Atom, Bindings, Rule, Var, resolve, substitute, unify


@dataclass
class ProofNode:
    """One proved goal: a known fact (rule is None) or the result of a rule."""

    goal: Atom
    rule: Optional[Rule] = None
    children: list["ProofNode"] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Return a JSON-friendly tree for the API and the proof-tree view."""
        return {"goal": str(self.goal), "kind": "derived" if self.rule else "fact",
                "rule": self.rule.name if self.rule else None,
                "rule_text": str(self.rule) if self.rule else None,
                "children": [child.to_dict() for child in self.children]}


def _match_all(premises: Sequence[Atom], known: Sequence[Atom],
               bindings: Bindings) -> Iterator[Bindings]:
    """Yield every set of bindings that makes all premises match known facts."""
    if not premises:
        yield bindings
        return
    for fact in known:
        extended = unify(premises[0], fact, bindings)
        if extended is not None:
            yield from _match_all(premises[1:], known, extended)


def forward_chain(facts: Sequence[Atom], rules: Sequence[Rule]) -> tuple[list[Atom], list[dict]]:
    """
    Apply all rules until nothing new appears.
    Input: ground facts and Horn rules.
    Output: (all known facts in order, ordered derivation steps).
    """
    known = list(facts)
    steps: list[dict] = []
    changed = True
    while changed:
        changed = False
        for rule in rules:
            for bindings in list(_match_all(rule.premises, known, {})):
                conclusion = substitute(rule.conclusion, bindings)
                if conclusion in known:
                    continue
                known.append(conclusion)
                steps.append({"rule": rule.name, "rule_text": str(rule),
                              "premises": [str(substitute(p, bindings)) for p in rule.premises],
                              "conclusion": str(conclusion)})
                changed = True
    return known, steps


class BackwardChainer:
    """Proves one goal by working backwards from it, recording every attempt."""

    def __init__(self, facts: Sequence[Atom], rules: Sequence[Rule]) -> None:
        """Store the knowledge base and prepare an empty trace."""
        self.facts = facts
        self.rules = rules
        self.trace: list[str] = []
        self.missing: list[Atom] = []
        self._fresh = itertools.count(1)

    def prove(self, goal: Atom) -> Optional[ProofNode]:
        """Return the first complete proof of the goal, or None if there is none."""
        for bindings, proof in self._prove_goal(goal, {}, ()):
            return _apply_bindings(proof, bindings)
        return None

    def _prove_goal(self, goal: Atom, bindings: Bindings,
                    ancestors: tuple[Atom, ...]) -> Iterator[tuple[Bindings, ProofNode]]:
        """Yield every way to prove one goal, first from facts and then from rules."""
        current = substitute(goal, bindings)
        if any(_same_shape(current, ancestor) for ancestor in ancestors):
            return  # this goal is already being proved, so it would loop forever
        self.trace.append(f"Goal: {current}")
        supported = False
        for fact in self.facts:
            extended = unify(current, fact, bindings)
            if extended is not None:
                supported = True
                self.trace.append(f"Matched fact: {fact}")
                yield extended, ProofNode(current)
        for rule in self.rules:
            fresh = self._rename(rule)
            extended = unify(fresh.conclusion, current, bindings)
            if extended is None:
                continue
            supported = True
            self.trace.append(f"Try {rule.name}: {rule}")
            for final, children in self._prove_all(fresh.premises, extended,
                                                   ancestors + (current,)):
                self.trace.append(f"Proved by {rule.name}: {substitute(current, final)}")
                yield final, ProofNode(current, rule, children)
        if not supported:
            self.trace.append(f"Failed: no fact or rule supports {current}")
            self.missing.append(current)

    def _prove_all(self, goals: Sequence[Atom], bindings: Bindings,
                   ancestors: tuple[Atom, ...]) -> Iterator[tuple[Bindings, list[ProofNode]]]:
        """Yield every way to prove all goals together with consistent bindings."""
        if not goals:
            yield bindings, []
            return
        for extended, first in self._prove_goal(goals[0], bindings, ancestors):
            for final, rest in self._prove_all(goals[1:], extended, ancestors):
                yield final, [first, *rest]

    def _rename(self, rule: Rule) -> Rule:
        """Give a rule fresh variable names so two uses of it cannot interfere."""
        suffix = next(self._fresh)
        names = {arg: Var(f"{arg}#{suffix}")
                 for atom in (*rule.premises, rule.conclusion)
                 for arg in atom.args if isinstance(arg, Var)}
        return Rule(rule.name, tuple(substitute(p, names) for p in rule.premises),
                    substitute(rule.conclusion, names))


def _same_shape(first: Atom, second: Atom) -> bool:
    """Return True if two goals are identical apart from their variable names."""
    if first.predicate != second.predicate or len(first.args) != len(second.args):
        return False
    renamed: dict[Var, Var] = {}
    for left, right in zip(first.args, second.args):
        if isinstance(left, Var) and isinstance(right, Var):
            if renamed.setdefault(left, right) != right:
                return False
        elif left != right:
            return False
    return len(set(renamed.values())) == len(renamed)


def _apply_bindings(node: ProofNode, bindings: Bindings) -> ProofNode:
    """Return the proof tree with every variable replaced by its final value."""
    goal = Atom(node.goal.predicate, tuple(resolve(arg, bindings) for arg in node.goal.args))
    return ProofNode(goal, node.rule, [_apply_bindings(c, bindings) for c in node.children])
