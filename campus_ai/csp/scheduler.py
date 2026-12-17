"""
scheduler.py   (Student 2 - CSP Scheduler)

Problem B: give one request a room and a slot. A group viva combines this with
the diagram's timetable (Problem A). Waiting jobs are ordered by MLP priority.
Input: CSP jobs prepared by preprocessing.
Output: the standard CSP object. Runs only after Logic/KB has said "allowed".
"""
from __future__ import annotations

from typing import Any, Optional

from campus_ai import config
from campus_ai.csp.bookings import (DEFAULT_TABLE, BookingTable, load_csp_config,
                                    rooms_for_category)
from campus_ai.csp.engine import Constraint, CSPSolver, SolveResult, SolverOptions
from campus_ai.csp.viva import group_domains, viva_constraints
from campus_ai.schemas import CSP_OUTPUT_TEMPLATE, build_from_template


def slot_preference_order(slots: list[int], preferred: Optional[int]) -> list[int]:
    """
    Return the order in which slots should be tried.
    The preferred slot comes first, then later slots (nearest first), then
    earlier slots (nearest first). Without a preference, the earliest is first.
    """
    if preferred is None:
        return sorted(slots)
    return sorted(slots, key=lambda slot: (slot < preferred, abs(slot - preferred)))


def _place_constraints(slot_variable: str, people: list[str],
                       table: BookingTable) -> list[Constraint]:
    """Build the rules that link a room and a slot to the existing bookings."""
    rooms = load_csp_config()["rooms"]
    return [
        Constraint("room is available in the slot", ("room", slot_variable),
                   lambda room, slot: slot in rooms[room]["available_slots"]),
        Constraint("room capacity is not exceeded", ("room", slot_variable),
                   lambda room, slot: table.count(room, slot) < rooms[room]["capacity"]),
        Constraint("nobody has another booking in the slot", (slot_variable,),
                   lambda slot: not table.anyone_is_busy(people, slot)),
    ]


def _find_place(job: dict[str, Any], table: BookingTable,
                options: Optional[SolverOptions]) -> SolveResult:
    """
    Let CSP choose a slot and a room together.
    A group viva also includes the diagram's problem: all six groups need valid
    slots, and confirmed groups keep theirs. Slots are tried in preference order,
    so the nearest possible slot wins. The result includes every attempt.
    """
    group = job.get("group_id", "")
    rooms, total = rooms_for_category(job["category"]), SolveResult()
    variable, people = (group, job.get("members", [])) if group else ("slot", [job["user"]])
    domains = group_domains(table.group_slots) if group else {}
    constraints = (viva_constraints() if group else []) + _place_constraints(
        variable, people, table)
    for slot in slot_preference_order(load_csp_config()["slots"], job["preferred_slot"]):
        problem = {**domains, variable: [slot], "room": rooms}
        total.add(CSPSolver(problem, constraints, options, {"room": rooms}).solve())
        if total.assignment:
            break
    return total


def _place_note(job: dict[str, Any], slot: int, room: str) -> str:
    """Explain how the assigned slot and room relate to the preferred ones."""
    preferred, first_room = job["preferred_slot"], rooms_for_category(job["category"])[0]
    if preferred is None:
        note = f"No slot was preferred. Slot {slot} is the earliest feasible slot."
    elif preferred == slot:
        note = f"Preferred slot {preferred} was assigned."
    else:
        note = (f"Preferred slot {preferred} was unavailable. Slot {slot} is the next "
                "feasible conflict-free assignment.")
    if room != first_room:
        note += f" {first_room} was unavailable in slot {slot}, so {room} was assigned."
    return note


def schedule(job: dict[str, Any], table: Optional[BookingTable] = None,
             options: Optional[SolverOptions] = None) -> dict[str, Any]:
    """
    Schedule one approved job and record its booking.
    Input: {category, preferred_slot, user, group_id, members, priority,
    request_id}, an optional booking table and technique switches. Priority does
    not change where one job fits. priority_order uses it to choose who goes first.
    Output: the standard CSP object with statistics and steps. If a group cannot
    move, it keeps its old booking.
    """
    bookings = table if table is not None else DEFAULT_TABLE
    group, saved = job.get("group_id", ""), bookings.snapshot()
    if group:
        bookings.remove_group(group)
    result = _find_place(job, bookings, options)
    extras = {"statistics": result.statistics(), "steps": result.steps}
    if result.assignment is None:
        bookings.restore(saved)
        rooms = " or ".join(rooms_for_category(job["category"]))
        notes = (f"No conflict-free viva place exists for group {group} in {rooms}." if group
                 else f"No feasible slot is available in {rooms} for {job['user']}.")
        return {**build_from_template(CSP_OUTPUT_TEMPLATE, decision="rejected", notes=notes),
                **extras}
    slot, room = result.assignment[group or "slot"], result.assignment["room"]
    bookings.add(room, slot, job)
    if group:
        extras["timetable"] = {name: value for name, value in result.assignment.items()
                               if name != "room"}
    return {**build_from_template(
        CSP_OUTPUT_TEMPLATE, decision="accepted", assigned_room=room, assigned_slot=slot,
        destination=load_csp_config()["rooms"][room]["node"],
        notes=_place_note(job, slot, room)), **extras}


def priority_order(jobs: list[Optional[dict[str, Any]]]) -> list[int]:
    """
    Choose the order in which waiting jobs are scheduled.
    Input: the jobs in arrival order. None means there is nothing to schedule.
    Output: the positions of the real jobs: highest MLP priority first, and arrival
    order for ties. A job without a priority counts as normal. Priority only
    changes the order: it never grants permission or moves a confirmed booking.
    """
    ranks = {index: config.PRIORITY_RANK[job["priority"] or config.DEFAULT_PRIORITY]
             for index, job in enumerate(jobs) if job is not None}
    return sorted(ranks, key=lambda index: -ranks[index])
