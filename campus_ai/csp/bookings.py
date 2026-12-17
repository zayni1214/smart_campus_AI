"""
bookings.py   (Student 2 - CSP Scheduler)

The in-memory booking table plus the CSP configuration loader. Bookings last
while the program runs and can be reset to the seeded state for a demo.

Input: data/csp_config.json and new bookings.
Output: room settings, current bookings and state snapshots.
"""
from __future__ import annotations

import copy
import json
from functools import lru_cache
from typing import Any, Iterable

from campus_ai import config


@lru_cache(maxsize=1)
def load_csp_config() -> dict[str, Any]:
    """Load rooms, category mapping, seeded bookings and the viva constraints."""
    return json.loads(config.CSP_CONFIG_FILE.read_text(encoding="utf-8"))


def rooms_for_category(category: str) -> list[str]:
    """Return the rooms that serve a category; the first one is tried first."""
    return load_csp_config()["category_rooms"][category]


def destination_for_category(category: str) -> str:
    """
    Return the campus node of a category's first room. The ANN needs a distance
    before CSP chooses a room, so the first room is used.
    """
    return load_csp_config()["rooms"][rooms_for_category(category)[0]]["node"]


def _user_key(name: str) -> str:
    """Return a comparison key so 'ali' and 'Ali ' count as the same user."""
    return "".join(char for char in name.casefold() if char.isalnum())


class BookingTable:
    """All room bookings. Group vivas are normal room bookings that also have members."""

    def __init__(self, extra_bookings: Iterable[dict[str, Any]] = ()) -> None:
        """Start from the seeded bookings plus any extra ones (used by demo scenarios)."""
        self._initial = [*load_csp_config()["seed_bookings"], *extra_bookings]
        self.bookings: list[dict[str, Any]] = []
        self.reset()

    @property
    def group_slots(self) -> dict[str, int]:
        """Return the confirmed slot of every group that has a viva booking."""
        return {b["group_id"]: b["slot"] for b in self.bookings if b.get("group_id")}

    def reset(self) -> None:
        """Return to the initial bookings."""
        self.bookings = copy.deepcopy(self._initial)

    def add(self, room: str, slot: int, job: dict[str, Any]) -> None:
        """Record one confirmed booking for a user or for a whole group."""
        group = job.get("group_id", "")
        self.bookings.append({
            "room": room, "slot": slot, "user": f"Group {group}" if group else job["user"],
            "request_id": job.get("request_id"), "group_id": group,
            "members": list(job.get("members", [])) if group else []})

    def remove_group(self, group_id: str) -> None:
        """Remove a group's booking, so that the group can move to another place."""
        self.bookings = [b for b in self.bookings if b.get("group_id") != group_id]

    def count(self, room: str, slot: int) -> int:
        """Return how many bookings (individual or group) a room has in a slot."""
        return sum(1 for b in self.bookings if (b["room"], b["slot"]) == (room, slot))

    def anyone_is_busy(self, people: Iterable[str], slot: int) -> bool:
        """Return True if any of these people has a booking (alone or in a group) in a slot."""
        wanted = {_user_key(person) for person in people}
        return any(b["slot"] == slot
                   and wanted & {_user_key(person) for person in b.get("members") or [b["user"]]}
                   for b in self.bookings)

    def snapshot(self) -> list[dict[str, Any]]:
        """Return an independent copy of the current bookings."""
        return copy.deepcopy(self.bookings)

    def restore(self, bookings: list[dict[str, Any]]) -> None:
        """Return to an earlier snapshot, for example after a later stage fails."""
        self.bookings = copy.deepcopy(bookings)


DEFAULT_TABLE = BookingTable()


def reset_bookings() -> None:
    """Reset the shared booking table to its seeded state."""
    DEFAULT_TABLE.reset()
