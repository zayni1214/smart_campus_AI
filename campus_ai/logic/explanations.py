"""
explanations.py   (Student 2 - Logic / Knowledge Base)

Turns a proof tree into the two forms the project needs: an ordered list of
proof steps (module output) and one readable sentence (final response).

Input: a proof tree.
Output: an ordered list of steps, or one sentence.
"""
from __future__ import annotations

from campus_ai.logic.chaining import ProofNode
from campus_ai.logic.fol import Atom

# {1} is the second argument; the subject (first argument) is added separately.
_PHRASES = {
    "Teaches": "teaches {1}", "Enrolled": "is enrolled in {1}", "Student": "is a student",
    "Completed": "has completed {1}", "Staff": "is a staff member",
    "Instructor": "is an instructor of {1}", "Eligible": "is eligible for {1}",
    "UsesLab": "is allowed to use {1}", "Member": "is a campus member",
    "InGroup": "is in group {1}", "MayBookGroup": "may book the viva of group {1}",
}


def proof_nodes(proof: ProofNode) -> list[ProofNode]:
    """Return the proof's nodes in reasoning order (reasons before conclusions)."""
    nodes = [node for child in proof.children for node in proof_nodes(child)]
    return [*nodes, proof]


def proof_steps(proof: ProofNode) -> list[str]:
    """
    Return the ordered proof steps.
    Known facts appear as atoms and derived goals as the rule that produced them.
    """
    steps: list[str] = []
    for node in proof_nodes(proof):
        text = str(node.rule) if node.rule else str(node.goal)
        if text not in steps:
            steps.append(text)
    return steps


def _join_phrases(atoms: list[Atom]) -> str:
    """Join statements with 'and', naming the subject again only when it changes."""
    parts: list[str] = []
    subject = None
    for atom in atoms:
        phrase = _PHRASES.get(atom.predicate)
        if phrase is None:
            parts.append(f"{atom} holds")
            subject = None
            continue
        text = phrase.format(*atom.args, *[""] * 2)
        parts.append(text if atom.args[0] == subject else f"{atom.args[0]} {text}")
        subject = atom.args[0]
    return " and ".join(parts)


def proof_sentence(proof: ProofNode) -> str:
    """Return one readable sentence, for example 'DrKhan teaches AI, therefore ...'."""
    nodes = proof_nodes(proof)
    facts = list(dict.fromkeys(node.goal for node in nodes if not node.rule))
    derived = list(dict.fromkeys(node.goal for node in nodes if node.rule))
    sentence = _join_phrases(facts)
    if derived:
        sentence += f", therefore {_join_phrases(derived)}"
    return sentence + "."
