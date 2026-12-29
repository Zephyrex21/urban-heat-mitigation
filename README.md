<p align="center">
  <img src="docs/banner.svg" alt="Urban Heat Mitigation" width="100%">
</p>

<h1 align="center">Urban Heat Mitigation</h1>

<p align="center">
  <strong>Geospatial research studio for synthetic heat exploration, archived satellite comparison and hypothetical cooling scenarios.</strong><br>
  Inspect surface temperature observations, model behavior and hypothetical intervention scenarios.
</p>

<p align="center">
  <a href="https://urban-heat-mitigation-mu.vercel.app/">Live Demo</a> ·
  <a href="https://urban-heat-api.onrender.com/docs">API Documentation</a>
</p>

![CI](https://github.com/Zephyrex21/urban-heat-mitigation/actions/workflows/ci.yml/badge.svg)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.x-3776AB?logo=python&logoColor=white)


## Overview

Urban Heat Mitigation combines geospatial data, machine learning, explainability, and interactive visualization to analyze urban heat patterns across **20 Indian cities**.

A shared **XGBoost model** analyzes grid-level heat drivers, **SHAP** explains model predictions, and a scenario engine simulates cooling interventions such as increased tree cover and reflective roofs.

**Current status:** V2.4 — evidence-first research prototype with a multi-date satellite benchmark, public intervention pilot, cross-study field mitigation benchmark and separate synthetic scenario engine.

## Architecture

<p align="center">
  <img src="docs/architecture.svg" alt="Urban Heat Mitigation architecture" width="100%">
</p>

### End-to-end flow

```text
City / spatial data
        ↓
Feature engineering + GeoParquet
        ↓
Shared XGBoost model
        ↓
Heat prediction + SHAP explanations
        ↓
FastAPI
        ↓
React + Deck.gl + MapLibre
        ↓
Heat maps → driver analysis → mitigation scenarios
```

## Core Capabilities

### Heat Mapping
Interactive spatial grids visualize synthetic LST, archived Landsat LST, signed spatial differences, and relative hotspot tiers on a fixed color scale. Inspect individual cells and adjust overlay opacity.

### Driver Analysis
SHAP-based explanations show which features contribute to heat predictions at the grid-cell level.

### Cooling Scenario Builder
Explore hypothetical model sensitivities using synchronized before/after maps, a delta overlay, cell targeting and downloadable JSON experiments. Costs and cooling effects are illustrative, not validated impact forecasts.

### Spatial Visualization
Deck.gl and MapLibre provide interactive map rendering, with a Canvas 2D cell fallback on devices without WebGL. Recharts supports analytical comparisons.

### Temperature Context
The application distinguishes **land surface temperature (LST)** from air temperature so displayed measurements are interpreted correctly.

## Model & Evaluation

A single shared **XGBoost model** is trained across the supported cities instead of maintaining one independent model per city.

Evaluation uses a **leave-cities-out split**, testing whether the model can generalize to a city it did not see during training rather than measuring performance on a random sample from already-seen cities.

SHAP provides model attribution, not causal evidence. The model is trained on generated targets. Historical synthetic CV scores are not real-world accuracy; the stored single-scene Landsat comparisons show weak spatial agreement. Preprocessing was corrected for future training, but historical weights and metrics are unchanged.

### Real-world observed-data evaluation (V2.1)

The evaluation runs on **41,431 actual archived Landsat cell observations** across 19 cities. The observed-data models are separate from the synthetic XGBoost scenario model.

| Evaluation task | Baseline RMSE | Observed-data model RMSE | Relative reduction |
| --- | ---: | ---: | ---: |
| Buffered same-scene cell interpolation (41,398 held-out cells, 18 cities) | 4.03 °C | **3.03 °C** | 24.8% |
| Leave-one-city-out observed scene mean (18 cities) | 5.77 °C | **5.40 °C** | 6.4% |

The first task uses location-weighted interpolation of real training observations with five spatial folds, 3 km blocks and a minimum 1 km gap to training cell centers. The second predicts the held-out city's observed scene mean using other cities' observations and geographic/acquisition-date distances. The respective baselines use the training-cell mean and the other-city mean. These tasks are distinct; the values are not comparable to the original synthetic-vs-satellite disagreement as a before-and-after accuracy gain.

Results, per-city metrics, exclusions, fold sizes, distance checks and source hashes are stored in [observed_validation.json](models/artifacts/observed_validation.json) and are visible in the [Evidence Lab](https://urban-heat-mitigation-mu.vercel.app/evidence). CI recomputes the benchmark from the original archived observations rather than trusting a hand-written score.

```sh
python -m models.validate_observed --verify
```

**Limits:** archived single scenes have not been reprocessed for pixel-level QA, and nearby same-scene measurements support the interpolation task. The transfer result predicts city means, not unseen-city cells. Neither task establishes temporal forecasting accuracy, real-world XGBoost accuracy, or actual intervention effectiveness.

### Multi-date real-data research (V2.2)

A separate [research pipeline](docs/OBSERVED_RESEARCH.md) acquires actual USGS Landsat 8/9 L2SP temperatures, optical indices and ESA WorldCover 2021 land-cover fractions across six pilot cities and two years, enforcing per-pixel QA and per-cell coverage. Fixed supervised models compare season-average, geography, land-cover and optical features with held-out year and joint city/year splits. The [research workflow](https://github.com/Zephyrex21/urban-heat-mitigation/actions/workflows/observed-research.yml) saves extracted data, provenance and evaluated model artifacts. The first executed pilot obtained **18,420 quality-screened cell-date observations, 16 city-scenes and six cities**. Five cities and 7,135 cell-date records were eligible for held-out-year evaluation. Actual results below use 2024 training and 2025 testing; they are not synthetic model scores.

| Held-out 2025 task | Seasonal baseline RMSE | Geographic + WorldCover | Full optical model RMSE |
| --- | ---: | ---: | ---: |
| Known cities | 8.247 °C | **3.224 °C** | 3.258 °C |
| Completely unseen cities | 9.775 °C | 8.443 °C | **7.991 °C** |

The full model reduces pooled RMSE 60.5% and 18.2% respectively relative to the seasonal baseline. Unseen-city error is still substantial; monsoon test observations were absent, and winter/post-monsoon testing is concentrated in Kolkata. No year-round generalization or causal cooling claim is made. See the [actual workflow run](https://github.com/Zephyrex21/urban-heat-mitigation/actions/runs/52472227523), [report](models/artifacts/observed_supervised.json), and [compressed extracted inputs](data/research/pilot).

#### Targeted seasonal expansion (executed)

The [second acquisition run](https://github.com/Zephyrex21/urban-heat-mitigation/actions/runs/52503972306) retained every accepted pilot scene and tried additional candidates for missing windows, without loosening QA. **21,506 real cell dates, 18 city-scenes, 8,660 held-out cell dates across five eligible cities and eight 2025 scenes.** The full model achieved:

| Expanded evaluation | Seasonal baseline RMSE | Geographic + WorldCover | Full optical model RMSE |
| --- | ---: | ---: | ---: |
| Known cities, held-out 2025 | 6.985 °C | **2.978 °C** | 3.165 °C |
| Completely unseen cities, held-out 2025 | 9.109 °C | 7.726 °C | **7.454 °C** |

Full-model reductions versus the respective baseline are 54.7% and 18.2%. Different scene coverage means this is not a like-for-like error reduction against the initial pilot. Monsoon test coverage remains absent; winter and unseen-city transfer remain challenging. Both reports are permanently preserved; the [Evidence Lab](https://urban-heat-mitigation-mu.vercel.app/evidence) presents the expanded report. [Expanded dataset](data/research/expanded) · [Expanded result](models/artifacts/observed_supervised_expanded.json) · [Expanded final model](models/artifacts/observed_model_expanded.joblib).

### Public cooling intervention pilot (V2.3)

Five documented park transformations were screened using public project records and a fixed archive protocol. The study acquired **2,875 quality-screened cell-date observations across 7 scenes**; Bopal Ecology Park has a complete exploratory comparison (*−1.01 °C* relative to four fixed matched controls; pre-period gap change +0.52 °C). The other projects lacked adequate annual coverage. This is surface temperature at a 150 m point-centered sample, not an independently established causal cooling effect.

The original synthetic tree-cover simulator was also evaluated independently at 25%, 50%, and 100% intensity for the two Indian sites. Different geographic support, synthetic inputs, and unknown real intervention intensity mean the dose sweep is **not a calibrated comparison** and no mitigation model accuracy is claimed.

[Public intervention study](docs/INTERVENTION_PILOT.md) · [Data, source registry and logs](data/research/interventions) · [Measured pilot report](models/artifacts/intervention_pilot.json) · [Frozen illustrative scenario predictions](models/artifacts/intervention_scenario_comparison.json). The separate [confirmatory input template](data/research/intervention_evidence_template.csv) remains unpopulated because independently verified treatment boundaries, controls and dose are not yet established.

### Measured field mitigation benchmark (V2.4)

Three independently published studies (Phoenix, San Antonio and Pacoima) supply **42 site-period pavement surface-temperature contrasts across 15 sampled locations**. The benchmark aggregates Phoenix traverses, retains all eight San Antonio warming contrasts, holds entire sites out and tests a Phoenix-trained model on two external studies. Within-study time-of-day RMSE is 2.082°C versus 3.193°C for zero effect. External transfer fails in San Antonio (5.046°C versus 1.984°C), so the system abstains from transferable quantitative cooling predictions. A separate, post-hoc albedo diagnostic uses three measured site albedos and six daytime contrasts, with all 27 assumed forcing/conductance settings reported. The fixed-physics reference RMSE is 2.198°C versus 3.485°C for zero effect.

These are pavement-level observational contrasts, **not** validation of the synthetic scenario engine, India-wide satellite LST or causal cooling. Pacoima is one illustrative transect, not six independent projects. [Methodology](docs/FIELD_MITIGATION.md) · [Source tables and provenance](data/research/field_mitigation) · [Reproducible results](models/artifacts/field_mitigation.json).

### Evidence Lab — original synthetic comparison

| Stored comparison evidence | Value |
| --- | --- |
| Cities with usable archived comparison | 19 / 20 |
| Unweighted mean city RMSE | 6.606 °C |
| Unweighted mean city MAE | 5.621 °C |
| Mean city correlation | −0.118 |

The interactive Evidence Lab presents source scene dates, coverage, errors, historical synthetic cross-validation and separate observed-data benchmarks. See [research methodology and limitations](docs/RESEARCH.md).

## Tech Stack

| Layer | Technology |
| --- | --- |
| ML | XGBoost, SHAP |
| Geospatial | GeoPandas, GeoParquet |
| Backend | FastAPI, Python |
| Frontend | React, Vite |
| Maps | Deck.gl, MapLibre GL |
| Charts | Recharts |
| Storage | GeoParquet flat files |
| Deployment | Vercel + Render |

## Quality checks

Run `python -m unittest discover -s tests -v`, `python -m models.validate_observed --verify` and `node --test frontend/tests/*.test.js`. CI also builds the frontend. Both the archived benchmark and observed supervised replay verify the source data identities and computed report against the committed artifacts. Run `OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python -m models.train_observed --data data/research/pilot --verify models/artifacts/observed_supervised.json` in the pinned research environment. Replay the expanded snapshot using `--data data/research/expanded --verify models/artifacts/observed_supervised_expanded.json` instead.

### Research branch provenance

The following experimental branch tips have been consolidated into the release history while retaining the newer, tested implementation on `main`. Their original commits remain available for reproducibility.

| Research branch | Original tip | Disposition |
| --- | --- | --- |
| Observed pilot | [`ba3c9ff`](https://github.com/Zephyrex21/urban-heat-mitigation/commit/ba3c9fffdabebce8fdd88f419580ced462cf4570) | Merged in PR #1 |
| Observed expansion | [`5376c94`](https://github.com/Zephyrex21/urban-heat-mitigation/commit/5376c94552dc308ba4f7a7918ade7fe6d1adb90c) | All three changed files identical to V2.4 |
| Intervention evidence | [`42b48db`](https://github.com/Zephyrex21/urban-heat-mitigation/commit/42b48db09524c45fa16848644aef4fbf7a1f8b76) | Superseded by expanded acquisition and verified archive replay |
| Intervention expansion | [`eba3dc7`](https://github.com/Zephyrex21/urban-heat-mitigation/commit/eba3dc7088b7ac39363302dce09462308e82e94f) | Acquisition and workflow retained; stronger validation and results on main |
| Field mitigation benchmark | [`5df952d`](https://github.com/Zephyrex21/urban-heat-mitigation/commit/5df952d2d842e19d809947f0c60e17356c6e1fa1) | Experimental workbook downloader failed; retained as historical provenance only. Published table snapshots and replay replace it. |

This consolidation does not change the scientific results, datasets, production application or CI checks.

## Run Locally

The repository includes processed data and trained model artifacts required to run the application locally.

### Backend

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
source venv/bin/activate
```

Install dependencies and start the API:

```bash
pip install -r requirements.txt
uvicorn api.main:app --reload --port 8000
```

### Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` and select a city from the application.

## Project Structure

```text
api/        FastAPI routes for grids, hotspots, drivers and scenarios
pipeline/   Data preparation and feature engineering
models/     XGBoost training, SHAP analysis and model artifacts
data/       Per-city processed grids and scenario presets
frontend/   React + Vite application
```

## API

The backend exposes city-scoped endpoints for the main analysis workflow, including:

- Heat-map grid data
- Hotspot information
- Driver / SHAP analysis
- Cooling scenarios

Each endpoint accepts a city identifier so the same analysis pipeline can serve all supported cities.

Interactive API documentation is available at the deployed FastAPI `/docs` endpoint.

## Deployment

- **Frontend:** Vercel
- **Backend:** Render
- **Data / model artifacts:** repository-hosted flat files and trained artifacts

## License

No license file is currently present; consult the repository owner before redistribution.

---

<p align="center">
  <a href="https://urban-heat-mitigation-mu.vercel.app/">Live Demo</a> ·
  <a href="https://urban-heat-api.onrender.com/docs">API Docs</a>
</p>
