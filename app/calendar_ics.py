"""Generate RFC 5545 .ics calendar reminders for statutory & policy claim deadlines."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app.schemas import DeadlineItem


def _escape_ics(val: str) -> str:
    return (
        val.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def build_deadlines_ics(
    deadlines: list[DeadlineItem],
    *,
    case_id: str,
    policy_number: str | None = None,
) -> str:
    """Build an iCalendar (.ics) file with 1-day-before and on-day alerts. Contains zero worker PII."""
    now_stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ClaimSaathi//Deadline Reminders//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]

    policy_ref = f"Policy {policy_number}" if policy_number else "WC Claim Draft"
    for idx, item in enumerate(deadlines):
        if not item.due_date:
            continue
        try:
            due = date.fromisoformat(item.due_date[:10])
        except ValueError:
            continue

        dtstart = due.strftime("%Y%m%d")
        dtend = (due + timedelta(days=1)).strftime("%Y%m%d")
        summary = _escape_ics(f"ClaimSaathi: {item.label_en}")
        desc = _escape_ics(
            f"{policy_ref} | Source: {item.source} | DRAFT reminder — review with your broker."
        )
        uid = f"claimsaathi-{case_id}-{idx}@claimsaathi.local"

        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{uid}",
                f"DTSTAMP:{now_stamp}",
                f"DTSTART;VALUE=DATE:{dtstart}",
                f"DTEND;VALUE=DATE:{dtend}",
                f"SUMMARY:{summary}",
                f"DESCRIPTION:{desc}",
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:{_escape_ics('Tomorrow: ' + item.label_en)}",
                "TRIGGER:-P1D",
                "END:VALARM",
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:{_escape_ics('Today: ' + item.label_en)}",
                "TRIGGER:PT0S",
                "END:VALARM",
                "END:VEVENT",
            ]
        )

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
