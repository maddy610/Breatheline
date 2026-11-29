"""Sidebar UI for Indian city geocoding, manual CPCB override, and household profile."""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from config import (
    DEFAULT_CITY,
    DEFAULT_MANUAL_AQI,
    DEFAULT_MANUAL_PM25,
    MANUAL_AQI_STEP,
    MANUAL_PM25_STEP,
    MAX_CPCB_AQI,
    MAX_FREE_TEXT_LENGTH,
    MAX_MANUAL_PM25,
    ManualReadingType,
)
from services.air_data import (
    AirQualityReport,
    CityMatch,
    build_manual_air_report,
    get_live_air_quality,
    search_indian_cities,
)
from services.impact import MAX_ROUND_TRIP_KM, MIN_ROUND_TRIP_KM
from services.validators import (
    CommuteMode,
    CookingFuel,
    HomeType,
    HouseholdProfile,
    sanitize_input,
)


@dataclass(frozen=True)
class LocationSelection:
    """User-selected Indian location or local monitor manual override inputs."""

    raw_city: str
    selected_match: CityMatch | None
    use_manual: bool
    manual_kind: ManualReadingType
    manual_aqi: int
    manual_pm25: float


@dataclass(frozen=True)
class SidebarSubmission:
    """Combined sidebar state returned to the main app orchestrator."""

    location: LocationSelection
    profile: HouseholdProfile | None
    round_trip_km: float
    submitted: bool


def render_sidebar_how_to() -> None:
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


def _render_manual_reading_inputs() -> tuple[ManualReadingType, int, float]:
    """Render sidebar controls for entering a local ground-monitor AQI or PM2.5 reading."""
    manual_kind = (
        st.sidebar.radio(
            "Manual reading type",
            options=list(ManualReadingType),
            format_func=lambda item: item.value,
            help="Enter an official CPCB AQI number or a 24-hour PM2.5 concentration.",
        )
        or ManualReadingType.CPCB_AQI
    )
    if manual_kind == ManualReadingType.CPCB_AQI:
        aqi = int(
            st.sidebar.number_input(
                "Local monitor CPCB AQI (0-500)",
                min_value=0,
                max_value=MAX_CPCB_AQI,
                value=DEFAULT_MANUAL_AQI,
                step=MANUAL_AQI_STEP,
                help="Enter the AQI shown for your nearest CPCB monitoring station.",
            )
        )
        return manual_kind, aqi, DEFAULT_MANUAL_PM25

    pm25 = float(
        st.sidebar.number_input(
            "Local monitor PM2.5 (µg/m³)",
            min_value=0.0,
            max_value=MAX_MANUAL_PM25,
            value=DEFAULT_MANUAL_PM25,
            step=MANUAL_PM25_STEP,
            help="Enter 24-hour PM2.5 in µg/m³; BreatheLine computes the CPCB band.",
        )
    )
    return manual_kind, DEFAULT_MANUAL_AQI, pm25


def _resolve_city_match(raw_city: str, *, use_manual: bool) -> CityMatch | None:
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


def _render_location_inputs() -> LocationSelection:
    """Render Indian city search and manual monitor override controls in the sidebar."""
    raw_city = st.sidebar.text_input(
        "Indian city or town",
        value=DEFAULT_CITY,
        max_chars=MAX_FREE_TEXT_LENGTH,
        help="Search any city or town in India (restricted to India via Open-Meteo Geocoding).",
    )
    use_manual = st.sidebar.toggle(
        "Use my local monitor reading",
        value=False,
        help="Enter a CPCB AQI or PM2.5 reading from the CPCB website or Sameer app.",
    )
    manual_kind, manual_aqi, manual_pm25 = (
        _render_manual_reading_inputs()
        if use_manual
        else (ManualReadingType.CPCB_AQI, DEFAULT_MANUAL_AQI, DEFAULT_MANUAL_PM25)
    )
    selected_match = _resolve_city_match(raw_city, use_manual=use_manual)
    return LocationSelection(
        raw_city=raw_city,
        selected_match=selected_match,
        use_manual=use_manual,
        manual_kind=manual_kind,
        manual_aqi=manual_aqi,
        manual_pm25=manual_pm25,
    )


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


def render_sidebar() -> SidebarSubmission:
    """Render the full BreatheLine sidebar and return validated inputs."""
    render_sidebar_how_to()
    location = _render_location_inputs()
    st.session_state["sidebar_city_text"] = location.raw_city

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
    try:
        profile: HouseholdProfile | None = HouseholdProfile(
            city=location.raw_city or DEFAULT_CITY,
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
    return SidebarSubmission(
        location=location, profile=profile, round_trip_km=round_trip_km, submitted=submitted
    )


def resolve_air_report(location: LocationSelection) -> AirQualityReport:
    """Obtain either a live CAMS model report or a manual-input report.

    Args:
        location: Sidebar location selection and optional manual override values.

    Returns:
        Active ``AirQualityReport`` for rendering and plan generation.
    """
    clean_city = sanitize_input(location.raw_city or "India", max_length=MAX_FREE_TEXT_LENGTH)
    if not location.use_manual and location.selected_match is not None:
        report, err = get_live_air_quality(location.selected_match)
        if report is not None:
            return report
        st.warning(f"Live model lookup unavailable ({err}). Showing manual monitor input instead.")

    if location.manual_kind == ManualReadingType.PM25:
        return build_manual_air_report(clean_city, manual_pm25=location.manual_pm25)
    return build_manual_air_report(clean_city, manual_aqi=location.manual_aqi)
