"""Unit tests for UI helper logic in ui/sidebar.py."""

from __future__ import annotations

from unittest.mock import patch

from config import AirSourceMode, ManualReadingType
from services.air_data import CityMatch
from ui.sidebar import LocationSelection, resolve_air_report


def test_resolve_air_report_manual_aqi_and_pm25() -> None:
    loc_aqi = LocationSelection(
        raw_city="Jaipur",
        selected_match=None,
        use_manual=True,
        manual_kind=ManualReadingType.CPCB_AQI,
        manual_aqi=280,
        manual_pm25=110.0,
    )
    report_aqi = resolve_air_report(loc_aqi)
    assert report_aqi.source_mode == AirSourceMode.MANUAL
    assert report_aqi.cpcb_aqi == 280

    loc_pm25 = LocationSelection(
        raw_city="Jaipur",
        selected_match=None,
        use_manual=True,
        manual_kind=ManualReadingType.PM25,
        manual_aqi=240,
        manual_pm25=150.0,
    )
    report_pm25 = resolve_air_report(loc_pm25)
    assert report_pm25.source_mode == AirSourceMode.MANUAL
    assert report_pm25.pm25_24h_mean == 150.0


def test_resolve_air_report_falls_back_to_manual_when_live_lookup_fails() -> None:
    loc = LocationSelection(
        raw_city="Delhi",
        selected_match=CityMatch("Delhi", "NCT", "IN", 28.65, 77.23),
        use_manual=False,
        manual_kind=ManualReadingType.CPCB_AQI,
        manual_aqi=240,
        manual_pm25=110.0,
    )
    with (
        patch("ui.sidebar.get_live_air_quality", return_value=(None, "timeout")),
        patch("ui.sidebar.st.warning") as mock_warn,
    ):
        report = resolve_air_report(loc)

    assert report.source_mode == AirSourceMode.MANUAL
    assert report.cpcb_aqi == 240
    mock_warn.assert_called_once()
