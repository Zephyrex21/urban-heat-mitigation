<p align="center">
  <img src="docs/banner.svg" alt="Urban Heat Mitigation" width="100%">
</p>

<h1 align="center">Urban Heat Mitigation</h1>

<p align="center">
  <strong>Geospatial research studio for synthetic heat exploration, archived satellite comparison and hypothetical cooling scenarios.</strong><br>
  Explore heat exposure, understand its drivers, and evaluate practical mitigation strategies.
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

**Current status:** V2.0 — evidence-first research prototype.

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
Deck.gl and MapLibre provide interactive map rendering, while Recharts supports analytical comparisons.

### Temperature Context
The application distinguishes **land surface temperature (LST)** from air temperature so displayed measurements are interpreted correctly.

## Model & Evaluation

A single shared **XGBoost model** is trained across the supported cities instead of maintaining one independent model per city.

Evaluation uses a **leave-cities-out split**, testing whether the model can generalize to a city it did not see during training rather than measuring performance on a random sample from already-seen cities.

SHAP provides model attribution, not causal evidence. The model is trained on generated targets. Historical synthetic CV scores are not real-world accuracy; the stored single-scene Landsat comparisons show weak spatial agreement. Preprocessing was corrected for future training, but historical weights and metrics are unchanged.

### Evidence Lab

| Stored comparison evidence | Value |
| --- | --- |
| Cities with usable archived comparison | 19 / 20 |
| Unweighted mean city RMSE | 6.606 °C |
| Unweighted mean city MAE | 5.621 °C |
| Mean city correlation | −0.118 |

The interactive Evidence Lab reports per-city scene dates, coverage, error and correlation, alongside historical synthetic cross-validation. See [research methodology and limitations](docs/RESEARCH.md).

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

Run `python -m unittest discover -s tests -v` and `node --test frontend/tests/*.test.js`. CI also builds the frontend.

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
