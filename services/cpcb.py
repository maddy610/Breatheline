"""Pure CPCB National AQI sub-index, band classification, and 24-hour mean calculations."""

from __future__ import annotations

from collections.abc import Sequence

from config import (
    CPCB_BANDS,
    MAX_CPCB_AQI,
    MIN_CPCB_AQI,
    MIN_VALID_HOURS,
    OPEN_METEO_PAST_HOURS,
    CPCBBand,
)


class AirDataError(RuntimeError):
    """Raised when geocoding or air-quality data cannot be fetched or validated."""


def compute_cpcb_sub_index(
    concentration: float,
    breakpoints: tuple[tuple[float, float, int, int], ...],
) -> int:
    """Compute a CPCB sub-index from a 24-hour concentration using linear interpolation.

    Args:
        concentration: Non-negative 24-hour mean pollutant concentration in ug/m3.
        breakpoints: Official CPCB breakpoint tuples ``(c_low, c_high, i_low, i_high)``.

    Returns:
        Rounded integer sub-index clamped to ``0..500``.

    Raises:
        ValueError: If ``concentration`` is negative.
    """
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
    """Map an integer CPCB AQI value (0-500) to its official CPCB band.

    Args:
        aqi_value: Computed or manually entered CPCB AQI score.

    Returns:
        Matching ``CPCBBand`` metadata entry.
    """
    clamped = max(MIN_CPCB_AQI, min(MAX_CPCB_AQI, int(round(aqi_value))))
    for band in CPCB_BANDS:
        if band.aqi_low <= clamped <= band.aqi_high:
            return band
    return CPCB_BANDS[-1]


def compute_24h_mean(
    values: Sequence[float | None],
    min_valid: int = MIN_VALID_HOURS,
) -> tuple[float, int]:
    """Compute 24h mean ignoring None values, requiring at least ``min_valid`` hours.

    Args:
        values: Hourly pollutant values (only the first 24 past hours are averaged).
        min_valid: Minimum number of valid non-negative hourly readings required.

    Returns:
        Tuple of ``(rounded_mean, valid_hour_count)``.

    Raises:
        AirDataError: If fewer than ``min_valid`` valid hourly values are present.
    """
    window = list(values)[:OPEN_METEO_PAST_HOURS]
    valid = [float(v) for v in window if v is not None and float(v) >= 0.0]
    if len(valid) < min_valid:
        raise AirDataError(
            f"Insufficient valid hourly readings ({len(valid)}/{min_valid} required)."
        )
    return round(sum(valid) / len(valid), 1), len(valid)
