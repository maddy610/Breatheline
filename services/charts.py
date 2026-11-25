"""Colorblind-safe (Okabe-Ito) Plotly chart builders and accessible table data."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from config import (
    CPCB_BANDS,
    INDIA_NAAQS_PM10_24H,
    INDIA_NAAQS_PM25_24H,
    MAX_CPCB_AQI,
    OKABE_ITO_BLUE,
    OKABE_ITO_GREEN,
    OKABE_ITO_ORANGE,
    WHO_PM10_24H_GUIDELINE,
    WHO_PM25_24H_GUIDELINE,
)
from services.air_data import AirQualityReport


def build_aqi_gauge_figure(report: AirQualityReport) -> go.Figure:
    """Build an Okabe-Ito CPCB AQI gauge with all six band segments and text label."""
    steps = [
        {"range": [band.aqi_low, band.aqi_high], "color": band.color_hex} for band in CPCB_BANDS
    ]
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=report.cpcb_aqi,
            title={"text": f"CPCB AQI — {report.band.name}", "font": {"size": 16}},
            number={"font": {"size": 36, "color": "#14212B"}},
            gauge={
                "axis": {"range": [0, MAX_CPCB_AQI], "tickwidth": 1},
                "bar": {"color": "#14212B", "thickness": 0.25},
                "bgcolor": "#FFFFFF",
                "borderwidth": 1,
                "bordercolor": "#CBD5E1",
                "steps": steps,
            },
        )
    )
    fig.update_layout(
        height=270,
        margin={"l": 24, "r": 24, "t": 48, "b": 12},
        paper_bgcolor="rgba(0,0,0,0)",
        font={"family": "sans-serif", "color": "#14212B"},
    )
    return fig


def build_aqi_band_table(report: AirQualityReport) -> list[dict[str, str]]:
    """Return an accessible table equivalent for the CPCB AQI gauge."""
    rows: list[dict[str, str]] = []
    for band in CPCB_BANDS:
        marker = "Current" if band.name == report.band.name else ""
        rows.append(
            {
                "Status": marker,
                "CPCB Band": band.name,
                "AQI Range": f"{band.aqi_low}-{band.aqi_high}",
                "Health Note": band.health_note,
            }
        )
    return rows


def build_particulate_bar_figure(report: AirQualityReport) -> go.Figure:
    """Compare 24-hour PM2.5 and PM10 levels against WHO and India NAAQS reference limits."""
    pollutants: list[str] = []
    observed: list[float] = []
    naaqs_limits: list[float] = []
    who_limits: list[float] = []

    if report.pm25_24h_mean is not None:
        pollutants.append("PM2.5 (24h)")
        observed.append(report.pm25_24h_mean)
        naaqs_limits.append(INDIA_NAAQS_PM25_24H)
        who_limits.append(WHO_PM25_24H_GUIDELINE)

    if report.pm10_24h_mean is not None:
        pollutants.append("PM10 (24h)")
        observed.append(report.pm10_24h_mean)
        naaqs_limits.append(INDIA_NAAQS_PM10_24H)
        who_limits.append(WHO_PM10_24H_GUIDELINE)

    fig = go.Figure()
    if pollutants:
        fig.add_bar(name="Today's level", x=pollutants, y=observed, marker_color=OKABE_ITO_BLUE)
        fig.add_bar(
            name="India NAAQS 24h", x=pollutants, y=naaqs_limits, marker_color=OKABE_ITO_ORANGE
        )
        fig.add_bar(
            name="WHO 24h guideline", x=pollutants, y=who_limits, marker_color=OKABE_ITO_GREEN
        )

    fig.update_layout(
        barmode="group",
        height=270,
        yaxis_title="µg/m³",
        legend={"orientation": "h", "y": -0.25},
        margin={"l": 40, "r": 16, "t": 24, "b": 48},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "sans-serif", "color": "#14212B"},
    )
    return fig


def build_particulate_table(report: AirQualityReport) -> list[dict[str, Any]]:
    """Return an accessible data-table equivalent for the particulate comparison chart."""
    rows: list[dict[str, Any]] = []
    if report.pm25_24h_mean is not None:
        rows.append(
            {
                "Pollutant": "PM2.5 (24h mean)",
                "Today (µg/m³)": report.pm25_24h_mean,
                "India NAAQS 24h (µg/m³)": INDIA_NAAQS_PM25_24H,
                "WHO 24h Guideline (µg/m³)": WHO_PM25_24H_GUIDELINE,
            }
        )
    if report.pm10_24h_mean is not None:
        rows.append(
            {
                "Pollutant": "PM10 (24h mean)",
                "Today (µg/m³)": report.pm10_24h_mean,
                "India NAAQS 24h (µg/m³)": INDIA_NAAQS_PM10_24H,
                "WHO 24h Guideline (µg/m³)": WHO_PM10_24H_GUIDELINE,
            }
        )
    return rows
