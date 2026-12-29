"""Freeze illustrative synthetic scenario predictions before reading measured outcomes.

A 500 m synthetic-cell dose sweep cannot validate a 150 m mixed-use sample.
No treatment intensity is inferred from measured LST.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from models.simulate import load_artifacts, apply_intervention
from pipeline.config import MODEL_FILE, SCALER_FILE, MODEL_DIR, city_features_file
from pipeline.acquire_interventions import REGISTRY

DOSES=(0.25,0.5,1.0)

def compare():
    model,scaler,features=load_artifacts()
    results=[]
    for site in json.loads(REGISTRY.read_text()):
        city=site.get("city")
        if not city:
            results.append({"site":site["id"],"status":"outside_synthetic_model_coverage"});continue
        path=city_features_file(city)
        frame=pd.read_parquet(path)
        lat,lon=site["lat"],site["lon"]
        distance=np.hypot((frame.centroid_lon-lon)*np.cos(np.radians(lat)),frame.centroid_lat-lat)*111320
        idx=distance.idxmin()
        row=frame.loc[[idx]].copy()
        if float(distance.loc[idx])>400:
            results.append({"site":site["id"],"status":"outside_synthetic_grid"});continue
        base=float(model.predict(scaler.transform(row[features].fillna(0)))[0])
        doses=[]
        for dose in DOSES:
            updated=apply_intervention(row,"tree_cover",dose,[row.grid_id.iloc[0]])
            prediction=float(model.predict(scaler.transform(updated[features].fillna(0)))[0])
            doses.append({"intensity":dose,"predicted_delta_c":prediction-base})
        results.append({"site":site["id"],"status":"illustrative_only","grid_id":str(row.grid_id.iloc[0]),
            "centroid_distance_m":float(distance.loc[idx]),"baseline_synthetic_lst_c":base,
            "scenario":"tree_cover","dose_sweep":doses,
            "feature_data_sha256":hashlib.sha256(path.read_bytes()).hexdigest()})
    return {"status":"not_validation","spatial_support_m":500,"measured_sample_m":150,
        "limitation":"Synthetic features and undocumented real treatment dose; no quantitative error, calibration or causal claim.",
        "model_sha256":hashlib.sha256(MODEL_FILE.read_bytes()).hexdigest(),
        "scaler_sha256":hashlib.sha256(SCALER_FILE.read_bytes()).hexdigest(),
        "feature_names_sha256":hashlib.sha256((MODEL_DIR/"feature_names.json").read_bytes()).hexdigest(),
        "results":results}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,default=Path("scenario-evidence"))
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    report=compare();(args.out/"scenario_comparison.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print(json.dumps(report,indent=2))
