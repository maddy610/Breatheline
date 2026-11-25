"""Tests for Gemini client, structured validation, caching behavior, and fallback banners."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import MagicMock, patch

from config import DEFAULT_GEMINI_MODEL, FALLBACK_BANNERS
from services.air_data import AirQualityReport
from services.gemini_client import explain_choice_impact, generate_advice_plan, get_model_name
from services.impact import compute_impact
from services.validators import HouseholdProfile, ImpactKey


def test_no_api_key_returns_specific_banner(
    sample_profile: HouseholdProfile,
    sample_report: AirQualityReport,
) -> None:
    with patch("services.gemini_client.get_api_key", return_value=None):
        result = generate_advice_plan(sample_profile, sample_report)

    assert result.is_fallback is True
    assert result.banner_message == FALLBACK_BANNERS["no_api_key"]
    assert len(result.plan.daily_routine) >= 1


def test_api_failure_retries_and_returns_specific_banner(
    sample_profile: HouseholdProfile,
    sample_report: AirQualityReport,
) -> None:
    mock_client = MagicMock()
    mock_client.models.generate_content.side_effect = TimeoutError("deadline exceeded")

    with (
        patch("services.gemini_client.get_api_key", return_value="fake-key"),
        patch("services.gemini_client.time.sleep"),
        patch("services.gemini_client.genai.Client", return_value=mock_client),
    ):
        result = generate_advice_plan(sample_profile, sample_report)

    assert result.is_fallback is True
    assert result.banner_message == FALLBACK_BANNERS["api_failed"]
    assert mock_client.models.generate_content.call_count == 2  # initial + 1 retry


def test_invalid_gemini_json_returns_specific_banner(
    sample_profile: HouseholdProfile,
    sample_report: AirQualityReport,
) -> None:
    bad_response = MagicMock()
    bad_response.text = '{"headline": "Too short"}'
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = bad_response

    with (
        patch("services.gemini_client.get_api_key", return_value="fake-key"),
        patch("services.gemini_client.genai.Client", return_value=mock_client),
    ):
        result = generate_advice_plan(sample_profile, sample_report)

    assert result.is_fallback is True
    assert result.banner_message == FALLBACK_BANNERS["invalid_data"]


def test_valid_gemini_response_wraps_user_data_and_succeeds(
    sample_profile: HouseholdProfile,
    sample_report: AirQualityReport,
    sample_plan_dict: dict[str, Any],
) -> None:
    ok_response = MagicMock()
    ok_response.text = json.dumps(sample_plan_dict)
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = ok_response

    with (
        patch("services.gemini_client.get_api_key", return_value="fake-key"),
        patch("services.gemini_client.genai.Client", return_value=mock_client),
    ):
        result = generate_advice_plan(sample_profile, sample_report, refinement_note="newborn baby")

    assert result.is_fallback is False
    assert result.banner_message is None
    assert result.plan.headline == sample_plan_dict["headline"]
    call_kwargs = mock_client.models.generate_content.call_args.kwargs
    assert "<USER_DATA>" in call_kwargs["contents"]
    assert "newborn baby" in call_kwargs["contents"]
    assert "newborn baby" not in call_kwargs["config"].system_instruction


def test_gemini_failures_are_not_cached(
    sample_profile: HouseholdProfile,
    sample_report: AirQualityReport,
    sample_plan_dict: dict[str, Any],
) -> None:
    failing_client = MagicMock()
    failing_client.models.generate_content.side_effect = RuntimeError("transient outage")

    with (
        patch("services.gemini_client.get_api_key", return_value="fake-key"),
        patch("services.gemini_client.time.sleep"),
        patch("services.gemini_client.genai.Client", return_value=failing_client),
    ):
        first = generate_advice_plan(sample_profile, sample_report)
    assert first.is_fallback is True

    ok_response = MagicMock()
    ok_response.text = json.dumps(sample_plan_dict)
    ok_client = MagicMock()
    ok_client.models.generate_content.return_value = ok_response

    with (
        patch("services.gemini_client.get_api_key", return_value="fake-key"),
        patch("services.gemini_client.genai.Client", return_value=ok_client),
    ):
        second = generate_advice_plan(sample_profile, sample_report)
    assert second.is_fallback is False
    assert second.banner_message is None


def test_explain_choice_impact_live_and_fallback() -> None:
    estimate = compute_impact(ImpactKey.CAR_TO_METRO_OR_BUS, round_trip_km=20.0)

    with patch("services.gemini_client.get_api_key", return_value=None):
        text, banner = explain_choice_impact(estimate, "Delhi")
    assert banner == FALLBACK_BANNERS["no_api_key"]
    assert "52.8" in text

    ok_resp = MagicMock()
    ok_resp.text = json.dumps(
        {"explanation": "Switching cuts your monthly estimate from 61.6 to 8.8 kg CO2e/month."}
    )
    ok_client = MagicMock()
    ok_client.models.generate_content.return_value = ok_resp
    with (
        patch("services.gemini_client.get_api_key", return_value="fake-key"),
        patch("services.gemini_client.genai.Client", return_value=ok_client),
    ):
        live_text, live_banner = explain_choice_impact(estimate, "Delhi")
    assert live_banner is None
    assert "61.6" in live_text


def test_get_model_name_defaults_to_confirmed_model_and_honors_env() -> None:
    with (
        patch("services.gemini_client.load_dotenv"),
        patch("services.gemini_client.os.getenv", return_value=""),
    ):
        assert get_model_name() == DEFAULT_GEMINI_MODEL == "gemini-3.5-flash"

    with (
        patch("services.gemini_client.load_dotenv"),
        patch("services.gemini_client.os.getenv", return_value="gemini-3.5-flash-lite"),
    ):
        assert get_model_name() == "gemini-3.5-flash-lite"
