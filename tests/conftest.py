"""Pytest configuration and shared fixtures for BreatheLine."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from services.air_data import AirQualityReport, classify_cpcb_aqi  # noqa: E402
from services.validators import (  # noqa: E402
    AdvicePlan,
    CommuteMode,
    CookingFuel,
    HomeType,
    HouseholdProfile,
)


@pytest.fixture(autouse=True)
def _clear_streamlit_caches() -> None:
    """Ensure Streamlit @st.cache_data caches are clean before every test."""
    st.cache_data.clear()


@pytest.fixture()
def sample_profile() -> HouseholdProfile:
    """Return a validated sample Indian household profile."""
    return HouseholdProfile(
        city="Delhi",
        has_kids=True,
        has_elderly=True,
        has_breathing_sensitivity=False,
        home_type=HomeType.APARTMENT,
        commute_mode=CommuteMode.CAR,
        cooking_fuel=CookingFuel.LPG,
        has_air_purifier=True,
        works_outdoors=False,
        routine_notes="Drop kids at school at 7:30am",
    )


@pytest.fixture()
def sample_report() -> AirQualityReport:
    """Return a sample CAMS model AirQualityReport."""
    return AirQualityReport(
        city_label="Delhi, National Capital Territory of Delhi (28.65N, 77.23E)",
        source_mode="model",
        cpcb_aqi=267,
        band=classify_cpcb_aqi(267),
        governing_pollutant="PM2.5",
        pm25_24h_mean=110.0,
        pm10_24h_mean=180.0,
        no2_latest=42.5,
        ozone_latest=31.0,
        us_aqi_reference=180,
        timestamp="2026-11-25T17:00",
        grid_latitude=28.7,
        grid_longitude=77.2,
        valid_hours_pm25=24,
        valid_hours_pm10=24,
    )


@pytest.fixture()
def sample_plan_dict() -> dict[str, Any]:
    """Return a valid structured AdvicePlan payload matching the Gemini JSON schema."""
    return {
        "headline": "Protect lungs today and trim car trips",
        "safety_note": (
            "Not medical advice. Children and older adults should avoid outdoor haze and "
            "consult a doctor if breathing discomfort appears."
        ),
        "daily_routine": [
            {
                "title": "Take the metro instead of driving",
                "detail": "Use the metro for your office commute to avoid peak traffic exhaust.",
                "time_window": "8:00 AM - 9:30 AM",
                "impact_key": "car_to_metro_or_bus",
            }
        ],
        "indoor_air": [
            {
                "title": "Run the bedroom purifier before sleep",
                "detail": "Close bedroom doors and start the HEPA purifier 30 minutes before bed.",
                "time_window": "9:30 PM - 7:00 AM",
                "impact_key": "purifier_in_bedroom",
            }
        ],
        "sustainable_alternatives": [
            {
                "title": "Share a 3-person office carpool",
                "detail": "Coordinate with neighbours on the same route twice a week.",
                "time_window": "Weekdays",
                "impact_key": "car_to_carpool",
            }
        ],
        "community_actions": [
            {
                "title": "Ask RWA to stop dry-leaf burning",
                "detail": "Request composting bins for garden sweepings instead of evening fires.",
                "time_window": "This weekend",
                "impact_key": None,
            }
        ],
    }


@pytest.fixture()
def sample_plan(sample_plan_dict: dict[str, Any]) -> AdvicePlan:
    """Return a validated AdvicePlan object."""
    return AdvicePlan.model_validate(sample_plan_dict)


@pytest.fixture()
def mock_open_meteo_payload() -> dict[str, Any]:
    """Return a realistic Open-Meteo CAMS Global hourly/current payload."""
    times = [f"2026-11-25T{hour:02d}:00" for hour in range(24)] + ["2026-11-26T00:00"]
    return {
        "latitude": 28.7,
        "longitude": 77.2,
        "timezone": "Asia/Kolkata",
        "current": {"time": "2026-11-25T23:00", "us_aqi": 182},
        "hourly": {
            "time": times,
            "pm2_5": [110.0] * 25,
            "pm10": [180.0] * 25,
            "nitrogen_dioxide": [40.0] * 25,
            "ozone": [28.0] * 25,
        },
    }
