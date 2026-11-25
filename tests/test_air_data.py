"""Tests for Open-Meteo geocoding, CAMS air-quality fetch, 24h mean, and CPCB breakpoints."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
import requests

from config import (
    CPCB_PM10_BREAKPOINTS,
    CPCB_PM25_BREAKPOINTS,
    INDIA_COUNTRY_CODE,
    OPEN_METEO_DOMAIN,
)
from services.air_data import (
    AirDataError,
    CityMatch,
    build_manual_air_report,
    classify_cpcb_aqi,
    compute_24h_mean,
    compute_cpcb_sub_index,
    get_live_air_quality,
    search_indian_cities,
)


@pytest.mark.parametrize(
    ("pm25", "expected_band", "expected_min", "expected_max"),
    [
        (0.0, "Good", 0, 0),
        (30.0, "Good", 50, 50),
        (30.1, "Satisfactory", 51, 52),
        (60.0, "Satisfactory", 100, 100),
        (60.1, "Moderately Polluted", 101, 102),
        (90.0, "Moderately Polluted", 200, 200),
        (90.1, "Poor", 201, 202),
        (120.0, "Poor", 300, 300),
        (120.1, "Very Poor", 301, 302),
        (250.0, "Very Poor", 400, 400),
        (250.1, "Severe", 401, 402),
        (450.0, "Severe", 500, 500),
    ],
)
def test_cpcb_pm25_breakpoint_edges(
    pm25: float, expected_band: str, expected_min: int, expected_max: int
) -> None:
    sub = compute_cpcb_sub_index(pm25, CPCB_PM25_BREAKPOINTS)
    assert expected_min <= sub <= expected_max
    assert classify_cpcb_aqi(sub).name == expected_band


@pytest.mark.parametrize(
    ("pm10", "expected_band"),
    [
        (50.0, "Good"),
        (100.0, "Satisfactory"),
        (250.0, "Moderately Polluted"),
        (350.0, "Poor"),
        (430.0, "Very Poor"),
        (431.0, "Severe"),
    ],
)
def test_cpcb_pm10_breakpoint_edges(pm10: float, expected_band: str) -> None:
    sub = compute_cpcb_sub_index(pm10, CPCB_PM10_BREAKPOINTS)
    assert classify_cpcb_aqi(sub).name == expected_band


def test_negative_concentration_raises() -> None:
    with pytest.raises(ValueError):
        compute_cpcb_sub_index(-1.0, CPCB_PM25_BREAKPOINTS)


def test_compute_24h_mean_ignores_none_and_requires_12_hours() -> None:
    values = [100.0] * 12 + [None] * 12
    mean, count = compute_24h_mean(values)
    assert mean == 100.0
    assert count == 12

    too_few = [100.0] * 11 + [None] * 13
    with pytest.raises(AirDataError):
        compute_24h_mean(too_few)


def test_geocoding_uses_india_country_filter() -> None:
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "results": [
            {
                "name": "Delhi",
                "admin1": "National Capital Territory of Delhi",
                "country_code": "IN",
                "latitude": 28.65,
                "longitude": 77.23,
            }
        ]
    }
    with patch("services.air_data.requests.get", return_value=mock_resp) as mock_get:
        matches, err = search_indian_cities("Delhi")

    assert err is None
    assert len(matches) == 1
    assert matches[0].country_code == "IN"
    called_params = mock_get.call_args.kwargs["params"]
    assert called_params["countryCode"] == INDIA_COUNTRY_CODE


def test_geocoding_not_found_returns_error() -> None:
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"results": []}
    with patch("services.air_data.requests.get", return_value=mock_resp):
        matches, err = search_indian_cities("NoSuchPlaceXYZ")

    assert matches == []
    assert err is not None


def test_live_air_quality_passes_cams_global_and_computes_cpcb(
    mock_open_meteo_payload: dict[str, Any],
) -> None:
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = mock_open_meteo_payload

    city = CityMatch("Delhi", "NCT of Delhi", "IN", 28.65, 77.23)
    with patch("services.air_data.requests.get", return_value=mock_resp) as mock_get:
        report, err = get_live_air_quality(city)

    assert err is None
    assert report is not None
    assert report.source_mode == "model"
    assert report.band.name == "Poor"
    assert report.governing_pollutant == "PM2.5"
    assert report.us_aqi_reference == 182
    assert report.grid_latitude == 28.7
    assert report.grid_longitude == 77.2
    called_params = mock_get.call_args.kwargs["params"]
    assert called_params["domains"] == OPEN_METEO_DOMAIN
    assert called_params["past_hours"] == 24
    assert called_params["forecast_hours"] == 1


def test_live_air_quality_fewer_than_12_valid_hours_returns_none(
    mock_open_meteo_payload: dict[str, Any],
) -> None:
    bad_payload = dict(mock_open_meteo_payload)
    bad_payload["hourly"] = dict(mock_open_meteo_payload["hourly"])
    bad_payload["hourly"]["pm2_5"] = [90.0] * 10 + [None] * 15
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = bad_payload

    city = CityMatch("Delhi", "NCT of Delhi", "IN", 28.65, 77.23)
    with patch("services.air_data.requests.get", return_value=mock_resp):
        report, err = get_live_air_quality(city)

    assert report is None
    assert err is not None and "Insufficient" in err


def test_live_air_quality_failures_are_not_cached(
    mock_open_meteo_payload: dict[str, Any],
) -> None:
    city = CityMatch("Pune", "Maharashtra", "IN", 18.52, 73.86)
    with (
        patch("services.air_data.time.sleep"),
        patch("services.air_data.requests.get", side_effect=requests.Timeout("timed out")),
    ):
        report_fail, err_fail = get_live_air_quality(city)

    assert report_fail is None
    assert err_fail is not None

    ok_resp = MagicMock()
    ok_resp.raise_for_status.return_value = None
    ok_resp.json.return_value = mock_open_meteo_payload
    with patch("services.air_data.requests.get", return_value=ok_resp):
        report_ok, err_ok = get_live_air_quality(city)

    assert err_ok is None
    assert report_ok is not None


def test_build_manual_air_report_aqi_and_pm25() -> None:
    by_aqi = build_manual_air_report("Lucknow", manual_aqi=350)
    assert by_aqi.source_mode == "manual"
    assert by_aqi.band.name == "Very Poor"
    assert by_aqi.cpcb_aqi == 350

    by_pm25 = build_manual_air_report("Lucknow", manual_pm25=260.0)
    assert by_pm25.source_mode == "manual"
    assert by_pm25.band.name == "Severe"
    assert by_pm25.pm25_24h_mean == 260.0

    with pytest.raises(ValueError):
        build_manual_air_report("Lucknow")
