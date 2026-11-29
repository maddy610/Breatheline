"""Today's Air overview section with metrics, source disclaimers, and accessible charts."""

from __future__ import annotations

import streamlit as st

from config import MODEL_ESTIMATE_DISCLAIMER, AirSourceMode
from services.air_data import AirQualityReport
from services.charts import (
    build_aqi_band_table,
    build_aqi_gauge_figure,
    build_particulate_bar_figure,
    build_particulate_table,
)


def _render_air_metrics_row(report: AirQualityReport) -> None:
    """Render the five headline and reference air-quality metrics with help text."""
    pm25_str = f"{report.pm25_24h_mean} µg/m³" if report.pm25_24h_mean is not None else "—"
    pm10_str = f"{report.pm10_24h_mean} µg/m³" if report.pm10_24h_mean is not None else "—"
    us_str = f"{report.us_aqi_reference}" if report.us_aqi_reference is not None else "—"
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(
        "CPCB AQI (headline)",
        f"{report.cpcb_aqi}",
        help="Computed in code from official CPCB 24-hour breakpoints.",
    )
    c2.metric(
        "Governing pollutant",
        report.governing_pollutant,
        help="Pollutant with the highest CPCB sub-index (worst-pollutant rule).",
    )
    c3.metric(
        "PM2.5 (24h mean)",
        pm25_str,
        help="24-hour average fine particulate concentration in µg/m³.",
    )
    c4.metric(
        "PM10 (24h mean)",
        pm10_str,
        help="24-hour average coarse particulate concentration in µg/m³.",
    )
    c5.metric(
        "US AQI (reference)",
        us_str,
        help="Reference value from Open-Meteo; CPCB AQI above is the primary India index.",
    )


def _render_air_charts(report: AirQualityReport) -> None:
    """Render the CPCB AQI gauge and particulate comparison bar chart with table equivalents."""
    col_gauge, col_bars = st.columns(2)
    with col_gauge:
        st.plotly_chart(build_aqi_gauge_figure(report), use_container_width=True)
        st.caption(
            f"CPCB AQI gauge for {report.city_label}: {report.cpcb_aqi} ({report.band.name}). "
            "Colors follow the colorblind-safe Okabe-Ito palette paired with text labels."
        )
        with st.expander("View CPCB AQI band table (accessible data equivalent)"):
            st.table(build_aqi_band_table(report))

    with col_bars:
        bar_rows = build_particulate_table(report)
        if bar_rows:
            st.plotly_chart(build_particulate_bar_figure(report), use_container_width=True)
            st.caption(
                "24-hour particulate levels compared against India NAAQS (60 / 100 µg/m³) "
                "and WHO 24-hour guidelines (15 / 45 µg/m³)."
            )
            with st.expander("View particulate comparison table (accessible data equivalent)"):
                st.table(bar_rows)
        else:
            st.info(
                "Enter a manual PM2.5 reading or use live model data to compare PM2.5 and PM10 "
                "against India NAAQS and WHO 24-hour guidelines."
            )


def render_air_overview(report: AirQualityReport) -> None:
    """Render Today's Air metrics, honest source labels, and accessible Plotly charts.

    Args:
        report: Active CAMS model or manual-input ``AirQualityReport``.
    """
    is_manual = report.source_mode == AirSourceMode.MANUAL
    mode_badge = "Manual input" if is_manual else "Model estimate"
    color = report.band.streamlit_color
    st.header("Today's air")
    with st.container(border=True):
        band_badge = f":{color}[**{report.band.name} (CPCB AQI {report.cpcb_aqi})**]"
        st.markdown(f"**{report.city_label}** — {band_badge}  |  Source: **{mode_badge}**")
        if not is_manual:
            coords = (
                f"{report.grid_latitude:.2f}N, {report.grid_longitude:.2f}E"
                if report.grid_latitude is not None and report.grid_longitude is not None
                else "Unavailable"
            )
            st.info(
                f"{MODEL_ESTIMATE_DISCLAIMER}\n\n"
                f"**Data time:** {report.timestamp} | **CAMS grid point:** {coords} | "
                f"**Valid past hours:** PM2.5 ({report.valid_hours_pm25}/24), "
                f"PM10 ({report.valid_hours_pm10}/24)"
            )
        else:
            st.info(f"Manual input active — {report.timestamp}. {report.band.health_note}")

        _render_air_metrics_row(report)
    _render_air_charts(report)
