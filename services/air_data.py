"""Open-Meteo geocoding, CAMS air-quality fetch, 24-hour averaging, and CPCB AQI calculations."""

from __future__ import annotations

import logging
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import requests
import streamlit as st

from config import (
    CACHE_TTL_SECONDS,
    CPCB_BANDS,
    CPCB_PM10_BREAKPOINTS,
    CPCB_PM25_BREAKPOINTS,
    GEOCODING_MAX_RESULTS,
    HTTP_TIMEOUT_SECONDS,
    INDIA_COUNTRY_CODE,
    MAX_CPCB_AQI,
    MAX_RETRIES,
    MIN_CPCB_AQI,
    MIN_VALID_HOURS,
    OPEN_METEO_AIR_QUALITY_URL,
    OPEN_METEO_DOMAIN,
    OPEN_METEO_FORECAST_HOURS,
    OPEN_METEO_GEOCODING_URL,
    OPEN_METEO_PAST_HOURS,
    RETRY_BACKOFF_SECONDS,
    CPCBBand,
)

logger = logging.getLogger(__name__)


class AirDataError(RuntimeError):
    """Raised when geocoding or air-quality data cannot be fetched or validated."""


@dataclass(frozen=True)
class CityMatch:
    """Geocoded Indian location returned by Open-Meteo."""

    name: str
    admin1: str
    country_code: str
    latitude: float
    longitude: float

    @property
    def display_label(self) -> str:
        """Human-readable label with state/region when available."""
        if self.admin1 and self.admin1.lower() != self.name.lower():
            return f"{self.name}, {self.admin1} ({self.latitude:.2f}N, {self.longitude:.2f}E)"
        return f"{self.name} ({self.latitude:.2f}N, {self.longitude:.2f}E)"


@dataclass(frozen=True)
class AirQualityReport:
    """Computed CPCB AQI summary from either CAMS model data or manual monitor input."""

    city_label: str
    source_mode: str  # "model" or "manual"
    cpcb_aqi: int
    band: CPCBBand
    governing_pollutant: str
    pm25_24h_mean: float | None
    pm10_24h_mean: float | None
    no2_latest: float | None
    ozone_latest: float | None
    us_aqi_reference: int | None
    timestamp: str
    grid_latitude: float | None
    grid_longitude: float | None
    valid_hours_pm25: int
    valid_hours_pm10: int


def compute_cpcb_sub_index(
    concentration: float,
    breakpoints: tuple[tuple[float, float, int, int], ...],
) -> int:
    """Compute a CPCB sub-index from a 24-hour concentration using linear interpolation."""
    if concentration < 0:
        raise ValueError("Pollutant concentration cannot be negative.")

    for c_low, c_high, i_low, i_high in breakpoints:
        if concentration <= c_high:
            if c_high == c_low:
                return i_high
            ratio = (concentration - c_low) / (c_high - c_low)
            raw_index = i_low + ratio * (i_high - i_low)
            return int(round(min(MAX_CPCB_AQI, max(MIN_CPCB_AQI, raw_index))))

    return MAX_CPCB_AQI


def classify_cpcb_aqi(aqi_value: int) -> CPCBBand:
    """Map an integer CPCB AQI value (0-500) to its official CPCB band."""
    clamped = max(MIN_CPCB_AQI, min(MAX_CPCB_AQI, int(round(aqi_value))))
    for band in CPCB_BANDS:
        if band.aqi_low <= clamped <= band.aqi_high:
            return band
    return CPCB_BANDS[-1]


def compute_24h_mean(
    values: Sequence[float | None],
    min_valid: int = MIN_VALID_HOURS,
) -> tuple[float, int]:
    """Compute 24h mean ignoring None values, requiring at least ``min_valid`` hours."""
    window = list(values)[:OPEN_METEO_PAST_HOURS]
    valid = [float(v) for v in window if v is not None and float(v) >= 0.0]
    if len(valid) < min_valid:
        raise AirDataError(
            f"Insufficient valid hourly readings ({len(valid)}/{min_valid} required)."
        )
    return round(sum(valid) / len(valid), 1), len(valid)


def _latest_non_null(values: Sequence[float | None]) -> float | None:
    """Return the most recent non-null value from an hourly series."""
    for value in reversed(values):
        if value is not None:
            return round(float(value), 1)
    return None


def _http_get_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    """Perform a GET request with timeout and one backoff retry, returning parsed JSON."""
    last_error: Exception | None = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = requests.get(url, params=params, timeout=HTTP_TIMEOUT_SECONDS)
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise AirDataError("Unexpected JSON response format from API.")
            return payload
        except (requests.Timeout, requests.RequestException, ValueError) as exc:
            last_error = exc
            logger.warning("HTTP request attempt %d failed for %s: %s", attempt + 1, url, exc)
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF_SECONDS * (attempt + 1))

    raise AirDataError(f"Unable to reach data service: {last_error}") from last_error


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _geocode_city_cached(city_query: str) -> tuple[CityMatch, ...]:
    """Cached India-restricted geocoding lookup. Raises AirDataError on failure or no match."""
    params: dict[str, Any] = {
        "name": city_query,
        "count": GEOCODING_MAX_RESULTS,
        "language": "en",
        "format": "json",
        "countryCode": INDIA_COUNTRY_CODE,
    }
    payload = _http_get_json(OPEN_METEO_GEOCODING_URL, params)
    raw_results = payload.get("results")
    if not isinstance(raw_results, list) or not raw_results:
        raise AirDataError(f"No matching locations in India found for '{city_query}'.")

    matches: list[CityMatch] = []
    for item in raw_results:
        if not isinstance(item, dict):
            continue
        if item.get("country_code") != INDIA_COUNTRY_CODE:
            continue
        lat = item.get("latitude")
        lon = item.get("longitude")
        name = item.get("name")
        if name is None or lat is None or lon is None:
            continue
        matches.append(
            CityMatch(
                name=str(name),
                admin1=str(item.get("admin1") or ""),
                country_code=INDIA_COUNTRY_CODE,
                latitude=float(lat),
                longitude=float(lon),
            )
        )

    if not matches:
        raise AirDataError(f"No matching locations in India found for '{city_query}'.")
    return tuple(matches)


def search_indian_cities(city_query: str) -> tuple[list[CityMatch], str | None]:
    """Search Indian cities via Open-Meteo Geocoding API without caching failures."""
    try:
        matches = _geocode_city_cached(city_query)
        return list(matches), None
    except AirDataError as exc:
        logger.warning("Geocoding failed for '%s': %s", city_query, exc)
        return [], str(exc)


@st.cache_data(ttl=CACHE_TTL_SECONDS, show_spinner=False)
def _fetch_air_quality_cached(
    latitude: float,
    longitude: float,
    city_label: str,
) -> AirQualityReport:
    """Cached Open-Meteo CAMS Global air-quality fetch. Raises AirDataError on failure."""
    params: dict[str, Any] = {
        "latitude": round(latitude, 4),
        "longitude": round(longitude, 4),
        "hourly": "pm2_5,pm10,nitrogen_dioxide,ozone",
        "current": "us_aqi",
        "past_hours": OPEN_METEO_PAST_HOURS,
        "forecast_hours": OPEN_METEO_FORECAST_HOURS,
        "timezone": "auto",
        "domains": OPEN_METEO_DOMAIN,
    }
    payload = _http_get_json(OPEN_METEO_AIR_QUALITY_URL, params)
    return _parse_open_meteo_air_payload(payload, city_label)


def _parse_open_meteo_air_payload(payload: dict[str, Any], city_label: str) -> AirQualityReport:
    """Parse Open-Meteo hourly/current air-quality JSON into a CPCB-classified report."""
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise AirDataError("Hourly air-quality series missing from API response.")

    pm25_mean, pm25_count = compute_24h_mean(hourly.get("pm2_5") or [])
    pm10_mean, pm10_count = compute_24h_mean(hourly.get("pm10") or [])
    pm25_sub = compute_cpcb_sub_index(pm25_mean, CPCB_PM25_BREAKPOINTS)
    pm10_sub = compute_cpcb_sub_index(pm10_mean, CPCB_PM10_BREAKPOINTS)
    cpcb_aqi, governing = (pm25_sub, "PM2.5") if pm25_sub >= pm10_sub else (pm10_sub, "PM10")

    raw_current = payload.get("current")
    current: dict[str, Any] = raw_current if isinstance(raw_current, dict) else {}
    raw_us_aqi = current.get("us_aqi")
    times = hourly.get("time") if isinstance(hourly.get("time"), list) else []
    grid_lat, grid_lon = payload.get("latitude"), payload.get("longitude")

    return AirQualityReport(
        city_label=city_label,
        source_mode="model",
        cpcb_aqi=cpcb_aqi,
        band=classify_cpcb_aqi(cpcb_aqi),
        governing_pollutant=governing,
        pm25_24h_mean=pm25_mean,
        pm10_24h_mean=pm10_mean,
        no2_latest=_latest_non_null(hourly.get("nitrogen_dioxide") or []),
        ozone_latest=_latest_non_null(hourly.get("ozone") or []),
        us_aqi_reference=int(round(float(raw_us_aqi))) if raw_us_aqi is not None else None,
        timestamp=str(current.get("time") or (times[-1] if times else "Unknown")),
        grid_latitude=float(grid_lat) if grid_lat is not None else None,
        grid_longitude=float(grid_lon) if grid_lon is not None else None,
        valid_hours_pm25=pm25_count,
        valid_hours_pm10=pm10_count,
    )


def get_live_air_quality(match: CityMatch) -> tuple[AirQualityReport | None, str | None]:
    """Fetch CAMS model air quality for a geocoded Indian city without caching failures."""
    try:
        report = _fetch_air_quality_cached(match.latitude, match.longitude, match.display_label)
        return report, None
    except AirDataError as exc:
        logger.warning("Air-quality fetch failed for '%s': %s", match.display_label, exc)
        return None, str(exc)


def build_manual_air_report(
    city_label: str,
    *,
    manual_aqi: int | None = None,
    manual_pm25: float | None = None,
) -> AirQualityReport:
    """Create a validated AirQualityReport from a user's local monitor AQI or PM2.5 reading."""
    if manual_aqi is None and manual_pm25 is None:
        raise ValueError("Provide either a manual AQI or a manual PM2.5 value.")

    if manual_pm25 is not None:
        if manual_pm25 < 0:
            raise ValueError("PM2.5 must be non-negative.")
        cpcb_aqi = compute_cpcb_sub_index(manual_pm25, CPCB_PM25_BREAKPOINTS)
        governing = "PM2.5 (manual)"
    else:
        assert manual_aqi is not None
        cpcb_aqi = max(MIN_CPCB_AQI, min(MAX_CPCB_AQI, int(manual_aqi)))
        governing = "Manual AQI"

    return AirQualityReport(
        city_label=city_label,
        source_mode="manual",
        cpcb_aqi=cpcb_aqi,
        band=classify_cpcb_aqi(cpcb_aqi),
        governing_pollutant=governing,
        pm25_24h_mean=round(manual_pm25, 1) if manual_pm25 is not None else None,
        pm10_24h_mean=None,
        no2_latest=None,
        ozone_latest=None,
        us_aqi_reference=None,
        timestamp="User-entered local monitor reading",
        grid_latitude=None,
        grid_longitude=None,
        valid_hours_pm25=0,
        valid_hours_pm10=0,
    )
