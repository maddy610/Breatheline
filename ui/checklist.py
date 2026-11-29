"""Action checklist with stable session keys and Markdown/CSV/ICS export buttons."""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from services.air_data import AirQualityReport
from services.gemini_client import PlanGenerationResult
from services.planner import (
    ChecklistItem,
    build_checklist_items,
    build_csv_export,
    build_ics_export,
    build_markdown_export,
    compute_checklist_progress,
)
from services.validators import HouseholdProfile


@dataclass(frozen=True)
class PlanViewContext:
    """Bundled active plan context passed to checklist and export renderers."""

    profile: HouseholdProfile
    report: AirQualityReport
    result: PlanGenerationResult
    round_trip_km: float


def _render_export_buttons(
    ctx: PlanViewContext,
    items: list[ChecklistItem],
    checked_map: dict[str, bool],
) -> None:
    """Render Markdown, CSV, and ICS download buttons."""
    st.subheader("Export your plan")
    col_md, col_csv, col_ics = st.columns(3)
    col_md.download_button(
        label="Download Markdown plan (.md)",
        data=build_markdown_export(
            ctx.profile, ctx.report, ctx.result.plan, round_trip_km=ctx.round_trip_km
        ),
        file_name="breatheline_plan.md",
        mime="text/markdown",
        use_container_width=True,
        help="Save the complete four-tab plan and impact estimates as Markdown.",
    )
    col_csv.download_button(
        label="Download checklist (.csv)",
        data=build_csv_export(items, checked_map),
        file_name="breatheline_checklist.csv",
        mime="text/csv",
        use_container_width=True,
        help="Export your checklist and completion status for spreadsheets.",
    )
    col_ics.download_button(
        label="Download daily reminders (.ics)",
        data=build_ics_export(ctx.report.city_label, items),
        file_name="breatheline_reminders.ics",
        mime="text/calendar",
        use_container_width=True,
        help="Import daily air-quality reminders into your calendar app.",
    )


def render_checklist_and_exports(ctx: PlanViewContext) -> None:
    """Render stable action checklist (zero API calls on click) and MD/CSV/ICS exports.

    Args:
        ctx: Bundled ``PlanViewContext`` for the active household plan.
    """
    st.header("Action checklist & exports")
    items = build_checklist_items(ctx.result.plan, round_trip_km=ctx.round_trip_km)
    checked_map = {item.item_id: bool(st.session_state.get(item.item_id, False)) for item in items}

    done, total, fraction = compute_checklist_progress(items, checked_map)
    st.progress(fraction, text=f"{done} of {total} actions completed ({int(fraction * 100)}%)")

    for item in items:
        checked_map[item.item_id] = st.checkbox(
            f"[{item.category}] {item.title} — {item.impact_summary}",
            key=item.item_id,
            help=f"Suggested window: {item.time_window}. Checking items never calls the API.",
        )

    _render_export_buttons(ctx, items, checked_map)
