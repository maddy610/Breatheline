"""Follow-up adjustment UI with sanitization and a 5-refinement session cap."""

from __future__ import annotations

import streamlit as st

from config import MAX_FREE_TEXT_LENGTH, MAX_REFINEMENTS
from services.air_data import AirQualityReport
from services.gemini_client import generate_advice_plan
from services.validators import HouseholdProfile, sanitize_input


def render_followup_assistant(profile: HouseholdProfile, report: AirQualityReport) -> None:
    """Render the sanitized follow-up adjustment input with a hard 5-refinement session cap.

    Args:
        profile: Active validated ``HouseholdProfile``.
        report: Active ``AirQualityReport``.
    """
    st.header("Adjust your plan")
    used = int(st.session_state["refinement_count"])
    remaining = max(0, MAX_REFINEMENTS - used)
    st.caption(
        f"Follow-up adjustments remaining this session: **{remaining} of {MAX_REFINEMENTS}**."
    )
    followup_raw = st.text_input(
        "Ask a follow-up or adjust the plan",
        value="",
        max_chars=MAX_FREE_TEXT_LENGTH,
        disabled=remaining == 0,
        placeholder="e.g. we have a newborn, or we cannot afford a purifier",
        help="Describe a constraint or household change (max 100 chars). Returns an updated plan.",
    )
    if st.button(
        "Apply adjustment",
        disabled=remaining == 0,
        help="Regenerate your structured plan with this adjustment.",
    ):
        try:
            clean_note = sanitize_input(
                followup_raw, max_length=MAX_FREE_TEXT_LENGTH, allow_empty=False
            )
        except ValueError as exc:
            st.error(str(exc))
            return

        with st.spinner("Updating your plan..."):
            updated = generate_advice_plan(profile, report, refinement_note=clean_note)
        st.session_state["active_result"] = updated
        st.session_state["refinement_count"] = used + 1
        st.session_state["last_refinement_note"] = clean_note
        st.rerun()
