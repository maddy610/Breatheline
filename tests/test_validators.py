"""Tests for input sanitization and Pydantic validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from services.validators import AdvicePlan, HouseholdProfile, sanitize_input


def test_sanitize_strips_script_and_html_tags() -> None:
    cleaned = sanitize_input("<script>alert('xss')</script>Delhi <b>NCR</b>")
    assert "script" not in cleaned.lower()
    assert "alert" not in cleaned.lower()
    assert "<" not in cleaned and ">" not in cleaned
    assert cleaned == "Delhi NCR"


def test_sanitize_strips_sql_comments_and_braces_backticks() -> None:
    cleaned = sanitize_input("Noida -- comment /* block */ {bad} `cmd`")
    assert "--" not in cleaned
    assert "/*" not in cleaned and "*/" not in cleaned
    assert "{" not in cleaned and "`" not in cleaned
    assert cleaned == "Noida comment block bad cmd"


def test_sanitize_preserves_ordinary_english_words() -> None:
    text = "Please select a route so I can drop kids at school"
    assert sanitize_input(text) == text


def test_sanitize_preserves_hindi_and_tamil_text() -> None:
    hindi = "दिल्ली में सुबह स्मॉग है"
    tamil = "சென்னை காற்று தரம்"
    assert sanitize_input(hindi) == hindi
    assert sanitize_input(tamil) == tamil


def test_sanitize_rejects_empty_after_cleaning() -> None:
    with pytest.raises(ValueError):
        sanitize_input("   <script>x</script> -- {} ` `  ")


def test_sanitize_truncates_to_max_length() -> None:
    long_text = "a" * 150
    assert len(sanitize_input(long_text)) == 100


def test_sanitize_rejects_non_string() -> None:
    with pytest.raises(ValueError):
        sanitize_input(12345)  # type: ignore[arg-type]


def test_household_profile_validation_and_vulnerable_flag(sample_profile: HouseholdProfile) -> None:
    assert sample_profile.has_vulnerable_members() is True
    healthy = sample_profile.model_copy(
        update={"has_kids": False, "has_elderly": False, "has_breathing_sensitivity": False}
    )
    assert healthy.has_vulnerable_members() is False


def test_advice_plan_rejects_missing_or_empty_sections(sample_plan_dict: dict[str, object]) -> None:
    bad_payload = dict(sample_plan_dict)
    bad_payload["daily_routine"] = []
    with pytest.raises(ValidationError):
        AdvicePlan.model_validate(bad_payload)

    missing_payload = dict(sample_plan_dict)
    del missing_payload["headline"]
    with pytest.raises(ValidationError):
        AdvicePlan.model_validate(missing_payload)
