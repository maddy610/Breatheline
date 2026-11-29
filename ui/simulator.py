"""Interactive Choice Simulator UI with before/after metrics and Gemini explanation."""

from __future__ import annotations

import streamlit as st

from services.air_data import AirQualityReport
from services.gemini_client import explain_choice_impact
from services.impact import (
    MAX_ROUND_TRIP_KM,
    MIN_ROUND_TRIP_KM,
    SIMULATOR_SCENARIOS,
    ImpactEstimate,
    compute_impact,
)
from ui.components import render_impact_details_expander


def _render_simulator_explanation(
    estimate: ImpactEstimate,
    city_label: str,
    state_key: tuple[str, float],
) -> None:
    """Render the formula expander and Gemini plain-language explanation button."""
    render_impact_details_expander(estimate, "View formula, assumptions & source")

    if st.button(
        "Explain this estimate",
        help="Ask Gemini to summarize these exact computed numbers in 2-3 plain sentences.",
    ):
        with st.spinner("Writing plain-language explanation..."):
            text, banner = explain_choice_impact(estimate, city_label)
        st.session_state["simulator_explanation"] = text
        st.session_state["simulator_banner"] = banner
        st.session_state["simulator_key_explained"] = state_key

    if st.session_state.get("simulator_key_explained") == state_key:
        if st.session_state.get("simulator_banner"):
            st.caption(
                f"Offline summary ({st.session_state['simulator_banner']}): "
                "generated from computed numbers."
            )
        st.write(st.session_state["simulator_explanation"])


def render_choice_simulator(report: AirQualityReport, round_trip_km: float) -> None:
    """Render the interactive Choice Simulator with before/after metrics and AI explanation.

    Args:
        report: Active ``AirQualityReport`` supplying the city label for context.
        round_trip_km: Default daily round-trip commute distance in km.
    """
    st.header("Choice Simulator")
    with st.container(border=True):
        scenario_idx = st.selectbox(
            "Compare a current habit with a cleaner alternative",
            options=list(range(len(SIMULATOR_SCENARIOS))),
            format_func=lambda idx: (
                f"{SIMULATOR_SCENARIOS[idx].current_choice}  ->  "
                f"{SIMULATOR_SCENARIOS[idx].alternative_choice}"
            ),
            help="All numbers are calculated deterministically by the Impact Engine.",
        )
        scenario = SIMULATOR_SCENARIOS[int(scenario_idx or 0)]
        sim_km = (
            float(
                st.slider(
                    "Commute distance for simulation (km/day round trip)",
                    min_value=int(MIN_ROUND_TRIP_KM),
                    max_value=int(MAX_ROUND_TRIP_KM),
                    value=int(round_trip_km),
                    key="sim_commute_km",
                    help="Adjust daily commute distance to see how monthly CO2e changes.",
                )
            )
            if scenario.uses_commute_distance
            else round_trip_km
        )
        estimate = compute_impact(scenario.impact_key, round_trip_km=sim_km)
        m1, m2 = st.columns(2)
        m1.metric(
            f"Before ({scenario.current_choice})",
            f"{estimate.before_value} {estimate.unit}",
            help="Estimated baseline before switching habits.",
        )
        m2.metric(
            f"After ({scenario.alternative_choice})",
            f"{estimate.after_value} {estimate.unit}",
            delta=f"{estimate.delta_value} {estimate.unit}",
            delta_color="inverse",
            help="Negative delta indicates a reduction in emissions or PM2.5 exposure (estimate).",
        )
        _render_simulator_explanation(
            estimate, report.city_label, (scenario.impact_key.value, sim_km)
        )
