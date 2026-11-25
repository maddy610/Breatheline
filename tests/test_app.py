"""Streamlit AppTest end-to-end UI tests for live-mocked, manual, and fallback modes."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

from config import FALLBACK_BANNERS, MAX_REFINEMENTS


def _mock_http_router(url: str, **kwargs: Any) -> MagicMock:
    """Return mocked Open-Meteo geocoding or air-quality responses without network access."""
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    if "geocoding-api" in url:
        resp.json.return_value = {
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
    else:
        times = [f"2026-11-25T{h:02d}:00" for h in range(24)] + ["2026-11-26T00:00"]
        resp.json.return_value = {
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
    return resp


def test_app_fallback_mode_no_api_key() -> None:
    with (
        patch("services.air_data.requests.get", side_effect=_mock_http_router),
        patch("services.gemini_client.get_api_key", return_value=None),
    ):
        at = AppTest.from_file("app.py", default_timeout=15)
        at.run()

    assert not at.exception
    warnings = [w.value for w in at.warning]
    assert any(FALLBACK_BANNERS["no_api_key"] in msg for msg in warnings)


def test_app_live_mocked_mode_and_checkbox_does_not_call_api(
    sample_plan_dict: dict[str, Any],
) -> None:
    ok_resp = MagicMock()
    ok_resp.text = json.dumps(sample_plan_dict)
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = ok_resp

    with (
        patch("services.air_data.requests.get", side_effect=_mock_http_router),
        patch("services.gemini_client.get_api_key", return_value="fake-key"),
        patch("services.gemini_client.genai.Client", return_value=mock_client),
    ):
        at = AppTest.from_file("app.py", default_timeout=15)
        at.run()
        assert not at.exception
        initial_calls = mock_client.models.generate_content.call_count
        assert initial_calls == 1

        # Toggle first action checklist checkbox; must NOT trigger a new Gemini call
        chk = next(cb for cb in at.checkbox if cb.key == "chk_0_0")
        chk.set_value(True)
        at.run()
        assert not at.exception
        assert mock_client.models.generate_content.call_count == initial_calls


def test_app_manual_aqi_mode() -> None:
    with (
        patch("services.air_data.requests.get", side_effect=_mock_http_router),
        patch("services.gemini_client.get_api_key", return_value=None),
    ):
        at = AppTest.from_file("app.py", default_timeout=15)
        at.run()
        at.sidebar.toggle[0].set_value(True)
        at.sidebar.button[0].click()
        at.run()

    assert not at.exception
    all_markdown = " ".join(m.value for m in at.markdown)
    assert "Manual input" in all_markdown


def test_app_refinement_limit_enforced() -> None:
    with (
        patch("services.air_data.requests.get", side_effect=_mock_http_router),
        patch("services.gemini_client.get_api_key", return_value=None),
    ):
        at = AppTest.from_file("app.py", default_timeout=15)
        at.run()
        at.session_state["refinement_count"] = MAX_REFINEMENTS
        at.run()

    assert not at.exception
    apply_btn = next(b for b in at.button if b.label == "Apply adjustment")
    assert apply_btn.disabled is True
