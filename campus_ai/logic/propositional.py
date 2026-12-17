"""
propositional.py   (Student 2 - Logic / Knowledge Base)

Propositional Logic with Horn clauses, used for role authorization and request
validity. Entailment is computed in two independent ways: forward chaining and
a truth-table check. They must always agree.

Input: Horn clauses, true symbols and, for the truth table, a query.
Output: derived symbols with a trace, or the entailment result.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import Iterable, Sequence


@dataclass(frozen=True)
class Clause:
    """A propositional Horn clause, for example SlotValid AND CategoryValid => RequestValid."""

    name: str
    premises: tuple[str, ...]
    conclusion: str

    def __str__(self) -> str:
        """Return the clause in readable notation."""
        return f"{' AND '.join(self.premises)} => {self.conclusion}"

    def holds(self, true_symbols: set[str]) -> bool:
        """Return True if the clause is satisfied when only these symbols are true."""
        return self.conclusion in true_symbols or not true_symbols.issuperset(self.premises)


def pl_forward_chain(clauses: Sequence[Clause],
                     facts: Iterable[str]) -> tuple[set[str], list[str]]:
    """
    Derive every symbol the facts imply.
    Output: (all true symbols, ordered trace of the clauses that fired).
    """
    known = set(facts)
    trace: list[str] = []
    changed = True
    while changed:
        changed = False
        for clause in clauses:
            if clause.conclusion not in known and known.issuperset(clause.premises):
                known.add(clause.conclusion)
                trace.append(f"{clause.name}: {clause}")
                changed = True
    return known, trace


def truth_table_entails(clauses: Sequence[Clause], facts: Iterable[str],
                        query: str) -> tuple[bool, int]:
    """
    Check entailment by testing every model of the knowledge base.
    Facts are true in every model, so only the other symbols are enumerated.
    Output: (entailed, number of models tested).
    """
    fixed = set(facts)
    symbols = {symbol for c in clauses for symbol in (*c.premises, c.conclusion)} | {query}
    free = sorted(symbols - fixed)
    tested = 0
    for values in itertools.product((False, True), repeat=len(free)):
        tested += 1
        model = fixed | {symbol for symbol, value in zip(free, values) if value}
        if query not in model and all(clause.holds(model) for clause in clauses):
            return False, tested  # the KB is true here but the query is false
    return True, tested
