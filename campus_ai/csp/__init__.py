"""
CSP Scheduler package   (Student 2)

Input: an approved scheduling job. Output: the standard CSP object.
It must never run before Logic/KB has allowed the request.
"""
from campus_ai.csp.bookings import (DEFAULT_TABLE, BookingTable, destination_for_category,
                                    load_csp_config, reset_bookings, rooms_for_category)
from campus_ai.csp.engine import Constraint, CSPSolver, SolverOptions, SolveResult
from campus_ai.csp.scheduler import priority_order, schedule, slot_preference_order
from campus_ai.csp.viva import solve_groups, viva_constraints

__all__ = ["DEFAULT_TABLE", "BookingTable", "CSPSolver", "Constraint", "SolveResult",
           "SolverOptions", "destination_for_category", "load_csp_config", "priority_order",
           "reset_bookings", "rooms_for_category", "schedule", "slot_preference_order",
           "solve_groups", "viva_constraints"]
