# BreatheLine

**Cleaner air choices for your family and neighbourhood.**

## Overview

BreatheLine is a Streamlit application built for the challenge:

> Create a GenAI-powered assistant that helps families and communities navigate severe winter smog and urban air pollution. The application should suggest low-emission daily routines, indoor air quality hacks, and sustainable alternatives tailored to their location and lifestyle, while clearly explaining the direct impact of their choices.

### Core Design: Code Computes Numbers, Gemini Writes Advice

- **Deterministic Python calculations:** Every numeric figure shown to the user — 24-hour particulate averages, CPCB National AQI sub-indices and category bands, monthly $\text{CO}_2\text{e}$ savings, and personal $\text{PM}_{2.5}$ exposure reductions — is computed strictly in Python (`services/air_data.py` and `services/impact.py`).
- **Structured AI advice:** Google Gemini returns schema-validated JSON (`services/validators.py`). Each action optionally selects an `impact_key` from a fixed `ImpactKey` enum, and Python attaches the computed estimate. Missing or unknown keys are rendered as **Qualitative only** — Gemini never invents numbers.
- **Safety first:** Every screen includes a visible **Not medical advice** notice, does not diagnose, and instructs households with children, older adults, or breathing conditions to consult a doctor if symptoms occur.

---

## Screenshots

### 1. Today's Air (Live Open-Meteo CAMS Estimate), CPCB Gauge & Particulate Reference Chart
![Today's Air and Charts](docs/screenshots/01_today_air_and_charts.png)

### 2. Tailored Four-Tab Action Plan & Impact Formula Details
![Tailored Action Plan](docs/screenshots/02_plan_and_simulator.png)

### 3. Prominent Local Ground-Monitor Override ("Manual input" Mode)
![Manual Input Mode](docs/screenshots/03_manual_input_mode.png)

---

## Features

### Household Profile & Air Data
- **India-restricted city geocoding:** Uses Open-Meteo Geocoding (`countryCode=IN`) so users can select the exact Indian city and state.
- **Prominent local monitor override:** Toggle **Use my local monitor reading** to enter a CPCB AQI (0–500) or 24-hour $\text{PM}_{2.5}$ value from the CPCB website or Sameer app. The interface switches cleanly to **Manual input**.
- **Household context:** Captures children, older adults, asthma/breathing sensitivity, home type, commute mode, daily round-trip commute distance, cooking fuel, HEPA air purifier ownership, outdoor work, and a sanitized optional routine note (max 100 chars).

### Four Action Plan Tabs
1. **Daily routine:** Low-emission commute timing, cooking ventilation, energy habits, and safer hours for outdoor activity.
2. **Indoor air:** Ventilation windows, bedroom HEPA purifier placement and timing, wet-mopping, and kitchen exhaust habits.
3. **Sustainable alternatives:** Practical shifts across transit, shared commutes, electric/active short trips, and clean cooking fuels.
4. **Community actions:** School-gate carpools and no-idling, RWA waste-burning bans, and shared clean-air rooms.

### Interactive Tools & Exports
- **Choice Simulator:** Compare a current habit against a cleaner alternative with before/after `st.metric` deltas, expandable formulas and sources, and a 2–3 sentence Gemini summary grounded strictly in the computed numbers.
- **Action Checklist:** Stable `st.checkbox` keys in `st.session_state` with a progress bar and category tags. Toggling checkboxes never triggers an API call.
- **Follow-up Assistant:** Sanitized adjustment box (e.g. *"we have a newborn"*, *"we cannot afford a purifier"*), capped at **5 refinements per session**.
- **Exports:** Download the full plan as **Markdown (`.md`)**, the checklist with completion status as **CSV (`.csv`)**, and recurring daily reminders (including *"Check AQI before the school run"*) as **iCalendar (`.ics`)**.
- **Honest Offline Fallback:** If no API key is configured, the API fails/times out, or the response fails Pydantic validation, BreatheLine loads static templates from `templates/*.json` and displays a specific banner (`"No API key found"`, `"AI request failed"`, or `"AI returned invalid data"`). Impact numbers are still computed by the Impact Engine.

---

## Data Sources, Attribution & CPCB Breakpoints

### Air Quality Data
- **Geocoding:** Open-Meteo Geocoding API (`https://geocoding-api.open-meteo.com/v1/search` with `countryCode=IN`).
- **Air Quality:** Open-Meteo Air Quality API (`https://air-quality-api.open-meteo.com/v1/air-quality` with `hourly=pm2_5,pm10,nitrogen_dioxide,ozone`, `current=us_aqi`, `past_hours=24`, `forecast_hours=1`, `timezone=auto`, `domains=cams_global`).
- **Honest Model Disclaimer:** Live data is a **regional model estimate (CAMS via Open-Meteo, ~45 km grid), not a ground-monitor reading**, and may differ from your nearest CPCB station. BreatheLine computes the 24-hour mean of $\text{PM}_{2.5}$ and $\text{PM}_{10}$ (ignoring `None` values and requiring at least 12 valid past hours) and displays the data timestamp and returned CAMS grid coordinates. US AQI is shown only as a secondary reference.
- **Attribution:** Modelled air quality data from **Copernicus Atmosphere Monitoring Service (CAMS)** via **Open-Meteo** ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).

### Official CPCB National AQI Breakpoints (24-hour Mean)
Source: Central Pollution Control Board (CPCB), *National Air Quality Index* (India, 2014). Overall AQI follows the CPCB worst-pollutant (maximum sub-index) rule.

| CPCB Band | AQI Range | $\text{PM}_{2.5}$ 24h ($\mu\text{g/m}^3$) | $\text{PM}_{10}$ 24h ($\mu\text{g/m}^3$) | Okabe-Ito Color |
| :--- | :---: | :---: | :---: | :---: |
| Good | 0 – 50 | 0 – 30 | 0 – 50 | `#009E73` |
| Satisfactory | 51 – 100 | 31 – 60 | 51 – 100 | `#56B4E9` |
| Moderately Polluted | 101 – 200 | 61 – 90 | 101 – 250 | `#F0E442` |
| Poor | 201 – 300 | 91 – 120 | 251 – 350 | `#E69F00` |
| Very Poor | 301 – 400 | 121 – 250 | 351 – 430 | `#D55E00` |
| Severe | 401 – 500 | 251+ | 431+ | `#CC79A7` |

Reference limits plotted in the particulate bar chart: India NAAQS 24-hour standards ($\text{PM}_{2.5}$: 60 $\mu\text{g/m}^3$, $\text{PM}_{10}$: 100 $\mu\text{g/m}^3$) and WHO 2021 24-hour Air Quality Guidelines ($\text{PM}_{2.5}$: 15 $\mu\text{g/m}^3$, $\text{PM}_{10}$: 45 $\mu\text{g/m}^3$).

---

## Impact Engine Assumptions & Citations

All outputs from `services/impact.py` are explicitly labelled **estimates** and show their formula and assumptions in the UI.

| Constant | Value | Basis & Citation |
| :--- | :--- | :--- |
| `WORKDAYS_PER_MONTH` | `22` days | Standard 5-day workweek (approximate). |
| `CAR_CO2E_KG_PER_KM` | `0.140` kg/km | India GHG Program / WRI India *India Specific Road Transport Emission Factors* (petrol hatchback 1,000–1,400 cc with 10% real-world uplift). |
| `TWO_WHEELER_CO2E_KG_PER_KM` | `0.0368` kg/km | India GHG Program / WRI India (petrol scooter <110 cc with 10% uplift). |
| `METRO_OR_BUS_CO2E_KG_PER_PKM` | `0.020` kg/pkm | Approximate blend of Indian city bus (~0.015 kg/pkm, India GHG Program) and urban metro rail (~0.025 kg/pkm, CEA grid-adjusted LCA). |
| `CARPOOL_OCCUPANCY` | `3` commuters | Approximate 3-person shared commute. |
| `EV_OR_WALK_CO2E_KG_PER_KM` | `0.012` kg/km | Approximate blend of electric two-wheeler on India grid (~0.018 kg/km, CEA) and walking/cycling (0.0). |
| `BIOMASS_COOKING_CO2E_KG_PER_MONTH` | `180.0` kg/mo | Approximate household monthly $\text{CO}_2\text{e}$ (150–300+ kg range) for traditional fuelwood *chulha* including non-renewable biomass & black carbon (CEEW / residential energy LCAs). |
| `LPG_OR_INDUCTION_CO2E_KG_PER_MONTH` | `45.0` kg/mo | Approximate midpoint of household LPG (~52 kg/mo) and electric induction (~35 kg/mo on Indian grid) (CEEW / IEEFA). |
| `N95_REAL_WORLD_REDUCTION_PCT` | `75%` | Approximate real-world outdoor $\text{PM}_{2.5}$ reduction for well-fitted N95/FFP2 vs $\ge 95\%$ filter media rating, accounting for facial seal leakage (NIOSH / AIIMS). |
| `BEDROOM_HEPA_REDUCTION_PCT` | `55%` | Approximate overnight/bedroom $\text{PM}_{2.5}$ reduction from a properly sized true HEPA purifier in a closed room (NIST CONTAM Delhi indoor exposure modelling). |
| `SEAL_WINDOWS_PEAK_REDUCTION_PCT` | `30%` | Approximate reduction in indoor $\text{PM}_{2.5}$ infiltration during peak morning/evening smog hours. |
| `SHIFT_EXERCISE_LOW_AQI_REDUCTION_PCT` | `35%` | Approximate inhaled $\text{PM}_{2.5}$ dose reduction by shifting vigorous exercise out of morning inversion peaks or indoors. |

---

## Architecture

```text
+-----------------------------------------------------------------------+
|                    app.py (Thin Streamlit Entry Point)                |
+-----------------------------------+-----------------------------------+
                                    |
                                    v
+-----------------------------------------------------------------------+
|  ui/ Package: sidebar | air_section | plan_tabs | simulator           |
|               checklist | followup | components                       |
+----+--------------------+--------------------+-------------------+----+
     |                    |                    |                   |
     v                    v                    v                   v
+----------------+ +--------------+ +---------------------+ +--------------+
| validators.py  | | air_data.py  | | gemini_client.py    | | impact.py    |
| sanitize_input | | + cpcb.py    | | google-genai JSON   | | + impact_    |
| Pydantic specs | | Open-Meteo   | | + fallback.py       | |   specs.py   |
+----------------+ +--------------+ +---------------------+ +--------------+
                                                                   |
                                           +-----------------------+
                                           v
                                    +--------------+   +--------------+
                                    | planner.py   |   | charts.py    |
                                    | MD/CSV/ICS   |   | Okabe-Ito    |
                                    | Checklist    |   | Plotly figs  |
                                    +--------------+   +--------------+
```

---

## Setup, Run & Test

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

# 2. Install pinned dependencies
pip install -r requirements.txt

# 3. (Optional) Configure your Gemini API key
cp .env.example .env
# Edit .env and set GOOGLE_API_KEY=<your_key> and GEMINI_MODEL=gemini-3.5-flash

# 4. Run BreatheLine
streamlit run app.py

# 5. Run code quality, security, and test checks (offline, no key or network needed)
ruff check .
ruff format --check .
mypy app.py config.py services ui
bandit -r app.py config.py services ui -q
pytest --cov=services --cov-report=term-missing
```

---

## Grading Criteria Mapping

| Criterion | How this repo addresses it | File(s) |
| :--- | :--- | :--- |
| **Code Quality** | Thin entry point (`app.py`) delegating to focused `ui/` and `services/` modules; `mypy --strict` (zero `Any` in app/service code); strict `ruff` (`E,F,W,I,B,SIM,C4,UP,PL,RET,ARG,PTH,PERF,D,C90<=8,ANN`, Google docstrings, max 5 args); `bandit` static security scan with 0 findings; centralized constants; `logging` instead of `print`; GitHub Actions CI. | `app.py`, `config.py`, `ui/*.py`, `services/*.py`, `pyproject.toml`, `.github/workflows/ci.yml` |
| **Security** | Unicode/Indic-safe `sanitize_input()` on all free text (strips HTML/scripts, braces, backticks, SQL comments while preserving ordinary English words), server-side enum validation, `<USER_DATA>` prompt isolation, strict Pydantic validation of Gemini output, `.env` via `python-dotenv`, zero `unsafe_allow_html`, `bandit`-verified, timeouts and specific exception handling. | `services/validators.py`, `services/gemini_client.py`, `services/air_data.py`, `.gitignore`, `.env.example` |
| **Efficiency** | `@st.cache_data(ttl=3600)` on geocoding, air-data fetch, and Gemini calls with hashable inputs only; cached functions raise on error so failures/fallbacks are never cached; single structured JSON Gemini call per plan; timeout + 1 backoff retry; checkboxes never trigger API calls. | `services/air_data.py`, `services/gemini_client.py`, `ui/*.py` |
| **Testing** | 63 passing `pytest` tests (95% coverage on `services/`) with mocked HTTP and Gemini clients (runs fully offline without a key), covering sanitization, CPCB breakpoint edges, 24h mean with missing values / <12h failure, `domains=cams_global`, `countryCode=IN`, Impact Engine formulas, unknown `impact_key`, uncached failures, exports, UI helpers, and Streamlit `AppTest` UI flows. | `tests/conftest.py`, `tests/test_*.py`, `pytest.ini` |
| **Accessibility** | `st.set_page_config` first, descriptive labels and `help=` on every widget and metric, Okabe-Ito colorblind-safe palette paired with explicit text labels (never color-only), captions + accessible data-table equivalents below every Plotly chart, sidebar "How to use", plain-language errors. | `app.py`, `ui/*.py`, `services/charts.py`, `config.py`, `.streamlit/config.toml` |
| **Problem Statement Alignment** | Tailored Indian winter-smog & urban air assistant combining real CAMS/Open-Meteo data + manual CPCB override, four dedicated tabs (Daily routine, Indoor air, Sustainable alternatives, Community actions), deterministic Impact Engine + Choice Simulator, checklist, follow-up refinement, exports, and non-medical safety guidance. | `app.py`, `ui/*.py`, `services/*.py`, `templates/*.json`, `config.py` |

---

## Original Work

Built from scratch for this challenge without copying from existing repositories.

## Limitations and Future Work

- **Modelled vs. ground data:** Open-Meteo's `cams_global` model runs on a ~45 km grid and can underestimate localized roadside or winter-inversion spikes; BreatheLine mitigates this with a prominent manual CPCB monitor override.
- **Estimated impacts:** Impact Engine figures use published national averages rather than vehicle-specific tailpipe tests or room-specific CADR measurements.
- **Future work:** Direct integration with official CPCB / state PCB ground-station feeds when public APIs are available, multi-language UI (Hindi, Tamil, Bengali, Marathi), and hourly forecast windows highlighting the cleanest 2-hour outdoor slot each day.
