"""Archived Landsat comparison and reproducible evidence summaries."""
import json
import math
from functools import lru_cache
from statistics import mean
from fastapi import APIRouter, Depends, HTTPException
from pipeline.config import CITIES, PROCESSED_DIR, MODEL_DIR, city_grid_file
from api.deps import get_city_id

router = APIRouter(prefix="/api/v1/evidence", tags=["evidence"])


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def join_observations(grid, observations):
    """Join by ID, exclude invalid satellite values, use synthetic minus observed."""
    by_id = {f["properties"]["grid_id"]: f["properties"].get("lst_satellite_c")
             for f in observations["features"]}
    features = []
    for f in grid["features"]:
        p = f["properties"]
        observed = by_id.get(p["grid_id"])
        if not finite(observed) or not finite(p.get("lst_mean")):
            continue
        features.append({**f, "properties": {
            "grid_id": p["grid_id"], "lst_mean": p["lst_mean"],
            "lst_satellite_c": observed, "residual_c": round(p["lst_mean"] - observed, 3),
            "tier": p.get("tier"), "frac_vegetation": p.get("frac_vegetation"),
        }})
    return {"type": "FeatureCollection", "features": features}


@lru_cache(maxsize=2)
def evidence_cells(city_id):
    path = PROCESSED_DIR / city_id / "landsat_validation.geojson"
    if not path.exists():
        return None
    return join_observations(json.loads(city_grid_file(city_id).read_text()),
                             json.loads(path.read_text()))


@router.get("/cells")
def get_cells(city_id: str = Depends(get_city_id)):
    result = evidence_cells(city_id)
    if result is None or not result["features"]:
        raise HTTPException(404, "No usable archived Landsat cells for this city")
    return result


def summarize(rows):
    evaluated = [r for r in rows if r.get("metrics")]
    def avg(key):
        values = [r["metrics"].get(key) for r in evaluated]
        values = [v for v in values if finite(v)]
        return round(mean(values), 3) if values else None
    return {"cities": len(rows), "cities_with_comparison": len(evaluated),
            "mean_city_rmse_c": avg("rmse_c"), "mean_city_mae_c": avg("mae_c"),
            "mean_city_correlation": avg("correlation")}


@router.get("/report")
def report():
    rows = []
    for city_id, city in CITIES.items():
        path = PROCESSED_DIR / city_id / "landsat_validation_meta.json"
        m = json.loads(path.read_text()) if path.exists() else {}
        total, covered = m.get("total_cells", 0), m.get("cells_covered", 0)
        rows.append({"city_id": city_id, "city": city["name"], "scene_id": m.get("scene_id"),
                     "scene_datetime": m.get("scene_datetime"), "cells_covered": covered,
                     "total_cells": total, "coverage_pct": round(100 * covered / total, 2) if total else None,
                     "metrics": m.get("validation")})
    cv_path = MODEL_DIR / "cv_scores.json"
    cv = json.loads(cv_path.read_text()) if cv_path.exists() else {}
    observed_path = MODEL_DIR / "observed_validation.json"
    observed = json.loads(observed_path.read_text()) if observed_path.exists() else None
    supervised_path = MODEL_DIR / "observed_supervised.json"
    expanded_path = MODEL_DIR / "observed_supervised_expanded.json"
    intervention_path = MODEL_DIR / "intervention_validation.json"
    intervention_pilot_path = MODEL_DIR / "intervention_pilot.json"
    scenario_comparison_path = MODEL_DIR / "intervention_scenario_comparison.json"
    field_path = MODEL_DIR / "field_mitigation.json"
    supervised = json.loads(supervised_path.read_text()) if supervised_path.exists() else None
    expanded = json.loads(expanded_path.read_text()) if expanded_path.exists() else None
    intervention = json.loads(intervention_path.read_text()) if intervention_path.exists() else None
    return {"field_mitigation": json.loads(field_path.read_text()) if field_path.exists() else None,
            "intervention_pilot": json.loads(intervention_pilot_path.read_text()) if intervention_pilot_path.exists() else None,
            "intervention_scenarios": json.loads(scenario_comparison_path.read_text()) if scenario_comparison_path.exists() else None,
            "observed_supervised": expanded or supervised, "observed_supervised_pilot": supervised, "intervention_validation": intervention, "observed_validation": observed, "summary": summarize(rows), "cities": rows, "synthetic_cv_folds": cv,
            "cv_scope": "Stored historical leave-cities-out scores on generated data; not satellite model accuracy.",
            "comparison_scope": "One archived Landsat scene per available city, compared against synthetic LST; city averages are unweighted."}
