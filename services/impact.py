"""Pure, unit-tested Impact Engine computing CO2e and PM2.5 exposure estimates."""

from __future__ import annotations

from dataclasses import dataclass

from services.impact_specs import (
    BASELINE_EXPOSURE_PCT,
    BIOMASS_COOKING_CO2E_KG_PER_MONTH,
    DEFAULT_ROUND_TRIP_KM,
    EXPOSURE_SPECS,
    LPG_OR_INDUCTION_CO2E_KG_PER_MONTH,
    MAX_ROUND_TRIP_KM,
    MIN_ROUND_TRIP_KM,
    SIMULATOR_SCENARIOS,
    SOURCE_NOTES,
    TRANSPORT_SPECS,
    WORKDAYS_PER_MONTH,
    ExposureSpec,
    SimulatorScenario,
)
from services.validators import ImpactKey

__all__ = [
    "BIOMASS_COOKING_CO2E_KG_PER_MONTH",
    "DEFAULT_ROUND_TRIP_KM",
    "LPG_OR_INDUCTION_CO2E_KG_PER_MONTH",
    "MAX_ROUND_TRIP_KM",
    "MIN_ROUND_TRIP_KM",
    "SIMULATOR_SCENARIOS",
    "SOURCE_NOTES",
    "ImpactEstimate",
    "SimulatorScenario",
    "compute_impact",
    "resolve_impact",
]


@dataclass(frozen=True)
class ImpactEstimate:
    """Computed, deterministic impact estimate for a single household choice."""

    impact_key: ImpactKey
    label: str
    metric_kind: str
    before_value: float
    after_value: float
    delta_value: float
    unit: str
    summary_text: str
    formula_text: str
    assumptions: tuple[str, ...]
    source_note: str


@dataclass(frozen=True)
class _Co2eCalculation:
    """Grouped parameters for building a monthly CO2e ImpactEstimate."""

    impact_key: ImpactKey
    label: str
    before_kg: float
    after_kg: float
    formula_text: str
    assumptions: tuple[str, ...]
    source_note: str


def _clamp_distance(round_trip_km: float) -> float:
    """Validate and bound daily round-trip commute distance."""
    if round_trip_km <= 0:
        raise ValueError("Daily round-trip distance must be positive.")
    return round(min(MAX_ROUND_TRIP_KM, max(MIN_ROUND_TRIP_KM, float(round_trip_km))), 1)


def _build_co2e_estimate(calc: _Co2eCalculation) -> ImpactEstimate:
    """Build a monthly CO2e ImpactEstimate with consistent rounding and labels."""
    before_r = round(calc.before_kg, 1)
    after_r = round(calc.after_kg, 1)
    delta_r = round(after_r - before_r, 1)
    saved = round(abs(delta_r), 1)
    return ImpactEstimate(
        impact_key=calc.impact_key,
        label=calc.label,
        metric_kind="co2e_kg_per_month",
        before_value=before_r,
        after_value=after_r,
        delta_value=delta_r,
        unit="kg CO2e/month",
        summary_text=f"Saves ~{saved} kg CO2e/month (estimate)",
        formula_text=calc.formula_text,
        assumptions=calc.assumptions,
        source_note=calc.source_note,
    )


def _build_exposure_estimate(impact_key: ImpactKey, spec: ExposureSpec) -> ImpactEstimate:
    """Build a personal PM2.5 exposure % change ImpactEstimate."""
    after_pct = round(BASELINE_EXPOSURE_PCT - spec.reduction_pct, 1)
    delta_pct = round(-spec.reduction_pct, 1)
    pct_int = int(round(spec.reduction_pct))
    return ImpactEstimate(
        impact_key=impact_key,
        label=spec.label,
        metric_kind="pm25_exposure_pct",
        before_value=BASELINE_EXPOSURE_PCT,
        after_value=after_pct,
        delta_value=delta_pct,
        unit="% of baseline PM2.5 exposure",
        summary_text=f"Cuts personal PM2.5 exposure by ~{pct_int}% (estimate)",
        formula_text=spec.formula,
        assumptions=spec.assumptions,
        source_note=spec.source_note,
    )


def _compute_transport_impact(impact_key: ImpactKey, km: float) -> ImpactEstimate:
    """Compute monthly CO2e reduction estimates for transport mode switches."""
    monthly_km = km * WORKDAYS_PER_MONTH
    spec = TRANSPORT_SPECS[impact_key]
    formula = (
        f"({km} km/day x {WORKDAYS_PER_MONTH} days) x "
        f"({spec.before_factor:.4f} - {spec.after_factor:.4f}) kg CO2e/km"
    )
    return _build_co2e_estimate(
        _Co2eCalculation(
            impact_key=impact_key,
            label=spec.label,
            before_kg=monthly_km * spec.before_factor,
            after_kg=monthly_km * spec.after_factor,
            formula_text=formula,
            assumptions=(
                f"{km} km round-trip commute, {WORKDAYS_PER_MONTH} workdays/month.",
                spec.mode_note,
            ),
            source_note=spec.source_note,
        )
    )


def _compute_cooking_impact() -> ImpactEstimate:
    """Compute monthly CO2e reduction for switching from biomass to LPG or induction."""
    return _build_co2e_estimate(
        _Co2eCalculation(
            impact_key=ImpactKey.BIOMASS_TO_LPG_OR_INDUCTION,
            label="Biomass stove to LPG or induction",
            before_kg=BIOMASS_COOKING_CO2E_KG_PER_MONTH,
            after_kg=LPG_OR_INDUCTION_CO2E_KG_PER_MONTH,
            formula_text=(
                f"{BIOMASS_COOKING_CO2E_KG_PER_MONTH} - "
                f"{LPG_OR_INDUCTION_CO2E_KG_PER_MONTH} kg CO2e/month"
            ),
            assumptions=(
                "Household of 4-5 cooking daily.",
                "Biomass estimate includes non-renewable wood harvesting and black carbon.",
            ),
            source_note=(
                f"{SOURCE_NOTES['BIOMASS_COOKING_CO2E_KG_PER_MONTH']} "
                f"{SOURCE_NOTES['LPG_OR_INDUCTION_CO2E_KG_PER_MONTH']}"
            ),
        )
    )


def compute_impact(
    impact_key: ImpactKey,
    round_trip_km: float = DEFAULT_ROUND_TRIP_KM,
) -> ImpactEstimate:
    """Compute a deterministic CO2e or PM2.5 exposure estimate for a supported choice.

    Args:
        impact_key: Supported ``ImpactKey`` enum member.
        round_trip_km: Daily round-trip commute distance in km (used for transport choices).

    Returns:
        Computed ``ImpactEstimate`` with formula, assumptions, and source citation.

    Raises:
        ValueError: If ``round_trip_km`` is not positive.
    """
    km = _clamp_distance(round_trip_km)
    if impact_key in TRANSPORT_SPECS:
        return _compute_transport_impact(impact_key, km)
    if impact_key == ImpactKey.BIOMASS_TO_LPG_OR_INDUCTION:
        return _compute_cooking_impact()
    return _build_exposure_estimate(impact_key, EXPOSURE_SPECS[impact_key])


def resolve_impact(
    raw_key: str | None,
    round_trip_km: float = DEFAULT_ROUND_TRIP_KM,
) -> ImpactEstimate | None:
    """Resolve an AI-returned impact_key string; returns None ('qualitative only') if unknown.

    Args:
        raw_key: Raw ``impact_key`` value from Gemini or a template, or ``None``.
        round_trip_km: Daily round-trip commute distance in km.

    Returns:
        ``ImpactEstimate`` when ``raw_key`` matches ``ImpactKey``, else ``None``.
    """
    if not raw_key:
        return None
    try:
        key = ImpactKey(raw_key.strip())
    except ValueError:
        return None
    return compute_impact(key, round_trip_km=round_trip_km)
