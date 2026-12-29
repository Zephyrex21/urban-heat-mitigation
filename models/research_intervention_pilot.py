"""Exploratory matched before/after LST comparison, explicitly not causal validation."""
import argparse
import hashlib
import gzip
import io
import json
from pathlib import Path
import numpy as np
import pandas as pd
from pipeline.acquire_interventions import REGISTRY, N, CELL

CENTER=f"{N//2}:{N//2}"
FEATURES=["lst_c","ndvi","ndbi","mndwi"]
SCALES=np.array([3.,.15,.15,.15])
MIN_CONTROLS=4
MAX_CONTROLS=8

def assess(site,frame):
    result={"site":site["id"],"status":"insufficient","risk":site["risk"],
            "prediction_status":"not_comparable: no independently documented treatment dose and matched 500m simulation footprint"}
    years=site["pre"]+site["post"]
    if frame.empty or not set(years).issubset(set(frame.year)):return {**result,"reason":"missing annual scenes"}
    if frame.duplicated(["year","cell_id"]).any():raise ValueError("Duplicate cell-year observations")
    if "site" in frame and not frame.site.eq(site["id"]).all():raise ValueError("Site mismatch")
    if "scene_id" in frame and (frame.groupby("year").scene_id.nunique()!=1).any():
        raise ValueError("Expected one fixed annual scene")
    if "coverage" in frame and not frame.coverage.between(.7,1).all():raise ValueError("Invalid QA coverage")
    if not np.isfinite(frame[FEATURES].to_numpy(dtype=float)).all():raise ValueError("Missing/nonfinite observations")
    # Candidates and distances based on first pre-period only, independent of later outcomes.
    first=frame[frame.year==years[0]].set_index("cell_id")
    if CENTER not in first.index:return {**result,"reason":"missing treated core"}
    dist=np.hypot(first.x-N//2,first.y-N//2)*CELL
    matrix=first[FEATURES].to_numpy(dtype=float)
    baseline=first.loc[CENTER,FEATURES].to_numpy(dtype=float)
    score=pd.Series(np.sqrt(np.sum(((matrix-baseline)/SCALES)**2,axis=1)),index=first.index)
    candidates=first.assign(score=score,dist=dist).query("dist >= 600 and dist <= 1450 and score <= 2")
    # Spatially separate controls by >=300 m, so adjacent pixels do not dominate.
    controls=[]
    for cid,row in candidates.sort_values(["score","dist"]).iterrows():
        if all(np.hypot(row.x-first.loc[c,"x"],row.y-first.loc[c,"y"])*CELL>=300 for c in controls):
            controls.append(cid)
        if len(controls)==MAX_CONTROLS:break
    result["matched_controls_fixed"]=controls
    if len(controls)<MIN_CONTROLS:return {**result,"reason":"too few pre-matched controls"}
    wide=frame.pivot(index="cell_id",columns="year",values="lst_c").reindex(columns=years)
    common=[c for c in controls if c in wide.index and wide.loc[c].notna().all()]
    result["complete_controls"]=common
    if CENTER not in wide.index or wide.loc[CENTER].isna().any() or len(common)<MIN_CONTROLS:
        return {**result,"reason":"missing fixed-control observations; no replacements"}
    treated=wide.loc[CENTER].to_numpy(float)
    control=wide.loc[common].mean(axis=0).to_numpy(float)
    gap=treated-control
    change=float(gap[2:].mean()-gap[:2].mean())
    placebo=float(gap[1]-gap[0])
    leave=[]
    for c in common:
        cc=wide.loc[[k for k in common if k!=c]].mean(axis=0).to_numpy(float)
        g=treated-cc
        leave.append(float(g[2:].mean()-g[:2].mean()))
    return {**result,"status":"exploratory" if abs(placebo)<=2 else "pretrend_failed",
        "years":years,"treated_lst_c":treated.tolist(),"control_lst_c":control.tolist(),
        "pretrend_placebo_c":placebo,"did_c":change,"leave_one_control_range_c":[min(leave),max(leave)],
        "matched_pre_scores":[float(score[c]) for c in common],
        "scene_dates":frame.groupby("year").date.first().reindex(years).tolist(),
        "treated_ndvi":frame[frame.cell_id==CENTER].set_index("year").ndvi.reindex(years).tolist()}

def canonical(value):
    if isinstance(value,float): return round(value,6)
    if isinstance(value,list): return [canonical(v) for v in value]
    if isinstance(value,dict): return {k:canonical(v) for k,v in value.items()}
    return value

def build(data,out,verify=None):
    results=[]
    for site in json.loads(REGISTRY.read_text()):
        meta_path=data/f"{site['id']}.json"
        csv_path=data/f"{site['id']}.csv"
        if not meta_path.exists():
            results.append({"site":site["id"],"status":"not_acquired","reason":"no acquisition manifest"});continue
        meta=json.loads(meta_path.read_text())
        compressed=csv_path.with_suffix(".csv.gz")
        raw=csv_path.read_bytes() if csv_path.exists() else gzip.decompress(compressed.read_bytes()) if compressed.exists() else None
        if raw is not None and hashlib.sha256(raw).hexdigest()!=meta["sha256"]:
            raise ValueError(f"CSV checksum mismatch: {site['id']}")
        if raw is None and meta["records"]:raise ValueError("Missing recorded observations")
        rows=pd.read_csv(io.BytesIO(raw)) if raw is not None else pd.DataFrame()
        if len(rows)!=meta["records"]:raise ValueError("Record count mismatch")
        result=assess(site,rows)
        result["records"]=len(rows);result["accepted_scenes"]=sum(a["status"]=="accepted" for a in meta["attempts"])
        result["data_sha256"]=meta["sha256"];results.append(result)
    report={"method":"point-centered exploratory two-pre/two-post matched DiD, annual same-season Landsat LST",
            "confirmatory_validation":False,"reason":"boundaries, untreated status and treatment dose are not independently established; no causal claims or pooled accuracy",
            "sites_screened":len(results),"records":sum(r.get("records",0) for r in results),
            "accepted_scenes":sum(r.get("accepted_scenes",0) for r in results),
            "exploratory_sites":sum(r["status"]=="exploratory" for r in results),"results":results}
    report=canonical(report)
    if verify:
        if report!=json.loads(verify.read_text()):raise ValueError("Archived intervention report does not reproduce")
    else:
        out.mkdir(parents=True,exist_ok=True)
        (out/"intervention_pilot.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k!="results"}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,default=Path("intervention-data"))
    p.add_argument("--out",type=Path,default=Path("intervention-results"));p.add_argument("--verify",type=Path);a=p.parse_args();build(a.data,a.out,a.verify)
