"""Tests for offline templates, checklist progress, exports, and Plotly chart builders."""

from __future__ import annotations

import csv
import io

from services.air_data import AirQualityReport
from services.charts import (
    build_aqi_band_table,
    build_aqi_gauge_figure,
    build_particulate_bar_figure,
    build_particulate_table,
)
from services.fallback import load_fallback_plan
from services.planner import (
    build_checklist_items,
    build_csv_export,
    build_ics_export,
    build_markdown_export,
    compute_checklist_progress,
)
from services.validators import AdvicePlan, HouseholdProfile


def test_fallback_templates_load_for_severe_and_moderate() -> None:
    severe = load_fallback_plan(340, has_vulnerable_members=True)
    moderate = load_fallback_plan(90, has_vulnerable_members=False)
    assert "high-smog" in severe.headline.lower()
    assert "moderate" in moderate.headline.lower()
    assert "doctor" in severe.safety_note.lower()


def test_checklist_items_and_progress(sample_plan: AdvicePlan) -> None:
    items = build_checklist_items(sample_plan, round_trip_km=20.0)
    assert len(items) == 4
    assert items[0].item_id == "chk_0_0"
    assert items[-1].impact_summary == "Qualitative only"

    done, total, frac = compute_checklist_progress(items, {"chk_0_0": True, "chk_1_0": True})
    assert (done, total, frac) == (2, 4, 0.5)
    assert compute_checklist_progress([], {}) == (0, 0, 0.0)


def test_markdown_csv_and_ics_exports(
    sample_profile: HouseholdProfile,
    sample_report: AirQualityReport,
    sample_plan: AdvicePlan,
) -> None:
    items = build_checklist_items(sample_plan, round_trip_km=20.0)
    checked = {"chk_0_0": True}

    md = build_markdown_export(sample_profile, sample_report, sample_plan)
    assert "BreatheLine Action Plan" in md
    assert "CPCB AQI 267" in md
    assert "Not medical advice" in md
    assert "Open-Meteo" in md

    csv_text = build_csv_export(items, checked)
    rows = list(csv.reader(io.StringIO(csv_text)))
    assert rows[0][0] == "Category"
    assert rows[1][4] == "Yes"
    assert rows[2][4] == "No"

    ics = build_ics_export("Delhi", items)
    assert "BEGIN:VCALENDAR" in ics
    assert "RRULE:FREQ=DAILY" in ics
    assert "Check AQI before the school run" in ics
    assert "END:VCALENDAR" in ics


def test_chart_and_table_builders(sample_report: AirQualityReport) -> None:
    gauge = build_aqi_gauge_figure(sample_report)
    assert len(gauge.data) == 1
    band_rows = build_aqi_band_table(sample_report)
    assert len(band_rows) == 6
    assert any(r["Status"] == "Current" and r["CPCB Band"] == "Poor" for r in band_rows)

    bars = build_particulate_bar_figure(sample_report)
    assert len(bars.data) == 3
    bar_rows = build_particulate_table(sample_report)
    assert len(bar_rows) == 2
