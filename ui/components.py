"""Shared Streamlit UI helpers reused across BreatheLine sections."""

from __future__ import annotations

import streamlit as st

from services.impact import ImpactEstimate


def render_impact_details_expander(estimate: ImpactEstimate, title: str) -> None:
    """Render an expander showing an estimate's formula, assumptions, and source citation.

    Args:
        estimate: Deterministic ``ImpactEstimate`` from ``services.impact``.
        title: Visible label for the ``st.expander`` container.
    """
    with st.expander(title):
        st.markdown(f"**Formula:** `{estimate.formula_text}`")
        for line in estimate.assumptions:
            st.markdown(f"- {line}")
        st.caption(f"Source: {estimate.source_note}")
