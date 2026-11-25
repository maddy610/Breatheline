"""BreatheLine Streamlit UI — calls services for air quality, impacts, AI advice, and exports."""

from __future__ import annotations

import logging

import streamlit as st

from config import (
    APP_TAGLINE,
    APP_TITLE,
    ATTRIBUTION_TEXT,
    MAX_CPCB_AQI,
    MAX_FREE_TEXT_LENGTH,
    MAX_REFINEMENTS,
    MEDICAL_DISCLAIMER,
    MODEL_ESTIMATE_DISCLAIMER,
)
from services.air_data import (
    AirQualityReport,
    CityMatch,
    build_manual_air_report,
    get_live_air_quality,
    search_indian_cities,
)
from services.charts import (
    build_aqi_band_table,
    build_aqi_gauge_figure,
    build_particulate_bar_figure,
    build_particulate_table,
)
from services.gemini_client import PlanGenerationResult, explain_choice_impact, generate_advice_plan
from services.impact import (
    DEFAULT_ROUND_TRIP_KM,
    MAX_ROUND_TRIP_KM,
    MIN_ROUND_TRIP_KM,
    SIMULATOR_SCENARIOS,
    ImpactEstimate,
    compute_impact,
    resolve_impact,
)
from services.planner import (
    ChecklistItem,
    build_checklist_items,
    build_csv_export,
    build_ics_export,
    build_markdown_export,
    compute_checklist_progress,
)
from services.validators import (
    AdviceItem,
    CommuteMode,
    CookingFuel,
    HomeType,
    HouseholdProfile,
    sanitize_input,
)

st.set_page_config(
    page_title=f"{APP_TITLE} — Air Quality & Low-Emission Action Planner",
    page_icon="🍃",
    layout="wide",
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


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


def _render_sidebar_how_to() -> None:
    """Render plain-language usage instructions in the sidebar."""
    with st.sidebar.expander("How to use BreatheLine", expanded=False):
        st.markdown(
            "1. **Enter your Indian city** or switch on **Use my local monitor reading** "
            "to type an AQI or PM2.5 value from the CPCB Sameer app.\n"
            "2. **Fill in your household routine** (commute, cooking fuel, sensitive members) "
            "and click **Generate action plan**.\n"
            "3. **Track actions, test swaps** in the Choice Simulator, refine up to 5 times, "
            "and export to Markdown, CSV, or calendar reminders."
        )


def _render_manual_reading_inputs() -> tuple[str, int, float]:
    """Render sidebar controls for entering a local ground-monitor AQI or PM2.5 reading."""
    manual_kind = st.sidebar.radio(
        "Manual reading type",
        options=["CPCB AQI", "PM2.5 (µg/m³)"],
        help="Enter an official CPCB AQI number or a 24-hour PM2.5 concentration.",
    )
    if manual_kind == "CPCB AQI":
        aqi = int(
            st.sidebar.number_input(
                "Local monitor CPCB AQI (0-500)",
                min_value=0,
                max_value=MAX_CPCB_AQI,
                value=240,
                step=5,
                help="Enter the AQI shown for your nearest CPCB monitoring station.",
            )
        )
        return manual_kind, aqi, 110.0

    pm25 = float(
        st.sidebar.number_input(
            "Local monitor PM2.5 (µg/m³)",
            min_value=0.0,
            max_value=1000.0,
            value=110.0,
            step=5.0,
            help="Enter 24-hour PM2.5 in µg/m³; BreatheLine computes the CPCB band.",
        )
    )
    return manual_kind, 240, pm25


def _render_location_inputs() -> tuple[str, CityMatch | None, bool, str, int, float]:
    """Render Indian city search and manual monitor override controls in the sidebar."""
    raw_city = st.sidebar.text_input(
        "Indian city or town",
        value="Delhi",
        max_chars=MAX_FREE_TEXT_LENGTH,
        help="Search any city or town in India (restricted to India via Open-Meteo Geocoding).",
    )
    use_manual = st.sidebar.toggle(
        "Use my local monitor reading",
        value=False,
        help="Enter a CPCB AQI or PM2.5 reading from the CPCB website or Sameer app.",
    )
    manual_kind, manual_aqi, manual_pm25 = (
        _render_manual_reading_inputs() if use_manual else ("CPCB AQI", 240, 110.0)
    )
    selected_match = _resolve_city_match(raw_city, use_manual)
    return raw_city, selected_match, use_manual, manual_kind, manual_aqi, manual_pm25


def _resolve_city_match(raw_city: str, use_manual: bool) -> CityMatch | None:
    """Geocode an Indian city and let the user select among matching Indian locations."""
    if use_manual:
        return None
    try:
        clean_city = sanitize_input(raw_city, max_length=MAX_FREE_TEXT_LENGTH, allow_empty=False)
    except ValueError:
        st.sidebar.error("Enter a valid city name using letters or numbers.")
        return None

    matches, geo_error = search_indian_cities(clean_city)
    if geo_error or not matches:
        st.sidebar.warning(
            f"{geo_error or 'City lookup unavailable.'} Switch on 'Use my local monitor reading' "
            "above to continue with manual input."
        )
        return None

    labels = [m.display_label for m in matches]
    chosen_idx = st.sidebar.selectbox(
        "Matching location in India",
        options=list(range(len(labels))),
        format_func=lambda idx: labels[idx],
        help="Pick the exact Indian city and state returned by Open-Meteo Geocoding.",
    )
    return matches[int(chosen_idx)]


def _render_household_members_inputs() -> tuple[bool, bool, bool]:
    """Render sensitive household member checkboxes in the sidebar."""
    has_kids = st.sidebar.checkbox(
        "Children in household",
        value=True,
        help="Tailors school-run, outdoor play, and medical safety reminders.",
    )
    has_elderly = st.sidebar.checkbox(
        "Older adults (60+) in household",
        value=False,
        help="Adds low-exertion and indoor clean-air precautions.",
    )
    has_sensitivity = st.sidebar.checkbox(
        "Asthma or breathing sensitivity",
        value=False,
        help="Highlights symptom precautions and doctor consultation guidance.",
    )
    return has_kids, has_elderly, has_sensitivity


def _render_commute_inputs() -> tuple[HomeType, CommuteMode, float]:
    """Render home type and commute inputs in the sidebar."""
    home_type = (
        st.sidebar.selectbox(
            "Home type",
            options=list(HomeType),
            format_func=lambda item: item.value,
            help="Used to tailor ventilation and window-sealing tips.",
        )
        or HomeType.APARTMENT
    )
    commute_mode = (
        st.sidebar.selectbox(
            "Primary commute mode",
            options=list(CommuteMode),
            format_func=lambda item: item.value,
            help="Used to suggest lower-emission commute alternatives.",
        )
        or CommuteMode.CAR
    )
    round_trip_km = float(
        st.sidebar.slider(
            "Daily round-trip commute (km)",
            min_value=int(MIN_ROUND_TRIP_KM),
            max_value=int(MAX_ROUND_TRIP_KM),
            value=int(st.session_state["round_trip_km"]),
            help="Used by the Impact Engine to calculate monthly CO2e estimates.",
        )
    )
    return home_type, commute_mode, round_trip_km


def _render_home_equipment_inputs() -> tuple[CookingFuel, bool, bool, str]:
    """Render cooking fuel, purifier, outdoor work, and routine note inputs."""
    cooking_fuel = (
        st.sidebar.selectbox(
            "Primary cooking fuel",
            options=list(CookingFuel),
            format_func=lambda item: item.value,
            help="Used to tailor kitchen ventilation and clean-cooking guidance.",
        )
        or CookingFuel.LPG
    )
    has_purifier = bool(
        st.sidebar.radio(
            "Do you have a HEPA air purifier?",
            options=[True, False],
            index=1,
            format_func=lambda val: "Yes" if val else "No",
            horizontal=True,
            help="Helps prioritize purifier placement vs no-cost indoor air hacks.",
        )
    )
    works_outdoors = bool(
        st.sidebar.radio(
            "Does anyone work outdoors?",
            options=[True, False],
            index=1,
            format_func=lambda val: "Yes" if val else "No",
            horizontal=True,
            help="Adds outdoor shift protection and mask guidance.",
        )
    )
    routine_notes = st.sidebar.text_input(
        "Anything else about your routine (optional)",
        value="",
        max_chars=MAX_FREE_TEXT_LENGTH,
        help="Optional short note (max 100 chars), e.g. 'school bus at 7am' or 'morning walk'.",
    )
    return cooking_fuel, has_purifier, works_outdoors, routine_notes


def _render_household_sidebar() -> tuple[HouseholdProfile | None, float, bool]:
    """Render household profile inputs and return (profile, round_trip_km, submitted)."""
    st.sidebar.subheader("Household profile")
    has_kids, has_elderly, has_sensitivity = _render_household_members_inputs()
    home_type, commute_mode, round_trip_km = _render_commute_inputs()
    cooking_fuel, has_purifier, works_outdoors, routine_notes = _render_home_equipment_inputs()
    submitted = st.sidebar.button(
        "Generate action plan",
        type="primary",
        use_container_width=True,
        help="Fetch air quality (if live) and generate your tailored four-tab plan.",
    )
    city_placeholder = str(st.session_state.get("sidebar_city_text") or "Delhi")
    try:
        profile = HouseholdProfile(
            city=city_placeholder,
            has_kids=has_kids,
            has_elderly=has_elderly,
            has_breathing_sensitivity=has_sensitivity,
            home_type=home_type,
            commute_mode=commute_mode,
            cooking_fuel=cooking_fuel,
            has_air_purifier=has_purifier,
            works_outdoors=works_outdoors,
            routine_notes=routine_notes,
        )
    except ValueError as exc:
        st.sidebar.error(str(exc))
        profile = None
    return profile, round_trip_km, submitted


def _resolve_air_report(
    raw_city: str,
    selected_match: CityMatch | None,
    use_manual: bool,
    manual_kind: str,
    manual_aqi: int,
    manual_pm25: float,
) -> AirQualityReport:
    """Obtain either a live CAMS model report or a manual-input report."""
    clean_city = sanitize_input(raw_city or "India", max_length=MAX_FREE_TEXT_LENGTH)
    if not use_manual and selected_match is not None:
        report, err = get_live_air_quality(selected_match)
        if report is not None:
            return report
        st.warning(f"Live model lookup unavailable ({err}). Showing manual monitor input instead.")

    if manual_kind == "PM2.5 (µg/m³)":
        return build_manual_air_report(clean_city, manual_pm25=manual_pm25)
    return build_manual_air_report(clean_city, manual_aqi=manual_aqi)


def _render_air_overview(report: AirQualityReport) -> None:
    """Render Today's Air metrics, honest source labels, and accessible Plotly charts."""
    mode_badge = "Manual input" if report.source_mode == "manual" else "Model estimate"
    color = report.band.streamlit_color
    st.header("Today's air")
    with st.container(border=True):
        band_badge = f":{color}[**{report.band.name} (CPCB AQI {report.cpcb_aqi})**]"
        st.markdown(f"**{report.city_label}** — {band_badge}  |  Source: **{mode_badge}**")
        if report.source_mode == "model":
            coords = (
                f"{report.grid_latitude:.2f}N, {report.grid_longitude:.2f}E"
                if report.grid_latitude is not None and report.grid_longitude is not None
                else "Unavailable"
            )
            st.info(
                f"{MODEL_ESTIMATE_DISCLAIMER}\n\n"
                f"**Data time:** {report.timestamp} | **CAMS grid point:** {coords} | "
                f"**Valid past hours:** PM2.5 ({report.valid_hours_pm25}/24), "
                f"PM10 ({report.valid_hours_pm10}/24)"
            )
        else:
            st.info(f"Manual input active — {report.timestamp}. {report.band.health_note}")

        _render_air_metrics_row(report)
    _render_air_charts(report)


def _render_air_metrics_row(report: AirQualityReport) -> None:
    """Render the five headline and reference air-quality metrics."""
    pm25_str = f"{report.pm25_24h_mean} µg/m³" if report.pm25_24h_mean is not None else "—"
    pm10_str = f"{report.pm10_24h_mean} µg/m³" if report.pm10_24h_mean is not None else "—"
    us_str = f"{report.us_aqi_reference}" if report.us_aqi_reference is not None else "—"
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(
        "CPCB AQI (headline)",
        f"{report.cpcb_aqi}",
        help="Computed in code from CPCB breakpoints.",
    )
    c2.metric("Governing pollutant", report.governing_pollutant)
    c3.metric("PM2.5 (24h mean)", pm25_str)
    c4.metric("PM10 (24h mean)", pm10_str)
    c5.metric(
        "US AQI (reference)",
        us_str,
        help="Reference value from Open-Meteo; CPCB AQI above is the primary India index.",
    )


def _render_air_charts(report: AirQualityReport) -> None:
    """Render the CPCB AQI gauge and particulate comparison bar chart with table equivalents."""
    col_gauge, col_bars = st.columns(2)
    with col_gauge:
        st.plotly_chart(build_aqi_gauge_figure(report), use_container_width=True)
        st.caption(
            f"CPCB AQI gauge for {report.city_label}: {report.cpcb_aqi} ({report.band.name}). "
            "Colors follow the colorblind-safe Okabe-Ito palette paired with text labels."
        )
        with st.expander("View CPCB AQI band table (accessible data equivalent)"):
            st.table(build_aqi_band_table(report))

    with col_bars:
        bar_rows = build_particulate_table(report)
        if bar_rows:
            st.plotly_chart(build_particulate_bar_figure(report), use_container_width=True)
            st.caption(
                "24-hour particulate levels compared against India NAAQS (60 / 100 µg/m³) "
                "and WHO 24-hour guidelines (15 / 45 µg/m³)."
            )
            with st.expander("View particulate comparison table (accessible data equivalent)"):
                st.table(bar_rows)
        else:
            st.info(
                "Enter a manual PM2.5 reading or use live model data to compare PM2.5 and PM10 "
                "against India NAAQS and WHO 24-hour guidelines."
            )


def _render_advice_card(item: AdviceItem, round_trip_km: float) -> None:
    """Render a single action card with its code-computed impact or 'Qualitative only'."""
    estimate = resolve_impact(item.impact_key, round_trip_km=round_trip_km)
    with st.container(border=True):
        st.markdown(f"**{item.title}**  ·  `{item.time_window}`")
        st.write(item.detail)
        if estimate is not None:
            st.markdown(f":blue[**Estimated impact:** {estimate.summary_text}]")
            with st.expander("Formula, assumptions & source"):
                st.markdown(f"**Formula:** `{estimate.formula_text}`")
                for line in estimate.assumptions:
                    st.markdown(f"- {line}")
                st.caption(f"Source: {estimate.source_note}")
        else:
            st.caption("Estimated impact: Qualitative only (no numeric model for this step).")


def _render_plan_tabs(result: PlanGenerationResult, round_trip_km: float) -> None:
    """Render fallback banner (if any) and the four structured advice tabs."""
    st.header("Your tailored action plan")
    if result.is_fallback and result.banner_message:
        st.warning(
            f"**{result.banner_message}.** Showing built-in offline guidance instead of live AI "
            "advice. All numeric estimates below are still computed by the Impact Engine."
        )

    plan = result.plan
    st.subheader(plan.headline)
    st.info(plan.safety_note)

    tabs = st.tabs(["Daily routine", "Indoor air", "Sustainable alternatives", "Community actions"])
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


def _render_simulator_explanation(
    estimate: ImpactEstimate,
    city_label: str,
    state_key: tuple[str, float],
) -> None:
    """Render the formula expander and Gemini plain-language explanation button."""
    with st.expander("View formula, assumptions & source"):
        st.markdown(f"**Formula:** `{estimate.formula_text}`")
        for assumption in estimate.assumptions:
            st.markdown(f"- {assumption}")
        st.caption(f"Source: {estimate.source_note}")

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


def _render_choice_simulator(report: AirQualityReport, round_trip_km: float) -> None:
    """Render the interactive Choice Simulator with before/after metrics and AI explanation."""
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
        m1.metric(f"Before ({scenario.current_choice})", f"{estimate.before_value} {estimate.unit}")
        m2.metric(
            f"After ({scenario.alternative_choice})",
            f"{estimate.after_value} {estimate.unit}",
            delta=f"{estimate.delta_value} {estimate.unit}",
            delta_color="inverse",
        )
        _render_simulator_explanation(
            estimate, report.city_label, (scenario.impact_key.value, sim_km)
        )


def _render_export_buttons(
    profile: HouseholdProfile,
    report: AirQualityReport,
    result: PlanGenerationResult,
    items: list[ChecklistItem],
    checked_map: dict[str, bool],
    round_trip_km: float,
) -> None:
    """Render Markdown, CSV, and ICS download buttons."""
    st.subheader("Export your plan")
    col_md, col_csv, col_ics = st.columns(3)
    col_md.download_button(
        label="Download Markdown plan (.md)",
        data=build_markdown_export(profile, report, result.plan, round_trip_km=round_trip_km),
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
        data=build_ics_export(report.city_label, items),
        file_name="breatheline_reminders.ics",
        mime="text/calendar",
        use_container_width=True,
        help="Import daily air-quality reminders into your calendar app.",
    )


def _render_checklist_and_exports(
    profile: HouseholdProfile,
    report: AirQualityReport,
    result: PlanGenerationResult,
    round_trip_km: float,
) -> None:
    """Render stable action checklist (zero API calls on click) and MD/CSV/ICS exports."""
    st.header("Action checklist & exports")
    items = build_checklist_items(result.plan, round_trip_km=round_trip_km)
    checked_map = {item.item_id: bool(st.session_state.get(item.item_id, False)) for item in items}

    done, total, fraction = compute_checklist_progress(items, checked_map)
    st.progress(fraction, text=f"{done} of {total} actions completed ({int(fraction * 100)}%)")

    for item in items:
        checked_map[item.item_id] = st.checkbox(
            f"[{item.category}] {item.title} — {item.impact_summary}",
            key=item.item_id,
            help=f"Suggested window: {item.time_window}. Checking items never calls the API.",
        )

    _render_export_buttons(profile, report, result, items, checked_map, round_trip_km)


def _render_followup_assistant(profile: HouseholdProfile, report: AirQualityReport) -> None:
    """Render the sanitized follow-up adjustment input with a hard 5-refinement session cap."""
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


def main() -> None:
    """Run the BreatheLine Streamlit application."""
    _init_session_state()
    st.title(APP_TITLE)
    st.caption(APP_TAGLINE)
    st.info(MEDICAL_DISCLAIMER)

    _render_sidebar_how_to()
    raw_city, selected_match, use_manual, manual_kind, manual_aqi, manual_pm25 = (
        _render_location_inputs()
    )
    st.session_state["sidebar_city_text"] = raw_city
    profile, round_trip_km, submitted = _render_household_sidebar()
    st.session_state["round_trip_km"] = round_trip_km

    if submitted or st.session_state["active_result"] is None:
        if profile is None:
            st.stop()
        with st.spinner("Fetching air quality and building your plan..."):
            report = _resolve_air_report(
                raw_city, selected_match, use_manual, manual_kind, manual_aqi, manual_pm25
            )
            result = generate_advice_plan(profile, report)
        st.session_state["active_profile"] = profile
        st.session_state["active_report"] = report
        st.session_state["active_result"] = result

    active_profile: HouseholdProfile = st.session_state["active_profile"]
    active_report: AirQualityReport = st.session_state["active_report"]
    active_result: PlanGenerationResult = st.session_state["active_result"]

    _render_air_overview(active_report)
    _render_plan_tabs(active_result, round_trip_km)
    _render_choice_simulator(active_report, round_trip_km)
    _render_checklist_and_exports(active_profile, active_report, active_result, round_trip_km)
    _render_followup_assistant(active_profile, active_report)

    st.divider()
    st.caption(f"{ATTRIBUTION_TEXT} | {MEDICAL_DISCLAIMER}")


if __name__ == "__main__":
    main()
