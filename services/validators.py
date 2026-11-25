"""Input sanitization and Pydantic data models for BreatheLine."""

from __future__ import annotations

import re
import unicodedata
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator

from config import MAX_FREE_TEXT_LENGTH

_SCRIPT_BLOCK_RE = re.compile(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", re.IGNORECASE | re.DOTALL)
_HTML_TAG_RE = re.compile(r"<[^>]+>")
_SQL_COMMENT_RE = re.compile(r"(--|/\*|\*/)")
_FORBIDDEN_CHARS_RE = re.compile(r"[<>{}`\x00-\x1f\x7f-\x9f]")
_MULTI_SPACE_RE = re.compile(r"\s+")
_ALLOWED_PUNCTUATION: frozenset[str] = frozenset(".,'?!():;/-+&")


class HomeType(StrEnum):
    """Supported dwelling types."""

    APARTMENT = "Apartment"
    INDEPENDENT_HOUSE = "Independent house"


class CommuteMode(StrEnum):
    """Supported primary daily commute modes."""

    CAR = "Petrol/diesel car"
    TWO_WHEELER = "Petrol two-wheeler"
    METRO_OR_BUS = "Metro or bus"
    CARPOOL = "Carpool"
    EV_OR_WALK = "EV, cycle, or walk"
    WORK_FROM_HOME = "Work from home"


class CookingFuel(StrEnum):
    """Supported household cooking fuels."""

    LPG = "LPG cylinder / PNG"
    INDUCTION = "Electric induction"
    BIOMASS = "Firewood / biomass / coal"


class ImpactKey(StrEnum):
    """Fixed enum of choices supported by the Impact Engine."""

    CAR_TO_METRO_OR_BUS = "car_to_metro_or_bus"
    CAR_TO_CARPOOL = "car_to_carpool"
    TWO_WHEELER_TO_EV_OR_WALK = "two_wheeler_to_ev_or_walk"
    BIOMASS_TO_LPG_OR_INDUCTION = "biomass_to_lpg_or_induction"
    N95_MASK_OUTDOORS = "n95_mask_outdoors"
    PURIFIER_IN_BEDROOM = "purifier_in_bedroom"
    SEAL_WINDOWS_DURING_PEAK_HOURS = "seal_windows_during_peak_hours"
    SHIFT_EXERCISE_TO_LOW_AQI_HOURS = "shift_exercise_to_low_aqi_hours"


class AdviceCategory(StrEnum):
    """Categories corresponding to the four plan tabs."""

    DAILY_ROUTINE = "Daily routine"
    INDOOR_AIR = "Indoor air"
    SUSTAINABLE_ALTERNATIVES = "Sustainable alternatives"
    COMMUNITY_ACTIONS = "Community actions"


def _is_allowed_char(char: str) -> bool:
    """Return True if char is a Unicode letter, combining mark, digit, space, or punctuation."""
    if char in _ALLOWED_PUNCTUATION:
        return True
    category = unicodedata.category(char)
    return category[0] in ("L", "M", "N") or category == "Zs"


def sanitize_input(
    raw_text: str,
    max_length: int = MAX_FREE_TEXT_LENGTH,
    *,
    allow_empty: bool = False,
) -> str:
    """Sanitize free-text user input while preserving Unicode/Indic text and ordinary English words.

    Strips script blocks, HTML tags, control characters, angle/curly braces, backticks,
    and SQL comment tokens. Rejects empty output unless ``allow_empty=True``.
    """
    if not isinstance(raw_text, str):
        raise ValueError("Input must be text.")

    cleaned = _SCRIPT_BLOCK_RE.sub(" ", raw_text)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)
    cleaned = _SQL_COMMENT_RE.sub(" ", cleaned)
    cleaned = _FORBIDDEN_CHARS_RE.sub(" ", cleaned)
    cleaned = "".join(ch for ch in cleaned if _is_allowed_char(ch))
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned).strip()

    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length].strip()

    if not cleaned and not allow_empty:
        raise ValueError("Please enter valid text using letters, numbers, or basic punctuation.")

    return cleaned


class HouseholdProfile(BaseModel):
    """Validated household context submitted by the user."""

    city: str = Field(..., min_length=1, max_length=MAX_FREE_TEXT_LENGTH)
    has_kids: bool = False
    has_elderly: bool = False
    has_breathing_sensitivity: bool = False
    home_type: HomeType = HomeType.APARTMENT
    commute_mode: CommuteMode = CommuteMode.CAR
    cooking_fuel: CookingFuel = CookingFuel.LPG
    has_air_purifier: bool = False
    works_outdoors: bool = False
    routine_notes: str = Field(default="", max_length=MAX_FREE_TEXT_LENGTH)

    @field_validator("city")
    @classmethod
    def _validate_city(cls, value: str) -> str:
        return sanitize_input(value, max_length=MAX_FREE_TEXT_LENGTH, allow_empty=False)

    @field_validator("routine_notes")
    @classmethod
    def _validate_routine_notes(cls, value: str) -> str:
        return sanitize_input(value, max_length=MAX_FREE_TEXT_LENGTH, allow_empty=True)

    def has_vulnerable_members(self) -> bool:
        """Return True if any sensitive household group is selected."""
        return self.has_kids or self.has_elderly or self.has_breathing_sensitivity


class AdviceItem(BaseModel):
    """Single actionable step returned by Gemini or offline templates."""

    title: str = Field(..., min_length=3, max_length=120)
    detail: str = Field(..., min_length=8, max_length=360)
    time_window: str = Field(default="Anytime", max_length=60)
    impact_key: str | None = Field(default=None, max_length=64)


class AdvicePlan(BaseModel):
    """Structured four-tab air-quality action plan validated with Pydantic."""

    headline: str = Field(..., min_length=5, max_length=180)
    safety_note: str = Field(..., min_length=10, max_length=320)
    daily_routine: list[AdviceItem] = Field(..., min_length=1, max_length=6)
    indoor_air: list[AdviceItem] = Field(..., min_length=1, max_length=6)
    sustainable_alternatives: list[AdviceItem] = Field(..., min_length=1, max_length=6)
    community_actions: list[AdviceItem] = Field(..., min_length=1, max_length=6)


class ChoiceExplanation(BaseModel):
    """Short plain-language explanation for a Choice Simulator result."""

    explanation: str = Field(..., min_length=15, max_length=450)
