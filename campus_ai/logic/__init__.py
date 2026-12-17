"""
Logic / Knowledge Base package   (Student 2)

Input: a query or the standard request. Output: the standard logic object.
It is the gatekeeper before CSP and never receives ANN output.
"""
from campus_ai.logic.gatekeeper import (answer_query, check_permission,
                                        prepare_permission_queries)
from campus_ai.logic.knowledge_base import KnowledgeBase, load_knowledge_base
from campus_ai.logic.propositional import pl_forward_chain, truth_table_entails

__all__ = ["KnowledgeBase", "answer_query", "check_permission", "load_knowledge_base",
           "pl_forward_chain", "prepare_permission_queries", "truth_table_entails"]
