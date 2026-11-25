"""Pure, unit-tested Impact Engine computing CO2e and PM2.5 exposure estimates."""

from __future__ import annotations

from dataclasses import dataclass

from services.validators import ImpactKey

# Named constants with documented sources (see README.md for full citations).
WORKDAYS_PER_MONTH: int = 22
DEFAULT_ROUND_TRIP_KM: float = 20.0
MIN_ROUND_TRIP_KM: float = 2.0
MAX_ROUND_TRIP_KM: float = 100.0

CAR_CO2E_KG_PER_KM: float = 0.140
TWO_WHEELER_CO2E_KG_PER_KM: float = 0.0368
METRO_OR_BUS_CO2E_KG_PER_PKM: float = 0.020
CARPOOL_OCCUPANCY: int = 3
EV_OR_WALK_CO2E_KG_PER_KM: float = 0.012

BIOMASS_COOKING_CO2E_KG_PER_MONTH: float = 180.0
LPG_OR_INDUCTION_CO2E_KG_PER_MONTH: float = 45.0

N95_REAL_WORLD_REDUCTION_PCT: float = 75.0
BEDROOM_HEPA_REDUCTION_PCT: float = 55.0
SEAL_WINDOWS_PEAK_REDUCTION_PCT: float = 30.0
SHIFT_EXERCISE_LOW_AQI_REDUCTION_PCT: float = 35.0

BASELINE_EXPOSURE_PCT: float = 100.0

SOURCE_NOTES: dict[str, str] = {
    "CAR_CO2E_KG_PER_KM": (
        "India GHG Program / WRI India Road Transport Emission Factors: petrol hatchback "
        "(1,000-1,400 cc) ~0.127-0.140 kg CO2/km including 10% real-world uplift."
    ),
    "TWO_WHEELER_CO2E_KG_PER_KM": (
        "India GHG Program / WRI India Road Transport Emission Factors: petrol scooter "
        "(<110 cc) ~0.0368 kg CO2/km including 10% real-world uplift."
    ),
    "METRO_OR_BUS_CO2E_KG_PER_PKM": (
        "Approximate blend of Indian city bus (~0.015 kg CO2/pkm, India GHG Program) and "
        "urban metro rail (~0.025 kg CO2e/pkm, CEA grid-adjusted LCA)."
    ),
    "CARPOOL_OCCUPANCY": "Approximate 3-commuter shared carpool occupancy.",
    "EV_OR_WALK_CO2E_KG_PER_KM": (
        "Approximate blend of electric two-wheeler on India grid (~0.018 kg CO2e/km, "
        "CEA grid factor) and zero-tailpipe walking/cycling."
    ),
    "BIOMASS_COOKING_CO2E_KG_PER_MONTH": (
        "Approximate household monthly CO2e (150-300+ kg range) for traditional fuelwood "
        "chulha including non-renewable biomass and black carbon (CEEW / residential LCA)."
    ),
    "LPG_OR_INDUCTION_CO2E_KG_PER_MONTH": (
        "Approximate midpoint of monthly household LPG (~52 kg CO2e) and electric induction "
        "(~35 kg CO2e on Indian grid) cooking emissions (CEEW / IEEFA)."
    ),
    "N95_REAL_WORLD_REDUCTION_PCT": (
        "Approximate real-world outdoor PM2.5 reduction (~75%) for a well-fitted N95/FFP2 "
        "mask vs >=95% filter media efficiency, accounting for facial seal leakage (NIOSH / AIIMS)."
    ),
    "BEDROOM_HEPA_REDUCTION_PCT": (
        "Approximate overnight/bedroom PM2.5 reduction (~55%) from a correctly sized true "
        "HEPA purifier in a closed room (NIST CONTAM Delhi indoor exposure modelling)."
    ),
    "SEAL_WINDOWS_PEAK_REDUCTION_PCT": (
        "Approximate indoor PM2.5 infiltration reduction (~30%) from closing windows and "
        "draft gaps during peak morning/evening smog hours."
    ),
    "SHIFT_EXERCISE_LOW_AQI_REDUCTION_PCT": (
        "Approximate personal inhaled PM2.5 dose reduction (~35%) by shifting vigorous "
        "exercise out of peak inversion hours to afternoon windows or indoors."
    ),
}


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
class SimulatorScenario:
    """Selectable before/after scenario for the interactive Choice Simulator."""

    current_choice: str
    alternative_choice: str
    impact_key: ImpactKey
    uses_commute_distance: bool


SIMULATOR_SCENARIOS: tuple[SimulatorScenario, ...] = (
    SimulatorScenario(
        current_choice="Solo petrol/diesel car commute",
        alternative_choice="Metro or city bus",
        impact_key=ImpactKey.CAR_TO_METRO_OR_BUS,
        uses_commute_distance=True,
    ),
    SimulatorScenario(
        current_choice="Solo petrol/diesel car commute",
        alternative_choice="3-person office or school carpool",
        impact_key=ImpactKey.CAR_TO_CARPOOL,
        uses_commute_distance=True,
    ),
    SimulatorScenario(
        current_choice="Petrol two-wheeler commute",
        alternative_choice="Electric two-wheeler, cycle, or walk",
        impact_key=ImpactKey.TWO_WHEELER_TO_EV_OR_WALK,
        uses_commute_distance=True,
    ),
    SimulatorScenario(
        current_choice="Firewood / biomass stove",
        alternative_choice="LPG or electric induction",
        impact_key=ImpactKey.BIOMASS_TO_LPG_OR_INDUCTION,
        uses_commute_distance=False,
    ),
    SimulatorScenario(
        current_choice="Unmasked outdoor commute in smog",
        alternative_choice="Well-fitted N95/FFP2 mask outdoors",
        impact_key=ImpactKey.N95_MASK_OUTDOORS,
        uses_commute_distance=False,
    ),
    SimulatorScenario(
        current_choice="Unfiltered bedroom overnight",
        alternative_choice="True HEPA purifier in closed bedroom",
        impact_key=ImpactKey.PURIFIER_IN_BEDROOM,
        uses_commute_distance=False,
    ),
    SimulatorScenario(
        current_choice="Windows open during peak morning/evening smog",
        alternative_choice="Seal windows during peak hours, air out midday",
        impact_key=ImpactKey.SEAL_WINDOWS_DURING_PEAK_HOURS,
        uses_commute_distance=False,
    ),
    SimulatorScenario(
        current_choice="Early-morning outdoor jog in winter inversion",
        alternative_choice="Shift exercise to afternoon or indoors",
        impact_key=ImpactKey.SHIFT_EXERCISE_TO_LOW_AQI_HOURS,
        uses_commute_distance=False,
    ),
)


def _clamp_distance(round_trip_km: float) -> float:
    """Validate and bound daily round-trip commute distance."""
    if round_trip_km <= 0:
        raise ValueError("Daily round-trip distance must be positive.")
    return round(min(MAX_ROUND_TRIP_KM, max(MIN_ROUND_TRIP_KM, float(round_trip_km))), 1)


def _build_co2e_estimate(
    impact_key: ImpactKey,
    label: str,
    before_kg: float,
    after_kg: float,
    formula_text: str,
    assumptions: tuple[str, ...],
    source_note: str,
) -> ImpactEstimate:
    """Build a monthly CO2e ImpactEstimate with consistent rounding and labels."""
    before_r = round(before_kg, 1)
    after_r = round(after_kg, 1)
    delta_r = round(after_r - before_r, 1)
    saved = round(abs(delta_r), 1)
    return ImpactEstimate(
        impact_key=impact_key,
        label=label,
        metric_kind="co2e_kg_per_month",
        before_value=before_r,
        after_value=after_r,
        delta_value=delta_r,
        unit="kg CO2e/month",
        summary_text=f"Saves ~{saved} kg CO2e/month (estimate)",
        formula_text=formula_text,
        assumptions=assumptions,
        source_note=source_note,
    )


def _build_exposure_estimate(
    impact_key: ImpactKey,
    label: str,
    reduction_pct: float,
    formula_text: str,
    assumptions: tuple[str, ...],
    source_note: str,
) -> ImpactEstimate:
    """Build a personal PM2.5 exposure % change ImpactEstimate."""
    after_pct = round(BASELINE_EXPOSURE_PCT - reduction_pct, 1)
    delta_pct = round(-reduction_pct, 1)
    return ImpactEstimate(
        impact_key=impact_key,
        label=label,
        metric_kind="pm25_exposure_pct",
        before_value=BASELINE_EXPOSURE_PCT,
        after_value=after_pct,
        delta_value=delta_pct,
        unit="% of baseline PM2.5 exposure",
        summary_text=f"Cuts personal PM2.5 exposure by ~{int(round(reduction_pct))}% (estimate)",
        formula_text=formula_text,
        assumptions=assumptions,
        source_note=source_note,
    )


def compute_impact(
    impact_key: ImpactKey,
    round_trip_km: float = DEFAULT_ROUND_TRIP_KM,
) -> ImpactEstimate:
    """Compute a deterministic CO2e or PM2.5 exposure estimate for a supported choice."""
    km = _clamp_distance(round_trip_km)
    if impact_key in (
        ImpactKey.CAR_TO_METRO_OR_BUS,
        ImpactKey.CAR_TO_CARPOOL,
        ImpactKey.TWO_WHEELER_TO_EV_OR_WALK,
    ):
        return _compute_transport_impact(impact_key, km)
    if impact_key == ImpactKey.BIOMASS_TO_LPG_OR_INDUCTION:
        return _build_co2e_estimate(
            impact_key,
            "Biomass stove to LPG or induction",
            BIOMASS_COOKING_CO2E_KG_PER_MONTH,
            LPG_OR_INDUCTION_CO2E_KG_PER_MONTH,
            (
                f"{BIOMASS_COOKING_CO2E_KG_PER_MONTH} - "
                f"{LPG_OR_INDUCTION_CO2E_KG_PER_MONTH} kg CO2e/month"
            ),
            (
                "Household of 4-5 cooking daily.",
                "Biomass estimate includes non-renewable wood harvesting and black carbon.",
            ),
            (
                f"{SOURCE_NOTES['BIOMASS_COOKING_CO2E_KG_PER_MONTH']} "
                f"{SOURCE_NOTES['LPG_OR_INDUCTION_CO2E_KG_PER_MONTH']}"
            ),
        )
    return _compute_exposure_impact(impact_key)


_TRANSPORT_SPECS: dict[ImpactKey, tuple[str, float, float, str, str]] = {
    ImpactKey.CAR_TO_METRO_OR_BUS: (
        "Car to metro or bus",
        CAR_CO2E_KG_PER_KM,
        METRO_OR_BUS_CO2E_KG_PER_PKM,
        (
            f"Petrol hatchback ({CAR_CO2E_KG_PER_KM} kg/km) -> "
            f"metro/bus ({METRO_OR_BUS_CO2E_KG_PER_PKM} kg/pkm)."
        ),
        f"{SOURCE_NOTES['CAR_CO2E_KG_PER_KM']} {SOURCE_NOTES['METRO_OR_BUS_CO2E_KG_PER_PKM']}",
    ),
    ImpactKey.CAR_TO_CARPOOL: (
        "Solo car to 3-person carpool",
        CAR_CO2E_KG_PER_KM,
        CAR_CO2E_KG_PER_KM / CARPOOL_OCCUPANCY,
        f"Petrol car emissions split across {CARPOOL_OCCUPANCY} commuters.",
        f"{SOURCE_NOTES['CAR_CO2E_KG_PER_KM']} {SOURCE_NOTES['CARPOOL_OCCUPANCY']}",
    ),
    ImpactKey.TWO_WHEELER_TO_EV_OR_WALK: (
        "Petrol two-wheeler to EV, cycle, or walk",
        TWO_WHEELER_CO2E_KG_PER_KM,
        EV_OR_WALK_CO2E_KG_PER_KM,
        (
            f"Petrol scooter ({TWO_WHEELER_CO2E_KG_PER_KM} kg/km) -> "
            f"EV/walk ({EV_OR_WALK_CO2E_KG_PER_KM} kg/km)."
        ),
        (
            f"{SOURCE_NOTES['TWO_WHEELER_CO2E_KG_PER_KM']} "
            f"{SOURCE_NOTES['EV_OR_WALK_CO2E_KG_PER_KM']}"
        ),
    ),
}


def _compute_transport_impact(impact_key: ImpactKey, km: float) -> ImpactEstimate:
    """Compute monthly CO2e reduction estimates for transport mode switches."""
    monthly_km = km * WORKDAYS_PER_MONTH
    label, before_factor, after_factor, mode_note, source_note = _TRANSPORT_SPECS[impact_key]
    formula = (
        f"({km} km/day x {WORKDAYS_PER_MONTH} days) x "
        f"({before_factor:.4f} - {after_factor:.4f}) kg CO2e/km"
    )
    return _build_co2e_estimate(
        impact_key,
        label,
        monthly_km * before_factor,
        monthly_km * after_factor,
        formula,
        (f"{km} km round-trip commute, {WORKDAYS_PER_MONTH} workdays/month.", mode_note),
        source_note,
    )


_EXPOSURE_SPECS: dict[ImpactKey, tuple[str, float, str, tuple[str, ...], str]] = {
    ImpactKey.N95_MASK_OUTDOORS: (
        "Well-fitted N95/FFP2 mask outdoors",
        N95_REAL_WORLD_REDUCTION_PCT,
        f"100% outdoor exposure - {N95_REAL_WORLD_REDUCTION_PCT:.0f}% real-world fit factor",
        (
            "Applies to outdoor PM2.5 during commutes or errands.",
            "Assumes snug nose-clip seal; masks do not filter NO2 or ozone.",
        ),
        SOURCE_NOTES["N95_REAL_WORLD_REDUCTION_PCT"],
    ),
    ImpactKey.PURIFIER_IN_BEDROOM: (
        "True HEPA purifier in closed bedroom",
        BEDROOM_HEPA_REDUCTION_PCT,
        f"100% bedroom PM2.5 - {BEDROOM_HEPA_REDUCTION_PCT:.0f}% HEPA clean-air delivery",
        (
            "Sized to room area (CADR matched) with doors and windows closed.",
            "Run 30 minutes before sleep and overnight during severe smog.",
        ),
        SOURCE_NOTES["BEDROOM_HEPA_REDUCTION_PCT"],
    ),
    ImpactKey.SEAL_WINDOWS_DURING_PEAK_HOURS: (
        "Seal windows during peak smog hours",
        SEAL_WINDOWS_PEAK_REDUCTION_PCT,
        f"100% open-window infiltration - {SEAL_WINDOWS_PEAK_REDUCTION_PCT:.0f}% draft cut",
        (
            "Windows closed during early-morning and late-evening inversion peaks.",
            "Short cross-ventilation reserved for lower-AQI afternoon hours.",
        ),
        SOURCE_NOTES["SEAL_WINDOWS_PEAK_REDUCTION_PCT"],
    ),
    ImpactKey.SHIFT_EXERCISE_TO_LOW_AQI_HOURS: (
        "Shift exercise to lower-AQI hours or indoors",
        SHIFT_EXERCISE_LOW_AQI_REDUCTION_PCT,
        f"100% morning exercise dose - {SHIFT_EXERCISE_LOW_AQI_REDUCTION_PCT:.0f}% shift",
        (
            "Avoids winter morning inversion traps when ventilation rate is elevated.",
            "Move vigorous workouts indoors when CPCB AQI exceeds 200.",
        ),
        SOURCE_NOTES["SHIFT_EXERCISE_LOW_AQI_REDUCTION_PCT"],
    ),
}


def _compute_exposure_impact(impact_key: ImpactKey) -> ImpactEstimate:
    """Compute personal PM2.5 exposure reduction estimates for protection and timing choices."""
    label, reduction_pct, formula, assumptions, source_note = _EXPOSURE_SPECS[impact_key]
    return _build_exposure_estimate(
        impact_key, label, reduction_pct, formula, assumptions, source_note
    )


def resolve_impact(
    raw_key: str | None,
    round_trip_km: float = DEFAULT_ROUND_TRIP_KM,
) -> ImpactEstimate | None:
    """Resolve an AI-returned impact_key string; returns None ('qualitative only') if unknown."""
    if not raw_key:
        return None
    try:
        key = ImpactKey(raw_key.strip())
    except ValueError:
        return None
    return compute_impact(key, round_trip_km=round_trip_km)
