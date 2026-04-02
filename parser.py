"""
Parses daily notes from a text file into structured timesheet entries.

Supported formats:
    01.04.2026 (Wednesday)
    - PROJ-101 (Some description)
    * PROJ-202 (Another description)
        * fix(PROJ-303): some sub-bullet with inline ticket
    - Personal development goal (course)   <-- ignored, no ticket number
"""

import re
from dataclasses import dataclass
from datetime import datetime


@dataclass
class TimesheetEntry:
    date: str          # M/D/YYYY format for SharePoint
    ticket_key: str    # e.g. PROJ-101
    hours: float


def parse_notes(filepath: str, hours_per_day: float = 8) -> list[TimesheetEntry]:
    """Parse notes file and return a list of TimesheetEntry objects."""
    entries: list[TimesheetEntry] = []
    current_date: str | None = None
    day_tickets: list[str] = []

    # Matches date lines like "01.04.2026 (Wednesday)" or just "01.04.2026"
    date_pattern = re.compile(r"^(\d{2})\.(\d{2})\.(\d{4})")
    # Finds ticket keys anywhere in a line (e.g. PROJ-101, TEAM-202)
    ticket_pattern = re.compile(r"([A-Z][A-Z0-9]+-\d+)")

    with open(filepath, "r") as f:
        lines = f.readlines()

    def flush_day():
        nonlocal current_date, day_tickets
        if current_date and day_tickets:
            # Deduplicate while preserving order
            seen = set()
            unique = []
            for t in day_tickets:
                if t not in seen:
                    seen.add(t)
                    unique.append(t)
            hours = round(hours_per_day / len(unique), 2)
            for ticket in unique:
                entries.append(TimesheetEntry(date=current_date, ticket_key=ticket, hours=hours))
        day_tickets = []

    for raw_line in lines:
        if not raw_line.strip():
            continue

        date_match = date_pattern.match(raw_line.strip())
        if date_match:
            flush_day()
            day, month, year = date_match.group(1), date_match.group(2), date_match.group(3)
            # Convert DD.MM.YYYY -> M/D/YYYY for SharePoint
            dt = datetime(int(year), int(month), int(day))
            current_date = f"{dt.month}/{dt.day}/{dt.year}"
            continue

        # Only consider top-level bullets (no leading whitespace before - or *)
        if not re.match(r"^[-*]\s", raw_line.strip()) or re.match(r"^\s+", raw_line):
            continue

        # Find ticket keys in top-level lines only
        ticket_matches = ticket_pattern.findall(raw_line)
        for ticket in ticket_matches:
            day_tickets.append(ticket)

    flush_day()
    return entries
