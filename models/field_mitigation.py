"""Published pavement field contrasts: grouped validation, no synthetic scenario claims."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path("data/research/field_mitigation")
PERIODS=("morning","noon","afternoon","night")
FILES=("phoenix_table6.csv","san_antonio_table6.csv","pacoima_table4.csv","sources.json","san_antonio_table7.csv")
TARGET="delta_c"

def load_evidence(root=ROOT):
    ph=pd.read_csv(root/FILES[0])
    sa=pd.read_csv(root/FILES[1])
    pa=pd.read_csv(root/FILES[2])
    if ph.duplicated(["site","period","loop"]).any() or sa.duplicated(["site","period"]).any() or pa.duplicated("site").any():
        raise ValueError("Repeated table row")
    if not np.allclose(sa.treated_f-sa.control_f,sa.reported_difference_f,atol=.021,rtol=0):
        raise ValueError("Published table temperature contrast mismatch")
    # Convert temperature DIFFERENCES only, never subtract the Fahrenheit offset.
    ph[TARGET]=ph.reported_difference_f*5/9
    sa[TARGET]=sa.reported_difference_f*5/9
    pa[TARGET]=pa.rt_surface_c
    ph=ph.groupby(["site","product","period"],as_index=False)[TARGET].mean()
    frames=[]
    for city,df in (("phoenix",ph),("san_antonio",sa),("pacoima",pa)):
        frames.append(df[["site","product","period",TARGET]].assign(study=city))
    out=pd.concat(frames,ignore_index=True)
    if out.duplicated(["study","site","period"]).any() or not out.period.isin(PERIODS).all():
        raise ValueError("Invalid site-period key")
    if not np.isfinite(out[TARGET]).all() or (out[TARGET].abs()>30).any():
        raise ValueError("Invalid field surface contrast")
    counts=out.groupby("study").size().to_dict()
    if counts!={"pacoima":6,"phoenix":12,"san_antonio":24}:
        raise ValueError("Incomplete source-table coverage")
    return out,pa

def estimate(train, test):
    """No target outcome used at inference; training-period means, weighted by study."""
    if train.empty:raise ValueError("Empty training evidence")
    by_study=train.groupby("study")[TARGET].mean()
    fallback=float(by_study.mean())
    pred=train.groupby(["study","period"])[TARGET].mean().groupby("period").mean()
    return test.period.map(pred).fillna(fallback).to_numpy(float),fallback

def metrics(y,p):
    y,p=np.asarray(y,float),np.asarray(p,float)
    err=p-y
    return {"rmse_c":float(np.sqrt(np.mean(err**2))),"mae_c":float(np.mean(abs(err))),
            "bias_c":float(np.mean(err)),"directional_agreement":float(np.mean(np.sign(y)==np.sign(p)))}

def fold(train,test):
    if set(zip(train.study,train.site)) & set(zip(test.study,test.site)):
        raise ValueError("Site leakage across fold")
    p,mean=estimate(train,test)
    data=test.copy()
    data["predicted_c"]=p
    data["constant_c"]=mean
    return data

def compare(frame):
    return {name:metrics(frame[TARGET],p) for name,p in (
        ("no_effect",np.zeros(len(frame))),("training_mean",frame.constant_c),("time_of_day",frame.predicted_c))}

def assess(frame):
    within=[]
    for city in ("phoenix","san_antonio"):
        g=frame[frame.study==city]
        for site in sorted(g.site.unique()):
            within.append(fold(g[g.site!=site],g[g.site==site]))
    within=pd.concat(within,ignore_index=True)
    # Chronological development: Phoenix 2020 as training, two completely held-out 2023 studies.
    train=frame[frame.study=="phoenix"]
    external=[]
    for city in ("san_antonio","pacoima"):
        external.append(fold(train,frame[frame.study==city]))
    external=pd.concat(external,ignore_index=True)
    return within,external

def albedo_diagnostic(root,frame):
    # A post-hoc mechanistic check, not a calibrated prediction of an intervention.
    # The irradiance and effective conductance are explicit assumptions, not measured
    # alongside Table 6. Do not optimize or select from this sensitivity sweep.
    albedo=pd.read_csv(root/FILES[4])
    if albedo.duplicated("site").any() or len(albedo)!=3:
        raise ValueError("Incomplete albedo table")
    if not albedo[["treated_albedo","control_albedo"]].apply(lambda x:x.between(0,1)).all().all():
        raise ValueError("Invalid albedo fraction")
    part=frame[(frame.study=="san_antonio")&frame.period.isin(["noon","afternoon"])].merge(albedo,on=["site","product"],validate="many_to_one")
    if len(part)!=6:raise ValueError("Incomplete albedo comparison")
    part["delta_albedo"]=part.treated_albedo-part.control_albedo
    # Linearized energy balance: delta T = -delta albedo * incoming SW / effective heat transfer.
    # 800/500 W/m² and 20 W/m²/K are illustrative engineering assumptions.
    part["reference_prediction_c"]=-part.delta_albedo*part.period.map({"noon":800,"afternoon":500})/20
    scenarios=[]
    for noon in (600,800,1000):
        for afternoon in (300,500,700):
            for conductance in (15,20,30):
                p=-part.delta_albedo*part.period.map({"noon":noon,"afternoon":afternoon})/conductance
                scenarios.append({"noon_sw_w_m2":noon,"afternoon_sw_w_m2":afternoon,"conductance_w_m2_k":conductance,
                                  "rmse_c":metrics(part[TARGET],p)["rmse_c"]})
    # Separate fit: train nonnegative slope on two sites, hold entire third site out.
    # Normalized noon/afternoon forcing ratio is specified, not fit to observations.
    part["forcing_proxy"]=-part.delta_albedo*part.period.map({"noon":1.0,"afternoon":0.625})
    grouped=[]
    for site in sorted(part.site.unique()):
        train=part[part.site!=site];test=part[part.site==site].copy()
        x=train.forcing_proxy.to_numpy();y=train[TARGET].to_numpy()
        coefficient=max(0.0,float(x@y/(x@x)))
        test["heldout_prediction_c"]=test.forcing_proxy*coefficient
        test["training_coefficient"]=coefficient
        grouped.append(test)
    result=pd.concat(grouped,ignore_index=True)
    return {"scope":"Exploratory, post-hoc physics check on three sites. Albedo campaign occurred separately from the surface-temperature campaign; irradiance and conductance are assumed. No transport or causality claim.",
            "sites":3,"site_periods":6,"no_effect":metrics(part[TARGET],np.zeros(len(part))),
            "fixed_physics":metrics(part[TARGET],part.reference_prediction_c),
            "heldout_site_fit":metrics(result[TARGET],result.heldout_prediction_c),
            "sensitivity_rmse_range_c":[min(s["rmse_c"] for s in scenarios),max(s["rmse_c"] for s in scenarios)],
            "sensitivity_cases":scenarios,"predictions":result[["site","period",TARGET,"delta_albedo","reference_prediction_c","heldout_prediction_c","training_coefficient"]].to_dict("records")}

def rounded(x):
    if isinstance(x,float):return round(x,6)
    if isinstance(x,list):return [rounded(v) for v in x]
    if isinstance(x,dict):return {k:rounded(v) for k,v in x.items()}
    return x

def report(root=ROOT):
    frame,pacoima=load_evidence(root)
    within,external=assess(frame)
    # Descriptive ranges only; not prediction intervals or causal estimates.
    profile=[]
    for (study,period),part in frame.groupby(["study","period"],sort=True):
        y=part[TARGET]
        profile.append({"study":study,"period":period,"locations":len(part),"mean_c":float(y.mean()),
                        "min_c":float(y.min()),"max_c":float(y.max()),"warming_locations":int((y>0).sum())})
    evaluations={}
    for name,f in (("within_study_held_out_site",within),("frozen_phoenix_external",external)):
        evaluations[name]={"rows":len(f),"locations":len(f[["study","site"]].drop_duplicates()),
            "pooled":compare(f),"by_study":{city:compare(g) for city,g in f.groupby("study")},
            "predictions":f.to_dict("records")}
    ranges={city:{"site_periods":len(g),"locations":g.site.nunique(),"observed_mean_c":float(g[TARGET].mean()),
                 "warming_site_periods":int((g[TARGET]>0).sum())}
            for city,g in frame.groupby("study")}
    # For the two full-period cohorts check if contextual model beats zero on independent field data.
    test=evaluations["frozen_phoenix_external"]["by_study"]
    transfer=all(v["time_of_day"]["rmse_c"]<v["no_effect"]["rmse_c"] for v in test.values())
    return rounded({"version":"1.0","status":"field_benchmark_evaluated","outcome":"direct pavement surface temperature contrast (treated minus uncoated asphalt), not satellite LST or air temperature",
            "scope":"Three published studies; Pacoima is a single illustrative transect, not a representative sample. Studies are observational and instruments, products, weather and time windows differ.",
            "studies":3,"locations":15,"site_periods":len(frame),"source_table_rows":23+24+6,
            "source_sha256":{f:hashlib.sha256((root/f).read_bytes()).hexdigest() for f in FILES},
            "evidence_by_study":ranges,"profiles":profile,"evaluations":evaluations,
            "transfer_gate":{"passed":transfer,"criterion":"Frozen Phoenix time-of-day model must beat zero-effect RMSE in each external study.",
                 "action":"research reference only; never extrapolate to India or tile-level XGBoost" if transfer else "abstain from external quantitative cooling predictions"},
            "pacoima_did_context":{"mean_c":float(pacoima.did_surface_c.mean()),"min_c":float(pacoima.did_surface_c.min()),
               "max_c":float(pacoima.did_surface_c.max()),"segments":len(pacoima),
               "scope":"Published illustrative one-transect difference-of-differences; not the direct-contrast benchmark target or an independent project per street."},
            "albedo_diagnostic":albedo_diagnostic(root,frame),
            "synthetic_scenario_validated":False})

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,default=ROOT)
    p.add_argument("--out",type=Path,default=Path("models/artifacts/field_mitigation.json"));p.add_argument("--verify",action="store_true")
    a=p.parse_args();r=report(a.data)
    if a.verify:
        if json.loads(a.out.read_text())!=r:raise ValueError("Field mitigation benchmark does not reproduce")
    else:
        a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2,allow_nan=False)+"\n")
    print(json.dumps({k:r[k] for k in ("studies","locations","site_periods","transfer_gate")},indent=2))
