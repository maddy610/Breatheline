"""Named constants, source citations, and static scenario specs for the Impact Engine."""

from __future__ import annotations

from dataclasses import dataclass

from services.validators import ImpactKey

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
class SimulatorScenario:
    """Selectable before/after scenario for the interactive Choice Simulator."""

    current_choice: str
    alternative_choice: str
    impact_key: ImpactKey
    uses_commute_distance: bool


@dataclass(frozen=True)
class TransportSpec:
    """Emission-factor pair and metadata for a transport mode switch."""

    label: str
    before_factor: float
    after_factor: float
    mode_note: str
    source_note: str


@dataclass(frozen=True)
class ExposureSpec:
    """Percentage reduction and metadata for an exposure-lowering habit."""

    label: str
    reduction_pct: float
    formula: str
    assumptions: tuple[str, ...]
    source_note: str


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

TRANSPORT_SPECS: dict[ImpactKey, TransportSpec] = {
    ImpactKey.CAR_TO_METRO_OR_BUS: TransportSpec(
        label="Car to metro or bus",
        before_factor=CAR_CO2E_KG_PER_KM,
        after_factor=METRO_OR_BUS_CO2E_KG_PER_PKM,
        mode_note=(
            f"Petrol hatchback ({CAR_CO2E_KG_PER_KM} kg/km) -> "
            f"metro/bus ({METRO_OR_BUS_CO2E_KG_PER_PKM} kg/pkm)."
        ),
        source_note=(
            f"{SOURCE_NOTES['CAR_CO2E_KG_PER_KM']} {SOURCE_NOTES['METRO_OR_BUS_CO2E_KG_PER_PKM']}"
        ),
    ),
    ImpactKey.CAR_TO_CARPOOL: TransportSpec(
        label="Solo car to 3-person carpool",
        before_factor=CAR_CO2E_KG_PER_KM,
        after_factor=CAR_CO2E_KG_PER_KM / CARPOOL_OCCUPANCY,
        mode_note=f"Petrol car emissions split across {CARPOOL_OCCUPANCY} commuters.",
        source_note=f"{SOURCE_NOTES['CAR_CO2E_KG_PER_KM']} {SOURCE_NOTES['CARPOOL_OCCUPANCY']}",
    ),
    ImpactKey.TWO_WHEELER_TO_EV_OR_WALK: TransportSpec(
        label="Petrol two-wheeler to EV, cycle, or walk",
        before_factor=TWO_WHEELER_CO2E_KG_PER_KM,
        after_factor=EV_OR_WALK_CO2E_KG_PER_KM,
        mode_note=(
            f"Petrol scooter ({TWO_WHEELER_CO2E_KG_PER_KM} kg/km) -> "
            f"EV/walk ({EV_OR_WALK_CO2E_KG_PER_KM} kg/km)."
        ),
        source_note=(
            f"{SOURCE_NOTES['TWO_WHEELER_CO2E_KG_PER_KM']} "
            f"{SOURCE_NOTES['EV_OR_WALK_CO2E_KG_PER_KM']}"
        ),
    ),
}

EXPOSURE_SPECS: dict[ImpactKey, ExposureSpec] = {
    ImpactKey.N95_MASK_OUTDOORS: ExposureSpec(
        label="Well-fitted N95/FFP2 mask outdoors",
        reduction_pct=N95_REAL_WORLD_REDUCTION_PCT,
        formula=(
            f"100% outdoor exposure - {N95_REAL_WORLD_REDUCTION_PCT:.0f}% real-world fit factor"
        ),
        assumptions=(
            "Applies to outdoor PM2.5 during commutes or errands.",
            "Assumes snug nose-clip seal; masks do not filter NO2 or ozone.",
        ),
        source_note=SOURCE_NOTES["N95_REAL_WORLD_REDUCTION_PCT"],
    ),
    ImpactKey.PURIFIER_IN_BEDROOM: ExposureSpec(
        label="True HEPA purifier in closed bedroom",
        reduction_pct=BEDROOM_HEPA_REDUCTION_PCT,
        formula=f"100% bedroom PM2.5 - {BEDROOM_HEPA_REDUCTION_PCT:.0f}% HEPA clean-air delivery",
        assumptions=(
            "Sized to room area (CADR matched) with doors and windows closed.",
            "Run 30 minutes before sleep and overnight during severe smog.",
        ),
        source_note=SOURCE_NOTES["BEDROOM_HEPA_REDUCTION_PCT"],
    ),
    ImpactKey.SEAL_WINDOWS_DURING_PEAK_HOURS: ExposureSpec(
        label="Seal windows during peak smog hours",
        reduction_pct=SEAL_WINDOWS_PEAK_REDUCTION_PCT,
        formula=f"100% open-window infiltration - {SEAL_WINDOWS_PEAK_REDUCTION_PCT:.0f}% draft cut",
        assumptions=(
            "Windows closed during early-morning and late-evening inversion peaks.",
            "Short cross-ventilation reserved for lower-AQI afternoon hours.",
        ),
        source_note=SOURCE_NOTES["SEAL_WINDOWS_PEAK_REDUCTION_PCT"],
    ),
    ImpactKey.SHIFT_EXERCISE_TO_LOW_AQI_HOURS: ExposureSpec(
        label="Shift exercise to lower-AQI hours or indoors",
        reduction_pct=SHIFT_EXERCISE_LOW_AQI_REDUCTION_PCT,
        formula=f"100% morning exercise dose - {SHIFT_EXERCISE_LOW_AQI_REDUCTION_PCT:.0f}% shift",
        assumptions=(
            "Avoids winter morning inversion traps when ventilation rate is elevated.",
            "Move vigorous workouts indoors when CPCB AQI exceeds 200.",
        ),
        source_note=SOURCE_NOTES["SHIFT_EXERCISE_LOW_AQI_REDUCTION_PCT"],
    ),
}
