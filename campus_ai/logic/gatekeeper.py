"""
gatekeeper.py   (Student 2 - Logic / Knowledge Base)

The decision that protects CSP. Input: the standard request and its prepared
queries. Output: the standard logic object. The functions here have no priority parameter at all, so
ANN output cannot influence permission.
"""
from __future__ import annotations

from typing import Any, Optional

from campus_ai import config
from campus_ai.logic.fol import atom_from_dict, atom_to_dict
from campus_ai.logic.knowledge_base import KnowledgeBase, load_knowledge_base
from campus_ai.logic.propositional import pl_forward_chain, truth_table_entails
from campus_ai.schemas import LOGIC_OUTPUT_TEMPLATE, build_from_template

_ROLE_SYMBOLS = {"student": "IsStudent", "instructor": "IsInstructor", "staff": "IsStaff"}
_CATEGORY_SYMBOLS = {"AI_Lab_Support": "ForAILab", "Viva": "ForViva",
                     "Access": "ForAccess", "Maintenance": "ForMaintenance"}
_CATEGORY_LABELS = {"AI_Lab_Support": "AI lab support", "Viva": "viva scheduling",
                    "Access": "access services", "Maintenance": "maintenance services"}


def answer_query(query_text: str, kb: Optional[KnowledgeBase] = None) -> dict[str, Any]:
    """
    Answer an Eligibility_Check.
    Output: the standard logic object whose explanation is the list of proof
    steps, plus the sentence, proof tree and trace. `allowed` mirrors `entailed`.
    Raises ValueError if the query is not a valid predicate.
    """
    knowledge = kb or load_knowledge_base()
    answer = knowledge.ask(knowledge.parse_query(query_text))
    output = build_from_template(LOGIC_OUTPUT_TEMPLATE, allowed=answer["entailed"],
                                 entailed=answer["entailed"], explanation=answer["steps"])
    return {**output, **{key: answer[key] for key in
                         ("query", "sentence", "proof_tree", "trace", "missing")}}


def prepare_permission_queries(request: dict[str, Any],
                               kb: Optional[KnowledgeBase] = None) -> dict[str, Any]:
    """
    Prepare every FOL query that a service request needs. Preprocessing calls this.
    Input: the standard request.
    Output: the role query, the service queries (proving one is enough) and, for a
    group viva, the requester's group query and one query for each member. Queries
    are stored as JSON-friendly atoms. A query that cannot be built is None.
    """
    knowledge = kb or load_knowledge_base()
    name, group = request["name"], request["group_id"]
    role_pattern = knowledge.data["role_queries"].get(request["role"])
    patterns = knowledge.data["category_queries"].get(request["category"], [])
    group_patterns = knowledge.data["group_queries"]

    def build(pattern: str, person: str = name) -> dict[str, Any]:
        """Fill one pattern and return it as a JSON-friendly atom."""
        return atom_to_dict(knowledge.fill_pattern(pattern, person, group))

    return {
        "role": build(role_pattern) if role_pattern else None,
        "service": [build(pattern) for pattern in patterns],
        "group": build(group_patterns["requester"]) if group else None,
        "members": [build(group_patterns["member"], member)
                    for member in (knowledge.group_members(group) if group else [])],
    }


def _ask(query: Optional[dict[str, Any]], kb: KnowledgeBase) -> dict[str, Any]:
    """Prove one prepared query; a missing query is never entailed."""
    if query is None:
        return {"query": "", "entailed": False, "steps": [], "proof_tree": None,
                "trace": [], "missing": []}
    return kb.ask(atom_from_dict(query))


def _ask_any(queries: list[dict[str, Any]], kb: KnowledgeBase) -> dict[str, Any]:
    """Return the first successful answer, or the first failed one if none succeeds."""
    answers = [_ask(query, kb) for query in queries] or [_ask(None, kb)]
    return next((answer for answer in answers if answer["entailed"]), answers[0])


def _collect_symbols(request: dict[str, Any], role_verified: bool,
                     has_prerequisite: bool, group_allowed: bool) -> set[str]:
    """Translate a request and its FOL results into true propositional symbols."""
    slot, group = request["preferred_slot"], request["group_id"]
    checks = {
        _ROLE_SYMBOLS.get(request["role"], ""): True,
        _CATEGORY_SYMBOLS.get(request["category"], ""): True,
        "RoleVerified": role_verified,
        "HasPrerequisite": has_prerequisite,
        "GroupAllowed": group_allowed,
        "SlotValid": slot is None or slot in config.SLOTS,
        "CategoryValid": request["category"] in config.CATEGORIES,
        "GroupValid": not group or (group in config.GROUPS and request["category"] == "Viva"),
    }
    return {symbol for symbol, value in checks.items() if symbol and value}


def _rejection_reason(request: dict[str, Any], symbols: set[str], registered: bool,
                      ineligible: list[str]) -> str:
    """Return the first reason that explains why permission was denied."""
    name, role, group = request["name"], request["role"], request["group_id"]
    if "RequestValid" not in symbols:
        return "The requested slot, category or group is not valid."
    if not registered:
        return f"{name} is not registered in the knowledge base."
    if "RoleVerified" not in symbols:
        return f"The role '{role}' could not be verified for {name}."
    if "RoleAuthorized" not in symbols:
        label = _CATEGORY_LABELS[request["category"]]
        return f"The role '{role}' is not authorized to request {label}."
    if "HasPrerequisite" not in symbols:
        return "Prerequisite conditions are not satisfied."
    if ineligible:
        return (f"These members of group {group} have not met the prerequisite: "
                f"{', '.join(ineligible)}.")
    return f"{name} is not a member of group {group}."


def check_permission(request: dict[str, Any], queries: Optional[dict[str, Any]] = None,
                     kb: Optional[KnowledgeBase] = None) -> dict[str, Any]:
    """
    Decide whether a service request may continue to CSP.
    Input: the standard request and the queries prepared by preprocessing. If the
    module is used alone, it prepares the queries itself.
    Steps: FOL proves the role, the prerequisite and, for a group viva, that the
    requester may book for the group and that every member meets the prerequisite.
    PL then combines these results, and a truth table repeats the PL check.
    Output: the standard logic object plus the proof and all PL details.
    """
    knowledge = kb or load_knowledge_base()
    prepared = queries or prepare_permission_queries(request, knowledge)
    name, category, group = request["name"], request["category"], request["group_id"]
    role = _ask(prepared["role"], knowledge)
    service = _ask_any(prepared["service"], knowledge)
    requester = _ask(prepared["group"], knowledge)
    members = {query["args"][0]: _ask(query, knowledge) for query in prepared["members"]}
    ineligible = [member for member, answer in members.items() if not answer["entailed"]]
    group_allowed = not group or (requester["entailed"] and bool(members) and not ineligible)

    facts = _collect_symbols(request, role["entailed"], service["entailed"], group_allowed)
    symbols, pl_trace = pl_forward_chain(knowledge.clauses, facts)
    allowed = "Allowed" in symbols
    table_agrees, models = truth_table_entails(knowledge.clauses, facts, "Allowed")

    if allowed:
        explanation = (f"{name} is allowed to use {_CATEGORY_LABELS[category]} "
                       "according to eligibility rules.")
    else:
        explanation = _rejection_reason(request, symbols, knowledge.is_registered(name),
                                        ineligible)
    # Show the proof of the check that matters most for this decision.
    evidence = service
    if group and service["entailed"]:
        evidence = members[ineligible[0]] if ineligible else requester
    output = build_from_template(LOGIC_OUTPUT_TEMPLATE, allowed=allowed,
                                 entailed=evidence["entailed"], explanation=explanation)
    output.update(
        query=evidence["query"], proof_steps=evidence["steps"],
        proof_tree=evidence["proof_tree"], trace=evidence["trace"],
        missing=evidence["missing"], role_query=role["query"], group_members=list(members),
        propositional={"facts": sorted(facts), "derived": sorted(symbols - facts),
                       "trace": pl_trace, "query": "Allowed",
                       "truth_table_result": table_agrees, "models_checked": models})
    return output
