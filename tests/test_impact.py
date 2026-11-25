"""Unit tests for the deterministic Impact Engine."""

from __future__ import annotations

import pytest

from services.impact import (
    BIOMASS_COOKING_CO2E_KG_PER_MONTH,
    LPG_OR_INDUCTION_CO2E_KG_PER_MONTH,
    SOURCE_NOTES,
    compute_impact,
    resolve_impact,
)
from services.validators import ImpactKey


def test_car_to_metro_or_bus_exact_math() -> None:
    # 20 km/day * 22 days = 440 km/month; 440 * 0.140 = 61.6; 440 * 0.020 = 8.8; delta = -52.8
    est = compute_impact(ImpactKey.CAR_TO_METRO_OR_BUS, round_trip_km=20.0)
    assert est.before_value == 61.6
    assert est.after_value == 8.8
    assert est.delta_value == -52.8
    assert "estimate" in est.summary_text.lower()


def test_car_to_carpool_exact_math() -> None:
    est = compute_impact(ImpactKey.CAR_TO_CARPOOL, round_trip_km=20.0)
    assert est.before_value == 61.6
    assert est.after_value == 20.5
    assert est.delta_value == -41.1


def test_two_wheeler_to_ev_or_walk_exact_math() -> None:
    # 440 * 0.0368 = 16.2; 440 * 0.012 = 5.3; delta = -10.9
    est = compute_impact(ImpactKey.TWO_WHEELER_TO_EV_OR_WALK, round_trip_km=20.0)
    assert est.before_value == 16.2
    assert est.after_value == 5.3
    assert est.delta_value == -10.9


def test_biomass_to_lpg_or_induction_exact_math() -> None:
    est = compute_impact(ImpactKey.BIOMASS_TO_LPG_OR_INDUCTION)
    assert est.before_value == BIOMASS_COOKING_CO2E_KG_PER_MONTH
    assert est.after_value == LPG_OR_INDUCTION_CO2E_KG_PER_MONTH
    assert est.delta_value == -135.0


@pytest.mark.parametrize(
    ("key", "expected_delta"),
    [
        (ImpactKey.N95_MASK_OUTDOORS, -75.0),
        (ImpactKey.PURIFIER_IN_BEDROOM, -55.0),
        (ImpactKey.SEAL_WINDOWS_DURING_PEAK_HOURS, -30.0),
        (ImpactKey.SHIFT_EXERCISE_TO_LOW_AQI_HOURS, -35.0),
    ],
)
def test_exposure_reduction_choices(key: ImpactKey, expected_delta: float) -> None:
    est = compute_impact(key)
    assert est.before_value == 100.0
    assert est.delta_value == expected_delta
    assert est.after_value == round(100.0 + expected_delta, 1)
    assert "estimate" in est.summary_text.lower()


def test_unknown_and_missing_impact_key_returns_none() -> None:
    assert resolve_impact(None) is None
    assert resolve_impact("") is None
    assert resolve_impact("invented_metric_key") is None
    assert resolve_impact("car_to_carpool") is not None


def test_invalid_distance_raises() -> None:
    with pytest.raises(ValueError):
        compute_impact(ImpactKey.CAR_TO_CARPOOL, round_trip_km=0.0)


def test_source_notes_present() -> None:
    assert len(SOURCE_NOTES) >= 10
    for note in SOURCE_NOTES.values():
        assert len(note.strip()) > 15
