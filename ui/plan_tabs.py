"""Four-tab tailored action plan UI with fallback banners and Impact Engine badges."""

from __future__ import annotations

import streamlit as st

from services.gemini_client import PlanGenerationResult
from services.impact import resolve_impact
from services.validators import AdviceCategory, AdviceItem
from ui.components import render_impact_details_expander


def _render_advice_card(item: AdviceItem, round_trip_km: float) -> None:
    """Render a single action card with its code-computed impact or 'Qualitative only'."""
    estimate = resolve_impact(item.impact_key, round_trip_km=round_trip_km)
    with st.container(border=True):
        st.markdown(f"**{item.title}**  ·  `{item.time_window}`")
        st.write(item.detail)
        if estimate is not None:
            st.markdown(f":blue[**Estimated impact:** {estimate.summary_text}]")
            render_impact_details_expander(estimate, "Formula, assumptions & source")
        else:
            st.caption("Estimated impact: Qualitative only (no numeric model for this step).")


def render_plan_tabs(result: PlanGenerationResult, round_trip_km: float) -> None:
    """Render fallback banner (if any) and the four structured advice tabs.

    Args:
        result: ``PlanGenerationResult`` from Gemini or offline fallback.
        round_trip_km: Daily round-trip commute distance for transport estimates.
    """
    st.header("Your tailored action plan")
    if result.is_fallback and result.banner_message:
        st.warning(
            f"**{result.banner_message}.** Showing built-in offline guidance instead of live AI "
            "advice. All numeric estimates below are still computed by the Impact Engine."
        )

    plan = result.plan
    st.subheader(plan.headline)
    st.info(plan.safety_note)

    tabs = st.tabs([category.value for category in AdviceCategory])
    sections = (
        plan.daily_routine,
        plan.indoor_air,
        plan.sustainable_alternatives,
        plan.community_actions,
    )
    for tab, items in zip(tabs, sections, strict=True):
        with tab:
            for item in items:
                _render_advice_card(item, round_trip_km)
