"""
demo_scenarios.py   (shared integration layer)

The scripted scenarios shared by the CLI demo, scripts/demo_all.py and the web
buttons. They contain inputs only: every result is computed by the real engine.

Input: a scenario ID and optional pipeline settings.
Output: a complete result from process_request.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Optional

from campus_ai import config
from campus_ai.csp import BookingTable, rooms_for_category
from campus_ai.pipeline import PipelineOptions, process_batch, process_request

_ALI = {"name": "Ali", "role": "student"}
_ALI_LAB = {**_ALI, "category": "AI_Lab_Support", "current_location": "Hostel",
            "preferred_slot": 2}
_ALI_URGENT = {**_ALI_LAB, "severity": 8, "time_sensitivity": 9, "crowd_level": 5}

SCENARIOS: list[dict[str, Any]] = [
    {"id": "full_service", "title": "Ali: full service", "request_id": "REQ403",
     "summary": "Accepted. Uses ANN, Logic/KB, CSP and Search (also REQ205).",
     "fields": {**_ALI_URGENT, "request_type": config.FULL_SERVICE, "eligibility_claim": True,
                "description_note": "Need urgent help before practical evaluation."}},
    {"id": "eligibility", "title": "DrKhan: can I use Lab1?", "request_id": "REQ402",
     "summary": "Answered. The Logic/KB proves the query (also REQ202).",
     "fields": {"name": "DrKhan", "role": "instructor", "request_type": config.ELIGIBILITY,
                "query": "UsesLab(DrKhan, Lab1)"}},
    {"id": "navigation", "title": "Ali: Hostel to AI_Lab", "request_id": "REQ401",
     "summary": "Completed. Uses Search only (also REQ201).",
     "fields": {**_ALI, "request_type": config.NAVIGATION, "current_location": "Hostel",
                "destination": "AI_Lab"}},
    {"id": "logic_rejection", "title": "Sara: AI lab support", "request_id": "REQ301",
     "summary": "Rejected by Logic/KB (stage B): the prerequisite is missing.",
     "fields": {"name": "Sara", "role": "student", "request_type": config.BOOKING,
                "category": "AI_Lab_Support", "preferred_slot": 1}},
    {"id": "csp_rejection", "title": "DrKhan: fully booked room", "request_id": "REQ302",
     "summary": "Rejected by CSP (stage C): every slot is taken in this demo.",
     "fill_room_for": "Access",
     "fields": {"name": "DrKhan", "role": "instructor", "request_type": config.BOOKING,
                "category": "Access", "preferred_slot": 1}},
    {"id": "input_rejection", "title": "Ali: unknown location", "request_id": "REQ303",
     "summary": "Rejected in preprocessing (stage A): the location does not exist.",
     "fields": {**_ALI, "request_type": config.NAVIGATION, "current_location": "Moon_Base",
                "destination": "AI_Lab"}},
    {"id": "booking", "title": "Ali: book the AI lab", "request_id": "REQ203",
     "summary": "Accepted. Uses Logic/KB and CSP, without a route.",
     "fields": {**_ALI_LAB, "request_type": config.BOOKING}},
    {"id": "urgent", "title": "Ali: urgent lab issue", "request_id": "REQ204",
     "summary": "Accepted. Uses ANN, Logic/KB and CSP, without a route.",
     "fields": {**_ALI_URGENT, "request_type": config.URGENT}},
    {"id": "group_viva", "title": "Group G4: schedule viva", "request_id": "REQ206",
     "summary": "Accepted. Ali is a member of G4, and CSP finds a slot and a room.",
     "fields": {**_ALI, "request_type": config.BOOKING, "category": "Viva",
                "preferred_slot": 3, "group_id": "G4"}},
    {"id": "group_rejection", "title": "Ali: book for another group", "request_id": "REQ305",
     "summary": "Rejected by Logic/KB (stage B): Ali is not a member of G6.",
     "fields": {**_ALI, "request_type": config.BOOKING, "category": "Viva",
                "preferred_slot": 3, "group_id": "G6"}},
    {"id": "second_viva_room", "title": "Group G4: second viva room", "request_id": "REQ207",
     "summary": "Accepted. Seminar_Room is already booked, so G4 gets Exam_Hall and a route.",
     "extra_bookings": [{"room": "Seminar_Room", "slot": 3, "user": "Earlier viva"}],
     "fields": {**_ALI, "request_type": config.BOOKING, "category": "Viva",
                "preferred_slot": 3, "group_id": "G4", "current_location": "Library",
                "route_guidance": True}},
]

# DrKhan arrives first, but Ali is more urgent. Both want AI_Lab in slot 3.
PRIORITY_DEMO: list[dict[str, Any]] = [
    {**_ALI_URGENT, "name": "DrKhan", "role": "instructor", "request_type": config.URGENT,
     "preferred_slot": 3, "severity": 1, "time_sensitivity": 1, "crowd_level": 1},
    {**_ALI_URGENT, "request_type": config.URGENT, "preferred_slot": 3, "severity": 10,
     "time_sensitivity": 10},
]


def scenario_by_id(scenario_id: str) -> dict[str, Any]:
    """Return one scenario; raises ValueError if the ID is unknown."""
    for scenario in SCENARIOS:
        if scenario["id"] == scenario_id:
            return scenario
    raise ValueError("Scenario must be one of: " + ", ".join(s["id"] for s in SCENARIOS))


def run_scenario(scenario_id: str,
                 options: Optional[PipelineOptions] = None) -> dict[str, Any]:
    """
    Run one scenario on a fresh, separate booking table.
    This keeps the result repeatable and leaves the user's real bookings alone.
    """
    scenario = scenario_by_id(scenario_id)
    extra = list(scenario.get("extra_bookings", []))
    if "fill_room_for" in scenario:
        extra += [{"room": room, "slot": slot, "user": f"Earlier booking {slot}"}
                  for room in rooms_for_category(scenario["fill_room_for"])
                  for slot in config.SLOTS]
    return process_request(scenario["fields"],
                           replace(options or PipelineOptions(), bookings=BookingTable(extra),
                                   request_id=scenario["request_id"]))


def run_priority_demo(options: Optional[PipelineOptions] = None) -> list[dict[str, Any]]:
    """
    Run the waiting-list demo on fresh, separate bookings.
    Output: the results of process_batch, in arrival order.
    """
    return process_batch(PRIORITY_DEMO,
                         replace(options or PipelineOptions(), bookings=BookingTable()))
