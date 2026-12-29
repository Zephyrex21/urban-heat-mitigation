"""Reproducible evaluations on archived Landsat cell observations.

Two different tasks: same-scene buffered spatial interpolation and
whole-city transfer of a city-level temperature estimate. Neither is
a forecast or a validation of the synthetic XGBoost scenario model.
"""
import argparse
import hashlib
import json
import math
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from pipeline.config import CITIES, PROCESSED_DIR, MODEL_DIR

BLOCK_M = 3000
BUFFER_M = 1000
FOLDS = 5
NEIGHBORS = 12
MIN_OBSERVATIONS = 100
MIN_BLOCKS = 5
TRANSFER_NEIGHBORS = 5
DATE_KM_PER_DAY = 10


def normalize_number(value, digits):
    # Exact binary-float to decimal rounding, halfway away from zero;
    # matches the extraction cache's toFixed and avoids runtime tie drift.
    return float(Decimal.from_float(float(value)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP))


def centroid(ring):
    # Explicit left-to-right addition; Python 3.12 sum uses compensated
    # addition while the extraction cache uses sequential JS addition.
    x = y = 0.0
    for lon, lat, *_ in ring:
        x += lon
        y += lat
    return normalize_number(x / len(ring), 8), normalize_number(y / len(ring), 8)


def read_observations(path):
    """Use only finite numeric observed LST and valid polygon centroids.
    The same rounding is used in the compact, loss-controlled cache."""
    rows = []
    seen = set()
    for f in json.loads(path.read_text())["features"]:
        p = f["properties"]
        value = p.get("lst_satellite_c")
        if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
            continue
        geometry = f.get("geometry")
        if not geometry or geometry.get("type") != "Polygon":
            raise ValueError("Expected a Polygon observation grid")
        ring = geometry["coordinates"][0][:-1]
        if not ring:
            raise ValueError("Empty polygon ring")
        longitude, latitude = centroid(ring)
        if not (math.isfinite(longitude) and math.isfinite(latitude)):
            raise ValueError("Nonfinite centroid")
        if p["grid_id"] in seen:
            raise ValueError("Duplicate cell ID")
        seen.add(p["grid_id"])
        rows.append((p["grid_id"], longitude, latitude, normalize_number(value, 6)))
    return rows


def load_cache(path):
    import csv
    with path.open(newline="") as f:
        return [(r["grid_id"], float(r["longitude"]), float(r["latitude"]), float(r["lst"])) for r in csv.DictReader(f)]


def rows_digest(rows):
    canonical = "".join(f"{r[0]},{r[1]:.8f},{r[2]:.8f},{r[3]:.6f}\n" for r in rows)
    return hashlib.sha256(canonical.encode()).hexdigest()


def project_local(rows, center):
    lon0, lat0 = center
    a = np.asarray([(r[1], r[2]) for r in rows], dtype=float)
    return np.column_stack(((a[:, 0] - lon0) * 111320 * math.cos(math.radians(lat0)),
                            (a[:, 1] - lat0) * 110574))


def spatial_masks(xy, fold, block_m=BLOCK_M, buffer_m=BUFFER_M):
    """Assign complete grid blocks; remove training cells within the buffer
    of any held-out observed cell center. No labels are used in splitting."""
    blocks = np.floor(xy / block_m).astype(int)
    assignment = (blocks[:, 0] + 2 * blocks[:, 1]) % FOLDS
    test = assignment == fold
    train = ~test
    if test.any():
        distances, _ = cKDTree(xy[test]).query(xy[train], k=1)
        train[np.where(train)[0]] = distances >= buffer_m
    return train, test


def metrics(y, prediction):
    error = np.asarray(prediction) - np.asarray(y)
    return {"rmse_c": float(np.sqrt(np.mean(error**2))),
            "mae_c": float(np.mean(np.abs(error))),
            "bias_c": float(np.mean(error))}


def predict_neighbors(x_train, y_train, x_test):
    """Fixed parameters, no tuning on the test folds."""
    k = min(NEIGHBORS, len(y_train))
    distance, index = cKDTree(x_train).query(x_test, k=k)
    distance, index = np.asarray(distance), np.asarray(index)
    if k == 1:
        distance, index = distance[:, None], index[:, None]
    weights = 1 / np.maximum(distance, 1e-6)**2
    predictions = np.sum(weights * y_train[index], axis=1) / weights.sum(axis=1)
    return {"train_mean": np.full(len(x_test), np.mean(y_train)), "nearest": y_train[index[:, 0]],
            "idw": predictions}, distance[:, 0]


def evaluate_spatial(rows, center):
    if len(rows) < MIN_OBSERVATIONS:
        return {"status": "insufficient_observations", "tested_cells": 0}
    xy = project_local(rows, center)
    y = np.asarray([r[3] for r in rows])
    if len(np.unique(np.floor(xy / BLOCK_M), axis=0)) < MIN_BLOCKS:
        return {"status": "insufficient_blocks", "tested_cells": 0}
    names = ("train_mean", "nearest", "idw")
    predictions = {name: np.full(len(y), np.nan) for name in names}
    folds = []
    for fold in range(FOLDS):
        train, test = spatial_masks(xy, fold)
        if not test.any():
            continue
        if train.sum() < NEIGHBORS:
            folds.append({"fold": fold, "status": "insufficient_buffered_training", "test_cells": int(test.sum())})
            continue
        predicted, nearest = predict_neighbors(xy[train], y[train], xy[test])
        assert nearest.min() >= BUFFER_M - 1e-8
        for name in names:
            predictions[name][test] = predicted[name]
        folds.append({"fold": fold, "status": "evaluated", "train_cells": int(train.sum()),
                      "test_cells": int(test.sum()), "min_train_distance_m": float(nearest.min()),
                      "median_train_distance_m": float(np.median(nearest))})
    valid = np.isfinite(predictions["idw"])
    if not valid.any():
        return {"status": "no_eligible_folds", "tested_cells": 0, "folds": folds}
    return {"status": "evaluated", "tested_cells": int(valid.sum()), "folds": folds,
            "metrics": {name: metrics(y[valid], predictions[name][valid]) for name in names}}


def great_circle_km(a, b):
    a, b = np.radians(a), np.radians(b)
    dlat, dlon = b[:, 1] - a[1], b[:, 0] - a[0]
    h = np.sin(dlat / 2)**2 + np.cos(a[1]) * np.cos(b[:, 1]) * np.sin(dlon / 2)**2
    return 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(h, 0, 1)))


def evaluate_transfer(cities):
    """Train on observed means from other cities only. Location and scene
    date are known at test time; target city temperatures are not inputs."""
    usable = [c for c in cities if c["observations"] >= MIN_OBSERVATIONS and c["date"]]
    rows = []
    for test in usable:
        train = [c for c in usable if c["city_id"] != test["city_id"]]
        if len(train) < TRANSFER_NEIGHBORS:
            continue
        means = np.asarray([c["observed_mean_c"] for c in train])
        geographic = great_circle_km(np.asarray(test["center"]), np.asarray([c["center"] for c in train]))
        test_date = datetime.fromisoformat(test["date"])
        days = np.array([abs((datetime.fromisoformat(c["date"]) - test_date).days) for c in train])
        distances = np.hypot(geographic, DATE_KM_PER_DAY * days)
        idx = np.argsort(distances)[:TRANSFER_NEIGHBORS]
        weights = 1 / np.maximum(distances[idx], 1e-6)**2
        rows.append({"city_id": test["city_id"], "observed_mean_c": test["observed_mean_c"],
                     "train_mean_c": float(means.mean()),
                     "geo_date_idw_c": float(np.sum(weights*means[idx])/weights.sum()),
                     "training_cities": len(train)})
    y = np.array([r["observed_mean_c"] for r in rows])
    return {"cities_tested": len(rows), "rows": rows,
            "metrics": {name: metrics(y, [r[name+"_c"] for r in rows])
                        for name in ("train_mean", "geo_date_idw")} if rows else {},
            "excluded_cities": [c["city_id"] for c in cities if c not in usable]}


def aggregate_spatial(cities):
    evaluated = [c["spatial"] for c in cities if c["spatial"]["tested_cells"]]
    n = sum(c["tested_cells"] for c in evaluated)
    results = {}
    for name in ("train_mean", "nearest", "idw"):
        if not n:
            break
        results[name] = {
            "pooled_rmse_c": math.sqrt(sum(c["tested_cells"]*c["metrics"][name]["rmse_c"]**2 for c in evaluated)/n),
            "pooled_mae_c": sum(c["tested_cells"]*c["metrics"][name]["mae_c"] for c in evaluated)/n,
            "mean_city_rmse_c": float(np.mean([c["metrics"][name]["rmse_c"] for c in evaluated])),
        }
    return {"cities_tested": len(evaluated), "tested_cells": n, "metrics": results}


def run(cache_dir=None):
    cache_manifest = json.loads((cache_dir/"source.json").read_text()) if cache_dir else {}
    cities = []
    for city_id, city in sorted(CITIES.items()):
        root = PROCESSED_DIR / city_id
        path = root / "landsat_validation.geojson"
        meta_path = root / "landsat_validation_meta.json"
        if not meta_path.exists():
            continue
        meta = json.loads(meta_path.read_text())
        if cache_dir:
            rows = load_cache(cache_dir/f"{city_id}.csv")
            blob = cache_manifest["blobs"][city_id]
        else:
            rows = read_observations(path)
            data = path.read_bytes()
            blob = hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()
        if len(rows) != meta["cells_covered"]:
            raise ValueError(f"{city_id}: metadata coverage mismatch, {len(rows)} vs {meta['cells_covered']}")
        if len(set(r[0] for r in rows)) != len(rows):
            raise ValueError(f"{city_id}: duplicate grid IDs")
        cities.append({"city_id": city_id, "city": city["name"], "center": list(city["center"]),
                       "date": meta.get("scene_datetime", "")[:10], "scene_id": meta["scene_id"],
                       "observations": len(rows), "total_cells": meta["total_cells"],
                       "observed_mean_c": float(np.mean([r[3] for r in rows])) if rows else None,
                       "source_git_blob": blob, "normalized_observations_sha256": rows_digest(rows),
                       "spatial": evaluate_spatial(rows, city["center"])})
    return {"protocol_version": "1.0", "source_commit": cache_manifest.get("source_commit"),
            "observations": sum(c["observations"] for c in cities),
            "cities_with_observations": sum(c["observations"] > 0 for c in cities),
            "parameters": {"block_m": BLOCK_M, "buffer_m": BUFFER_M, "folds": FOLDS, "neighbors": NEIGHBORS,
                           "min_observations": MIN_OBSERVATIONS, "min_blocks": MIN_BLOCKS,
                           "transfer_neighbors": TRANSFER_NEIGHBORS,"date_km_per_day": DATE_KM_PER_DAY},
            "spatial": aggregate_spatial(cities), "transfer": evaluate_transfer(cities), "cities": cities,
            "scope": "Archived single-scene LST; not a temporal forecast, causal intervention validation, or independent validation of synthetic XGBoost.",
            "quality_limits": "Existing observations have not been reprocessed with pixel-level QA; scene coverage varies. The same-scene task benefits from nearby observations."}


def verify_report(expected, actual, path="report"):
    """Compare source identities, fold counts and metrics; numerical tolerance
    allows small floating-point differences across supported SciPy builds."""
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or set(expected) != set(actual):
            raise ValueError(f"{path}: keys differ")
        for key in expected:
            if path == "report" and key == "source_commit":
                continue
            verify_report(expected[key], actual[key], path+"."+key)
    elif isinstance(expected, list):
        if not isinstance(actual, list) or len(expected) != len(actual):
            raise ValueError(f"{path}: list length differs")
        for i, (left, right) in enumerate(zip(expected, actual)):
            verify_report(left, right, f"{path}[{i}]")
    elif isinstance(expected, float):
        if not isinstance(actual, (int, float)) or not math.isclose(expected, actual, abs_tol=1e-7, rel_tol=1e-7):
            raise ValueError(f"{path}: metric differs ({expected} vs {actual})")
    elif expected != actual:
        raise ValueError(f"{path}: {expected!r} != {actual!r}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, help="Optional normalized observation CSVs with source manifest")
    parser.add_argument("--output", type=Path, default=MODEL_DIR/"observed_validation.json")
    parser.add_argument("--verify", action="store_true", help="Recompute and compare against existing output instead of overwriting")
    args = parser.parse_args()
    report = run(args.cache_dir)
    if args.verify:
        verify_report(json.loads(args.output.read_text()), report)
        print("Observed benchmark replay verified.")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k:report[k] for k in ("observations", "cities_with_observations", "spatial", "transfer") if k != "transfer"}, indent=2))
    print("Transfer:", json.dumps(report["transfer"]["metrics"], indent=2))
