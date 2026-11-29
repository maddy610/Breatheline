"""Thin Streamlit entry point orchestrating BreatheLine UI sections and services."""

from __future__ import annotations

import logging

import streamlit as st

from config import APP_TAGLINE, APP_TITLE, ATTRIBUTION_TEXT, MEDICAL_DISCLAIMER
from services.air_data import AirQualityReport
from services.gemini_client import PlanGenerationResult, generate_advice_plan
from services.impact import DEFAULT_ROUND_TRIP_KM
from services.validators import HouseholdProfile
from ui.air_section import render_air_overview
from ui.checklist import PlanViewContext, render_checklist_and_exports
from ui.followup import render_followup_assistant
from ui.plan_tabs import render_plan_tabs
from ui.sidebar import render_sidebar, resolve_air_report
from ui.simulator import render_choice_simulator

st.set_page_config(
    page_title=f"{APP_TITLE} — Air Quality & Low-Emission Action Planner",
    page_icon="🍃",
    layout="wide",
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def _init_session_state() -> None:
    """Initialize required Streamlit session state keys once per session."""
    defaults: dict[str, object] = {
        "refinement_count": 0,
        "last_refinement_note": "",
        "active_profile": None,
        "active_report": None,
        "active_result": None,
        "round_trip_km": DEFAULT_ROUND_TRIP_KM,
        "simulator_explanation": None,
        "simulator_banner": None,
        "simulator_key_explained": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def main() -> None:
    """Run the BreatheLine Streamlit application."""
    _init_session_state()
    st.title(APP_TITLE)
    st.caption(APP_TAGLINE)
    st.info(MEDICAL_DISCLAIMER)

    sidebar = render_sidebar()
    st.session_state["round_trip_km"] = sidebar.round_trip_km

    if sidebar.submitted or st.session_state["active_result"] is None:
        if sidebar.profile is None:
            st.stop()
        with st.spinner("Fetching air quality and building your plan..."):
            report = resolve_air_report(sidebar.location)
            result = generate_advice_plan(sidebar.profile, report)
        st.session_state["active_profile"] = sidebar.profile
        st.session_state["active_report"] = report
        st.session_state["active_result"] = result

    active_profile: HouseholdProfile = st.session_state["active_profile"]
    active_report: AirQualityReport = st.session_state["active_report"]
    active_result: PlanGenerationResult = st.session_state["active_result"]

    render_air_overview(active_report)
    render_plan_tabs(active_result, sidebar.round_trip_km)
    render_choice_simulator(active_report, sidebar.round_trip_km)
    render_checklist_and_exports(
        PlanViewContext(
            profile=active_profile,
            report=active_report,
            result=active_result,
            round_trip_km=sidebar.round_trip_km,
        )
    )
    render_followup_assistant(active_profile, active_report)

    st.divider()
    st.caption(f"{ATTRIBUTION_TEXT} | {MEDICAL_DISCLAIMER}")


if __name__ == "__main__":
    main()
