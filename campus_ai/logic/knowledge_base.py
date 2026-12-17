"""
knowledge_base.py   (Student 2 - Logic / Knowledge Base)

Loads data/knowledge_base.json and answers entailment questions. New facts and
rules can be added to the JSON file without changing any code.

Input: the JSON data and a query.
Output: the forward-chaining result, or an answer with its proof.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any

from campus_ai import config
from campus_ai.logic.chaining import BackwardChainer, forward_chain
from campus_ai.logic.explanations import proof_sentence, proof_steps
from campus_ai.logic.fol import Atom, Rule, Var, parse_atom
from campus_ai.logic.propositional import Clause


def _match_key(text: str) -> str:
    """Reduce a name to letters and digits so 'Dr. Khan' matches 'DrKhan'."""
    return re.sub(r"[\W_]", "", text).lower()


class KnowledgeBase:
    """The facts, the rules and the questions that can be asked about them."""

    def __init__(self, data: dict[str, Any]) -> None:
        """Parse the JSON data into facts, FOL rules and propositional clauses."""
        self.data = data
        self.facts = [parse_atom(fact["atom"]) for fact in data["facts"]]
        self.rules = [Rule(rule["name"], tuple(parse_atom(p) for p in rule["if"]),
                           parse_atom(rule["then"])) for rule in data["rules"]]
        self.clauses = [Clause(rule["name"], tuple(rule["if"]), rule["then"])
                        for rule in data["propositional_rules"]]
        atoms = [*self.facts, *(a for r in self.rules for a in (*r.premises, r.conclusion))]
        self._constants = {_match_key(arg): arg for atom in atoms for arg in atom.args
                           if isinstance(arg, str)}
        self._predicates = {_match_key(atom.predicate): atom.predicate for atom in atoms}
        self.people = {fact.args[0] for fact in self.facts}
        # People who appear only in synthetic facts (Ali and Hina also have other facts).
        self.synthetic_people = self.people - {
            fact.args[0] for fact, raw in zip(self.facts, data["facts"])
            if raw["source"] != "synthetic"}

    def canonical_constant(self, text: str) -> str:
        """Return the KB spelling of a name, or the name without spaces if it is unknown."""
        return self._constants.get(_match_key(text), "".join(text.split()))

    def is_registered(self, name: str) -> bool:
        """Return True if the knowledge base has at least one fact about this person."""
        return self.canonical_constant(name) in self.people

    def parse_query(self, text: str) -> Atom:
        """Parse a query and correct its predicate and constant spelling."""
        atom = parse_atom(text)
        predicate = self._predicates.get(_match_key(atom.predicate), atom.predicate)
        # "g4" looks like a variable, but it is a known constant (group G4).
        args = tuple(arg if isinstance(arg, Var) and _match_key(arg.name) not in self._constants
                     else self.canonical_constant(str(arg)) for arg in atom.args)
        return Atom(predicate, args)

    def group_members(self, group_id: str) -> list[str]:
        """Return the members of a viva group, in the order they are listed."""
        return [fact.args[0] for fact in self.facts
                if fact.predicate == "InGroup" and fact.args[1] == group_id]

    def fill_pattern(self, pattern: str, name: str, group_id: str = "") -> Atom:
        """
        Build a query about one person from a pattern such as UsesLab({name}, Lab1)
        or MayBookGroup({name}, {group}).
        The name is inserted after parsing, so a user called 'x' stays a constant
        and can never act as a variable that matches somebody else.
        """
        template = parse_atom(pattern.replace("{name}", "NAME").replace("{group}", "GROUP"))
        values = {"NAME": self.canonical_constant(name), "GROUP": group_id}
        return Atom(template.predicate, tuple(values.get(arg, arg) for arg in template.args))

    def closure(self) -> dict[str, Any]:
        """
        Run forward chaining; return all known facts and the ordered derivation.
        Each step is marked if it is about a synthetic person.
        """
        known, steps = forward_chain(self.facts, self.rules)
        for step in steps:
            person = parse_atom(step["conclusion"]).args[0]
            step["synthetic"] = person in self.synthetic_people
        return {"known": [str(atom) for atom in known], "steps": steps}

    def ask(self, query: Atom) -> dict[str, Any]:
        """
        Prove one query with backward chaining.
        Output: entailed, ordered proof steps, a sentence, the proof tree, the
        search trace and any missing facts.
        """
        chainer = BackwardChainer(self.facts, self.rules)
        proof = chainer.prove(query)
        result = {"query": str(query), "entailed": proof is not None,
                  "trace": chainer.trace, "missing": [], "proof_tree": None}
        if proof:
            result.update(steps=proof_steps(proof), sentence=proof_sentence(proof),
                          proof_tree=proof.to_dict())
        else:
            text = f"{query} cannot be derived from the knowledge base."
            result.update(steps=[text], sentence=text,
                          missing=list(dict.fromkeys(str(atom) for atom in chainer.missing)))
        return result


@lru_cache(maxsize=1)
def load_knowledge_base() -> KnowledgeBase:
    """Load the project knowledge base once and reuse it."""
    return KnowledgeBase(json.loads(config.KNOWLEDGE_BASE_FILE.read_text(encoding="utf-8")))
