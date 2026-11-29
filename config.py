"""Application-wide constants, CPCB breakpoints, and Okabe-Ito palette for BreatheLine."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class AirSourceMode(StrEnum):
    """Origin of the active air-quality reading."""

    MODEL = "model"
    MANUAL = "manual"


class ManualReadingType(StrEnum):
    """Supported user-entered local monitor reading units."""

    CPCB_AQI = "CPCB AQI"
    PM25 = "PM2.5 (µg/m³)"


PROBLEM_STATEMENT: str = (
    "Create a GenAI-powered assistant that helps families and communities navigate severe "
    "winter smog and urban air pollution. The application should suggest low-emission daily "
    "routines, indoor air quality hacks, and sustainable alternatives tailored to their "
    "location and lifestyle, while clearly explaining the direct impact of their choices."
)

APP_TITLE: str = "BreatheLine"
APP_TAGLINE: str = "Cleaner air choices for your family and neighbourhood."
DEFAULT_CITY: str = "Delhi"

MAX_REFINEMENTS: int = 5
MAX_FREE_TEXT_LENGTH: int = 100
CACHE_TTL_SECONDS: int = 3600

HTTP_TIMEOUT_SECONDS: float = 10.0
GEMINI_TIMEOUT_SECONDS: float = 25.0
MS_PER_SECOND: int = 1000
GEMINI_TEMPERATURE: float = 0.3
RETRY_BACKOFF_SECONDS: float = 1.0
MAX_RETRIES: int = 1

DEFAULT_GEMINI_MODEL: str = "gemini-3.5-flash"

OPEN_METEO_GEOCODING_URL: str = "https://geocoding-api.open-meteo.com/v1/search"
OPEN_METEO_AIR_QUALITY_URL: str = "https://air-quality-api.open-meteo.com/v1/air-quality"
INDIA_COUNTRY_CODE: str = "IN"
OPEN_METEO_DOMAIN: str = "cams_global"
OPEN_METEO_PAST_HOURS: int = 24
OPEN_METEO_FORECAST_HOURS: int = 1
MIN_VALID_HOURS: int = 12
GEOCODING_MAX_RESULTS: int = 5

DEFAULT_MANUAL_AQI: int = 240
MANUAL_AQI_STEP: int = 5
DEFAULT_MANUAL_PM25: float = 110.0
MAX_MANUAL_PM25: float = 1000.0
MANUAL_PM25_STEP: float = 5.0

CHART_HEIGHT_PX: int = 270
CHART_TEXT_COLOR: str = "#14212B"
CHART_BORDER_COLOR: str = "#CBD5E1"
CHART_BG_COLOR: str = "#FFFFFF"

WHO_PM25_24H_GUIDELINE: float = 15.0
INDIA_NAAQS_PM25_24H: float = 60.0
WHO_PM10_24H_GUIDELINE: float = 45.0
INDIA_NAAQS_PM10_24H: float = 100.0

MAX_CPCB_AQI: int = 500
MIN_CPCB_AQI: int = 0
SEVERE_AQI_THRESHOLD: int = 201

MODEL_ESTIMATE_DISCLAIMER: str = (
    "Regional model estimate (CAMS via Open-Meteo, ~45 km grid), not a ground-monitor "
    "reading. It may differ from your nearest station."
)

ATTRIBUTION_TEXT: str = (
    "Modelled air quality data from Copernicus Atmosphere Monitoring Service (CAMS) "
    "via Open-Meteo (CC BY 4.0)."
)

MEDICAL_DISCLAIMER: str = (
    "Not medical advice. BreatheLine provides general air-quality planning guidance only "
    "and does not diagnose or treat medical conditions. If children, older adults, or anyone "
    "with asthma or breathing sensitivity develops symptoms, consult a qualified doctor."
)

FALLBACK_BANNERS: dict[str, str] = {
    "no_api_key": "No API key found",
    "api_failed": "AI request failed",
    "invalid_data": "AI returned invalid data",
}

OKABE_ITO_BLUE: str = "#0072B2"
OKABE_ITO_SKY: str = "#56B4E9"
OKABE_ITO_GREEN: str = "#009E73"
OKABE_ITO_YELLOW: str = "#F0E442"
OKABE_ITO_ORANGE: str = "#E69F00"
OKABE_ITO_VERMILION: str = "#D55E00"
OKABE_ITO_PURPLE: str = "#CC79A7"


@dataclass(frozen=True)
class CPCBBand:
    """Metadata for an official CPCB National AQI category."""

    name: str
    aqi_low: int
    aqi_high: int
    color_hex: str
    streamlit_color: str
    health_note: str


CPCB_BANDS: tuple[CPCBBand, ...] = (
    CPCBBand(
        name="Good",
        aqi_low=0,
        aqi_high=50,
        color_hex=OKABE_ITO_GREEN,
        streamlit_color="green",
        health_note="Minimal impact.",
    ),
    CPCBBand(
        name="Satisfactory",
        aqi_low=51,
        aqi_high=100,
        color_hex=OKABE_ITO_SKY,
        streamlit_color="blue",
        health_note="Minor breathing discomfort to sensitive people.",
    ),
    CPCBBand(
        name="Moderately Polluted",
        aqi_low=101,
        aqi_high=200,
        color_hex=OKABE_ITO_YELLOW,
        streamlit_color="orange",
        health_note=(
            "Breathing discomfort to people with lung or heart disease, children, and older adults."
        ),
    ),
    CPCBBand(
        name="Poor",
        aqi_low=201,
        aqi_high=300,
        color_hex=OKABE_ITO_ORANGE,
        streamlit_color="orange",
        health_note="Breathing discomfort to most people on prolonged exposure.",
    ),
    CPCBBand(
        name="Very Poor",
        aqi_low=301,
        aqi_high=400,
        color_hex=OKABE_ITO_VERMILION,
        streamlit_color="red",
        health_note="Respiratory illness on prolonged exposure.",
    ),
    CPCBBand(
        name="Severe",
        aqi_low=401,
        aqi_high=500,
        color_hex=OKABE_ITO_PURPLE,
        streamlit_color="violet",
        health_note=(
            "Affects healthy people and seriously impacts those with existing "
            "respiratory or heart conditions."
        ),
    ),
)

# Official CPCB National AQI 24-hour breakpoints: (c_low, c_high, i_low, i_high)
# Source: Central Pollution Control Board (CPCB), National Air Quality Index (2014).
CPCB_PM25_BREAKPOINTS: tuple[tuple[float, float, int, int], ...] = (
    (0.0, 30.0, 0, 50),
    (30.0, 60.0, 51, 100),
    (60.0, 90.0, 101, 200),
    (90.0, 120.0, 201, 300),
    (120.0, 250.0, 301, 400),
    (250.0, 380.0, 401, 500),
)

CPCB_PM10_BREAKPOINTS: tuple[tuple[float, float, int, int], ...] = (
    (0.0, 50.0, 0, 50),
    (50.0, 100.0, 51, 100),
    (100.0, 250.0, 101, 200),
    (250.0, 350.0, 201, 300),
    (350.0, 430.0, 301, 400),
    (430.0, 510.0, 401, 500),
)
