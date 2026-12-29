"""Independent intervention validation from measured treatment/control pairs.
No evidence is generated when externally observed intervention records are absent.
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
from models.validate_observed import metrics

REQUIRED = {"project_id","treated_site_id","control_site_id","intervention","source_url",
            "pre1_date","pre2_date","intervention_date","post_date",
            "treated_pre1_c","treated_pre2_c","treated_post_c",
            "control_pre1_c","control_pre2_c","control_post_c","predicted_delta_c",
            "outcome_type","independent_of_training","matched_acquisition"}
OUTCOME = "land_surface_temperature_c"
MIN_PROJECTS = 5
PRETREND_TOLERANCE_C = 2.0
def analyze(frame, seed=21):
    if not REQUIRED.issubset(frame.columns):raise ValueError("Required independent evidence columns missing")
    if frame.empty:raise ValueError("No measured intervention evidence")
    f=frame.copy()
    if f[list(REQUIRED)].isna().any().any():raise ValueError("Missing evidence")
    for key in ("project_id","treated_site_id","control_site_id","intervention","source_url"):
        if not f[key].astype(str).str.strip().ne("").all():raise ValueError("Blank provenance or identifier")
    if f.duplicated(["project_id","treated_site_id","control_site_id"]).any():raise ValueError("Repeated pair; aggregate replicates before analysis")
    if (f.treated_site_id==f.control_site_id).any():raise ValueError("Treatment/control site must differ")
    # A site reused in multiple nominal projects invalidates independent project bootstrap.
    sites=pd.concat([f[["project_id","treated_site_id"]].rename(columns={"treated_site_id":"site"}),
                     f[["project_id","control_site_id"]].rename(columns={"control_site_id":"site"})])
    if sites.groupby("site").project_id.nunique().max()>1:raise ValueError("Sites shared across independent projects")
    for key in ("independent_of_training","matched_acquisition"):
        if not f[key].astype(str).str.lower().eq("true").all():raise ValueError(f"{key} must be attested true")
    if not f.outcome_type.eq(OUTCOME).all():raise ValueError("Compare LST with LST, not air temperature")
    if not f.source_url.astype(str).str.startswith(("https://","http://")).all():raise ValueError("Evidence URL required")
    for k in ("pre1_date","pre2_date","intervention_date","post_date"):
        f[k]=pd.to_datetime(f[k],errors="raise",utc=True)
    if not ((f.pre1_date<f.pre2_date)&(f.pre2_date<f.intervention_date)&(f.intervention_date<=f.post_date)).all():
        raise ValueError("Dates must be ordered around the actual intervention")
    for k in [k for k in REQUIRED if k.endswith("_c")]:
        f[k]=pd.to_numeric(f[k],errors="raise")
        if not np.isfinite(f[k]).all():raise ValueError("Nonfinite outcome")
    temp_cols=[k for k in REQUIRED if k.endswith("_c") and k!="predicted_delta_c"]
    if not f[temp_cols].apply(lambda x:x.between(-40,80)).all().all():raise ValueError("Implausible LST")
    f["pretrend_c"]=(f.treated_pre2_c-f.treated_pre1_c)-(f.control_pre2_c-f.control_pre1_c)
    f["observed_did_c"]=(f.treated_post_c-f.treated_pre2_c)-(f.control_post_c-f.control_pre2_c)
    f["eligible"]=f.pretrend_c.abs()<=PRETREND_TOLERANCE_C
    eligible=f[f.eligible]
    result={"status":"insufficient_independent_projects","pairs_total":len(f),"pairs_eligible":len(eligible),
            "excluded_pretrend":int((~f.eligible).sum()),"pretrend_threshold_c":PRETREND_TOLERANCE_C,
            "projects_eligible":int(eligible.project_id.nunique()),"scope":"Matched difference-in-differences, not proof of causality. Parallel trends and absence of confounding remain assumptions.",
            "per_pair":f[["project_id","treated_site_id","control_site_id","intervention","source_url","pretrend_c","observed_did_c","predicted_delta_c","eligible"]].to_dict("records")}
    if eligible.project_id.nunique()<MIN_PROJECTS:return result
    projects=eligible.groupby("project_id")[["observed_did_c","predicted_delta_c"]].mean()
    y=projects.observed_did_c.to_numpy();p=projects.predicted_delta_c.to_numpy()
    rng=np.random.default_rng(seed);idx=rng.integers(0,len(y),size=(5000,len(y)))
    interval=np.quantile(y[idx].mean(axis=1),[.025,.975]).tolist()
    result.update(status="evaluated",mean_measured_did_c=float(y.mean()),project_bootstrap_95_ci_c=interval,
                  prediction_error=metrics(y,p),zero_effect_baseline=metrics(y,np.zeros_like(y)),
                  directional_agreement=float(np.mean(np.sign(y)==np.sign(p))))
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument("--input",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();r=analyze(pd.read_csv(a.input));r["input_sha256"]=hashlib.sha256(a.input.read_bytes()).hexdigest()
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2,allow_nan=False))
    print(r["status"],r["projects_eligible"],"independent projects")
if __name__=="__main__":main()
