"""
fol.py   (Student 2 - Logic / Knowledge Base)

The building blocks of First-Order Logic: variables, atoms, Horn rules,
parsing and unification. Example atom: UsesLab(DrKhan, Lab1).

Input: predicate text, or atoms and variable bindings.
Output: parsed atoms, substituted atoms, or bindings (None if there is no match).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional, Union


@dataclass(frozen=True)
class Var:
    """A logic variable such as x. Constants are plain strings such as 'Ali'."""

    name: str

    def __str__(self) -> str:
        """Return the variable name."""
        return self.name


Term = Union[str, Var]
Bindings = dict[Var, Term]

_ATOM_PATTERN = re.compile(r"\s*([A-Za-z_]\w*)\s*\(([^()]*)\)\s*")
_VARIABLE_PATTERN = re.compile(r"[a-z]\d*")


@dataclass(frozen=True)
class Atom:
    """A predicate applied to terms, for example Teaches(DrKhan, AI)."""

    predicate: str
    args: tuple[Term, ...]

    def __str__(self) -> str:
        """Return the atom in normal notation."""
        return f"{self.predicate}({', '.join(str(arg) for arg in self.args)})"


@dataclass(frozen=True)
class Rule:
    """A Horn rule: if every premise is true, the conclusion is true."""

    name: str
    premises: tuple[Atom, ...]
    conclusion: Atom

    def __str__(self) -> str:
        """Return the rule in the handout notation."""
        return f"{' AND '.join(str(p) for p in self.premises)} => {self.conclusion}"


def parse_atom(text: str) -> Atom:
    """
    Parse text such as 'UsesLab(DrKhan, Lab1)'.
    A single lower-case letter (optionally followed by digits) is a variable.
    Raises ValueError if the text is not one well-formed predicate.
    """
    match = _ATOM_PATTERN.fullmatch(text)
    args = [part.strip() for part in match.group(2).split(",")] if match else []
    if not match or not all(args):
        raise ValueError("Query must look like Predicate(arg1, arg2), "
                         "for example UsesLab(DrKhan, Lab1).")
    terms = tuple(Var(arg) if _VARIABLE_PATTERN.fullmatch(arg) else arg for arg in args)
    return Atom(match.group(1), terms)


def atom_to_dict(atom: Atom) -> dict[str, Any]:
    """Return a JSON-friendly form of an atom that contains only constants."""
    return {"predicate": atom.predicate, "args": [str(arg) for arg in atom.args]}


def atom_from_dict(data: dict[str, Any]) -> Atom:
    """
    Rebuild an atom made by atom_to_dict.
    The text is never parsed again, so every argument stays a constant. A user
    called 'x' can therefore never turn into a variable.
    """
    return Atom(data["predicate"], tuple(data["args"]))


def resolve(term: Term, bindings: Bindings) -> Term:
    """Follow variable bindings until a constant or an unbound variable is reached."""
    while isinstance(term, Var) and term in bindings:
        term = bindings[term]
    return term


def substitute(atom: Atom, bindings: Bindings) -> Atom:
    """Return a copy of the atom with all known variables replaced."""
    return Atom(atom.predicate, tuple(resolve(arg, bindings) for arg in atom.args))


def unify(first: Atom, second: Atom, bindings: Optional[Bindings] = None) -> Optional[Bindings]:
    """
    Find bindings that make two atoms identical.
    Input: two atoms and optional existing bindings (never modified).
    Output: the extended bindings, or None if the atoms cannot match. Terms have
    no functions, so an occurs check is not needed.
    """
    if first.predicate != second.predicate or len(first.args) != len(second.args):
        return None
    result = dict(bindings or {})
    for left, right in zip(first.args, second.args):
        left, right = resolve(left, result), resolve(right, result)
        if left == right:
            continue
        if isinstance(left, Var):
            result[left] = right
        elif isinstance(right, Var):
            result[right] = left
        else:
            return None
    return result
