"""Colorblind-safe (Okabe-Ito) Plotly chart builders and accessible table data."""

from __future__ import annotations

from typing import TypedDict

import plotly.graph_objects as go

from config import (
    CHART_BG_COLOR,
    CHART_BORDER_COLOR,
    CHART_HEIGHT_PX,
    CHART_TEXT_COLOR,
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

ParticulateRow = TypedDict(
    "ParticulateRow",
    {
        "Pollutant": str,
        "Today (µg/m³)": float,
        "India NAAQS 24h (µg/m³)": float,
        "WHO 24h Guideline (µg/m³)": float,
    },
)


def build_aqi_gauge_figure(report: AirQualityReport) -> go.Figure:
    """Build an Okabe-Ito CPCB AQI gauge with all six band segments and text label.

    Args:
        report: Active ``AirQualityReport`` whose AQI and band are plotted.

    Returns:
        Configured Plotly ``Figure``.
    """
    steps = [
        {"range": [band.aqi_low, band.aqi_high], "color": band.color_hex} for band in CPCB_BANDS
    ]
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=report.cpcb_aqi,
            title={"text": f"CPCB AQI — {report.band.name}", "font": {"size": 16}},
            number={"font": {"size": 36, "color": CHART_TEXT_COLOR}},
            gauge={
                "axis": {"range": [0, MAX_CPCB_AQI], "tickwidth": 1},
                "bar": {"color": CHART_TEXT_COLOR, "thickness": 0.25},
                "bgcolor": CHART_BG_COLOR,
                "borderwidth": 1,
                "bordercolor": CHART_BORDER_COLOR,
                "steps": steps,
            },
        )
    )
    fig.update_layout(
        height=CHART_HEIGHT_PX,
        margin={"l": 24, "r": 24, "t": 48, "b": 12},
        paper_bgcolor="rgba(0,0,0,0)",
        font={"family": "sans-serif", "color": CHART_TEXT_COLOR},
    )
    return fig


def build_aqi_band_table(report: AirQualityReport) -> list[dict[str, str]]:
    """Return an accessible table equivalent for the CPCB AQI gauge."""
    return [
        {
            "Status": "Current" if band.name == report.band.name else "",
            "CPCB Band": band.name,
            "AQI Range": f"{band.aqi_low}-{band.aqi_high}",
            "Health Note": band.health_note,
        }
        for band in CPCB_BANDS
    ]


def build_particulate_bar_figure(report: AirQualityReport) -> go.Figure:
    """Compare 24-hour PM2.5 and PM10 levels against WHO and India NAAQS reference limits.

    Args:
        report: Active ``AirQualityReport`` containing optional 24-hour PM2.5/PM10 means.

    Returns:
        Grouped bar Plotly ``Figure`` using the Okabe-Ito palette.
    """
    rows = build_particulate_table(report)
    pollutants = [r["Pollutant"].replace(" mean", "") for r in rows]
    fig = go.Figure()
    if pollutants:
        fig.add_bar(
            name="Today's level",
            x=pollutants,
            y=[r["Today (µg/m³)"] for r in rows],
            marker_color=OKABE_ITO_BLUE,
        )
        fig.add_bar(
            name="India NAAQS 24h",
            x=pollutants,
            y=[r["India NAAQS 24h (µg/m³)"] for r in rows],
            marker_color=OKABE_ITO_ORANGE,
        )
        fig.add_bar(
            name="WHO 24h guideline",
            x=pollutants,
            y=[r["WHO 24h Guideline (µg/m³)"] for r in rows],
            marker_color=OKABE_ITO_GREEN,
        )
    fig.update_layout(
        barmode="group",
        height=CHART_HEIGHT_PX,
        yaxis_title="µg/m³",
        legend={"orientation": "h", "y": -0.25},
        margin={"l": 40, "r": 16, "t": 24, "b": 48},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "sans-serif", "color": CHART_TEXT_COLOR},
    )
    return fig


def build_particulate_table(report: AirQualityReport) -> list[ParticulateRow]:
    """Return an accessible data-table equivalent for the particulate comparison chart."""
    rows: list[ParticulateRow] = []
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
