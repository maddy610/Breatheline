"""Action checklist helpers and Markdown, CSV, and ICS export builders."""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from config import ATTRIBUTION_TEXT, MEDICAL_DISCLAIMER
from services.air_data import AirQualityReport
from services.impact import DEFAULT_ROUND_TRIP_KM, resolve_impact
from services.validators import AdviceCategory, AdviceItem, AdvicePlan, HouseholdProfile


@dataclass(frozen=True)
class ChecklistItem:
    """Flattened checklist item with a stable session-state key."""

    item_id: str
    category: str
    title: str
    detail: str
    time_window: str
    impact_summary: str


def _plan_sections(plan: AdvicePlan) -> tuple[tuple[str, list[AdviceItem]], ...]:
    """Return ordered (category_name, items) pairs from an AdvicePlan."""
    return (
        (AdviceCategory.DAILY_ROUTINE.value, plan.daily_routine),
        (AdviceCategory.INDOOR_AIR.value, plan.indoor_air),
        (AdviceCategory.SUSTAINABLE_ALTERNATIVES.value, plan.sustainable_alternatives),
        (AdviceCategory.COMMUNITY_ACTIONS.value, plan.community_actions),
    )


def build_checklist_items(
    plan: AdvicePlan,
    round_trip_km: float = DEFAULT_ROUND_TRIP_KM,
) -> list[ChecklistItem]:
    """Flatten an AdvicePlan into checklist items with deterministic keys and computed impacts."""
    checklist: list[ChecklistItem] = []
    for cat_idx, (category_name, items) in enumerate(_plan_sections(plan)):
        for item_idx, item in enumerate(items):
            estimate = resolve_impact(item.impact_key, round_trip_km=round_trip_km)
            summary = estimate.summary_text if estimate else "Qualitative only"
            checklist.append(
                ChecklistItem(
                    item_id=f"chk_{cat_idx}_{item_idx}",
                    category=category_name,
                    title=item.title,
                    detail=item.detail,
                    time_window=item.time_window,
                    impact_summary=summary,
                )
            )
    return checklist


def compute_checklist_progress(
    items: Sequence[ChecklistItem],
    checked_map: dict[str, bool],
) -> tuple[int, int, float]:
    """Return (completed_count, total_count, fraction_between_0_and_1)."""
    total = len(items)
    if total == 0:
        return 0, 0, 0.0
    completed = sum(1 for item in items if bool(checked_map.get(item.item_id, False)))
    return completed, total, round(completed / total, 4)


def build_markdown_export(
    profile: HouseholdProfile,
    report: AirQualityReport,
    plan: AdvicePlan,
    round_trip_km: float = DEFAULT_ROUND_TRIP_KM,
) -> str:
    """Render the full BreatheLine plan as a clean Markdown document."""
    source_label = "Manual input" if report.source_mode == "manual" else "Model estimate (CAMS)"
    lines: list[str] = [
        f"# BreatheLine Action Plan — {report.city_label}",
        "",
        f"**Air quality ({source_label}):** CPCB AQI {report.cpcb_aqi} ({report.band.name})",
        (
            f"**Governing pollutant:** {report.governing_pollutant} | "
            f"**Data time:** {report.timestamp}"
        ),
        f"**Household:** {profile.home_type.value}, commute: {profile.commute_mode.value}, "
        f"cooking: {profile.cooking_fuel.value}",
        "",
        f"> {plan.safety_note}",
        "",
        f"## {plan.headline}",
        "",
    ]

    for category_name, items in _plan_sections(plan):
        lines.append(f"### {category_name}")
        for item in items:
            estimate = resolve_impact(item.impact_key, round_trip_km=round_trip_km)
            impact_label = estimate.summary_text if estimate else "Qualitative only"
            lines.append(f"- **{item.title}** ({item.time_window}) — _{impact_label}_")
            lines.append(f"  {item.detail}")
        lines.append("")

    lines.extend(["---", f"*{MEDICAL_DISCLAIMER}*", f"*{ATTRIBUTION_TEXT}*", ""])
    return "\n".join(lines)


def build_csv_export(
    items: Sequence[ChecklistItem],
    checked_map: dict[str, bool],
) -> str:
    """Export the action checklist with completion state to CSV."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["Category", "Action", "Time Window", "Estimated Impact", "Completed", "Details"]
    )
    for item in items:
        done = "Yes" if checked_map.get(item.item_id, False) else "No"
        writer.writerow(
            [item.category, item.title, item.time_window, item.impact_summary, done, item.detail]
        )
    return buffer.getvalue()


def _escape_ics(text: str) -> str:
    """Escape special characters for RFC 5545 iCalendar fields."""
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _build_daily_reminders(
    city_label: str, items: Sequence[ChecklistItem]
) -> list[tuple[str, str, str, str]]:
    """Build daily reminder event tuples for the .ics export."""
    reminders: list[tuple[str, str, str, str]] = [
        (
            "070000",
            "071500",
            f"Check AQI before the school run ({city_label})",
            "Check today's CPCB AQI and decide on N95 masks or indoor play.",
        ),
        (
            "133000",
            "134500",
            "Midday ventilation check (BreatheLine)",
            "Cross-ventilate briefly if haze lifts; close windows before evening rush.",
        ),
        (
            "213000",
            "214500",
            "Prepare bedroom clean-air space (BreatheLine)",
            "Close bedroom windows and run HEPA purifier 30 minutes before sleep.",
        ),
    ]
    if items:
        top = items[0]
        reminders.append(
            (
                "080000",
                "081500",
                f"BreatheLine: {top.title}",
                f"{top.detail} ({top.impact_summary})",
            )
        )
    return reminders


def build_ics_export(city_label: str, items: Sequence[ChecklistItem]) -> str:
    """Generate a daily recurring .ics calendar file with practical air-quality reminders."""
    now_utc = datetime.now(UTC)
    dtstamp = now_utc.strftime("%Y%m%dT%H%M%SZ")
    today = now_utc.strftime("%Y%m%d")
    reminders = _build_daily_reminders(city_label, items)

    lines: list[str] = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//BreatheLine//Air Quality Reminders//EN",
        "CALSCALE:GREGORIAN",
    ]
    for idx, (start_t, end_t, summary, description) in enumerate(reminders):
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:breatheline-reminder-{idx}@breatheline.local",
                f"DTSTAMP:{dtstamp}",
                f"DTSTART:{today}T{start_t}",
                f"DTEND:{today}T{end_t}",
                "RRULE:FREQ=DAILY",
                f"SUMMARY:{_escape_ics(summary)}",
                f"DESCRIPTION:{_escape_ics(description)}",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
