"""Offline fallback loader reading static, honest advice templates from templates/*.json."""

from __future__ import annotations

import json
from pathlib import Path

from config import SEVERE_AQI_THRESHOLD
from services.validators import AdvicePlan

TEMPLATES_DIR: Path = Path(__file__).resolve().parent.parent / "templates"


def load_fallback_plan(cpcb_aqi: int, *, has_vulnerable_members: bool = False) -> AdvicePlan:
    """Load and validate an offline JSON template matched to the current CPCB AQI band."""
    filename = "severe_smog.json" if cpcb_aqi >= SEVERE_AQI_THRESHOLD else "moderate_air.json"
    template_path = TEMPLATES_DIR / filename
    raw_data = json.loads(template_path.read_text(encoding="utf-8"))
    plan = AdvicePlan.model_validate(raw_data)

    if has_vulnerable_members and "doctor" not in plan.safety_note.lower():
        updated_note = (
            f"{plan.safety_note} For children, older adults, or breathing conditions, "
            "consult a doctor promptly if symptoms occur."
        )
        return plan.model_copy(update={"safety_note": updated_note[:320]})

    return plan
