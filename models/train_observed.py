"""Supervised cell LST learning on matched QA-screened real observations only."""
import argparse, hashlib, json, gzip, io
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from models.validate_observed import metrics

GEO = ["latitude","longitude","day_sin","day_cos"]
COVER = ["tree","built","crop","grass_shrub","water","bare"]
OPTICAL = ["ndvi","ndbi","mndwi"]
FEATURES = {"geography_date":GEO,"land_cover":GEO+COVER,"land_cover_optical":GEO+COVER+OPTICAL}
REQUIRED = set(GEO[:2]+COVER+OPTICAL+["city","date","year","season","scene_id","cell_id","lst_c",
                                     "valid_fraction","cover_fraction","st_uncertainty_k"])
def load(directory):
    frames=[]; manifests=[]
    for path in sorted(directory.glob("*.json")):
        meta=json.loads(path.read_text())
        if "city" not in meta:continue
        manifests.append(meta)
        if not meta["records"]:continue
        csv=directory/f"{meta['city']}.csv"
        raw=csv.read_bytes() if csv.exists() else gzip.decompress((directory/f"{meta['city']}.csv.gz").read_bytes())
        if hashlib.sha256(raw).hexdigest()!=meta["sha256"]:raise ValueError(f"Source hash mismatch: {csv}")
        df=pd.read_csv(io.BytesIO(raw))
        if len(df)!=meta["records"] or not REQUIRED.issubset(df.columns):raise ValueError("Invalid source rows/schema")
        if set(df.city)!={meta["city"]}:raise ValueError("City mismatch")
        accepted={x["scene_id"] for x in meta["scene_attempts"] if x["status"]=="accepted"}
        if set(df.scene_id)!=accepted:raise ValueError("Scene manifest mismatch")
        frames.append(df)
    if not frames:raise ValueError("No observed rows")
    return prepare(pd.concat(frames,ignore_index=True)),manifests

def prepare(df):
    df=df.copy()
    if df.duplicated(["city","scene_id","cell_id"]).any():raise ValueError("Duplicate observation")
    dates=pd.to_datetime(df.date,errors="raise")
    if not (dates.dt.year==df.year).all():raise ValueError("Date/year mismatch")
    if not np.isfinite(df[list(REQUIRED-{"city","date","season","scene_id","cell_id"})]).all().all():raise ValueError("Nonfinite observations")
    if (df.valid_fraction<.7).any() or (df.cover_fraction<.95).any() or (df.st_uncertainty_k>2.000001).any():raise ValueError("QA policy violated")
    if not df.lst_c.between(-40,80).all() or not df[COVER].apply(lambda a:a.between(0,1)).all().all():raise ValueError("Out of range")
    angle=2*np.pi*(dates.dt.dayofyear-1)/365.25
    df["day_sin"]=np.sin(angle);df["day_cos"]=np.cos(angle)
    return df

def cohorts(df, min_seasons=3):
    """Whole future year validation, separately with test city absent from train."""
    cities=sorted(df.city.unique())
    train_year=int(df.year.min());test_year=int(df.year.max())
    if train_year==test_year:raise ValueError("Multi-year data required")
    eligible=[c for c in cities if all((df.city.eq(c)&df.year.eq(y)).sum()>=100 for y in (train_year,test_year))]
    if len(eligible)<4:raise ValueError("At least four cities with both years required")
    df=df[df.city.isin(eligible)]
    train=df[df.year==train_year];test=df[df.year==test_year]
    if train.season.nunique()<min_seasons or test.season.nunique()<min_seasons:raise ValueError(f"At least {min_seasons} seasons in each year required")
    yield "future_year_seen_cities","all",train,test
    for city in eligible:
        yield "future_year_unseen_city",city,train[train.city!=city],test[test.city==city]

def model():
    return HistGradientBoostingRegressor(max_iter=120,max_leaf_nodes=15,min_samples_leaf=30,
                                         learning_rate=.075,l2_regularization=1,early_stopping=False,random_state=21)
def baseline(train,test):
    means=train.groupby("season").lst_c.mean()
    return test.season.map(means).fillna(train.lst_c.mean()).to_numpy()

def evaluate(df,min_seasons=3):
    results=[];pool={}
    for protocol,city,train,test in cohorts(df,min_seasons):
        if set(train.scene_id)&set(test.scene_id):raise AssertionError("Scene leakage")
        if protocol=="future_year_unseen_city" and set(train.city)&set(test.city):raise AssertionError("City leakage")
        y=test.lst_c.to_numpy()
        pred={"season_mean":baseline(train,test)}
        for name,features in FEATURES.items():
            reg=model().fit(train[features],train.lst_c)
            pred[name]=reg.predict(test[features])
        results.append({"protocol":protocol,"test_city":city,"train_rows":len(train),"test_rows":len(test),
            "train_scenes":train.scene_id.nunique(),"test_scenes":test.scene_id.nunique(),
            "metrics":{name:metrics(y,p) for name,p in pred.items()},
            "by_season":{season:{name:metrics(y[mask],p[mask]) for name,p in pred.items()} for season in sorted(test.season.unique())
                        for mask in [test.season.eq(season).to_numpy()]}})
        group=pool.setdefault(protocol,[])
        group.extend(zip(test.city,test.season,test.scene_id,y,*(pred[n] for n in pred)))
    summary={}
    for protocol,rows in pool.items():
        f=pd.DataFrame(rows,columns=["city","season","scene","y","season_mean",*FEATURES])
        summary[protocol]={"tested_rows":len(f),"cities":f.city.nunique(),"scenes":f.scene.nunique(),
            "pooled_metrics":{n:metrics(f.y,f[n]) for n in ["season_mean",*FEATURES]},
            "mean_scene_rmse_c":{n:float(np.mean([metrics(s.y,s[n])["rmse_c"] for _,s in f.groupby(["city","scene"])])) for n in ["season_mean",*FEATURES]},
            "by_season":{s:{"rows":len(g),"metrics":{n:metrics(g.y,g[n]) for n in ["season_mean",*FEATURES]}} for s,g in f.groupby("season")}}
    return {"summary":summary,"folds":results}

def build_report(df,manifest,season=None):
    import sklearn
    acquired_rows=len(df)
    if season:
        df=df[df.season==season].copy()
    min_seasons=1 if season else 3
    result=evaluate(df,min_seasons)
    return {"status":"evaluated","seasonal_scope":season or "multi_season",
            "data_rows":len(df),"acquired_rows":acquired_rows,"cities":sorted(df.city.unique()),
            "scene_count":int(df.groupby(["city","scene_id"]).ngroups),
            "years":sorted(map(int,df.year.unique())),"source_manifest":manifest,"features":FEATURES,
            "scope":("Pre-monsoon-only benchmark; does not establish cross-season accuracy. " if season else
                     "Multi-season benchmark, limited to eligible observed clear scenes. ")+
                    "Same-scene optical predictors, static WorldCover 2021, future-year holdout. Not forecasts or intervention effects.",
            "sklearn_version":sklearn.__version__,**result}

def verify(a,b,path="report"):
    if isinstance(a,dict) and isinstance(b,dict):
        if a.keys()!=b.keys():raise ValueError(f"Report key mismatch: {path}")
        for k in a:verify(a[k],b[k],f"{path}.{k}")
    elif isinstance(a,list) and isinstance(b,list):
        if len(a)!=len(b):raise ValueError(f"Report list length mismatch: {path}")
        for i,(x,y) in enumerate(zip(a,b)):verify(x,y,f"{path}[{i}]")
    elif isinstance(a,(int,float)) and not isinstance(a,bool) and isinstance(b,(int,float)):
        if isinstance(a,int) and isinstance(b,int):
            if a!=b:raise ValueError(f"Count mismatch: {path}")
        elif not np.isclose(a,b,rtol=1e-6,atol=1e-6):raise ValueError(f"Metric mismatch: {path}")
    elif a!=b:raise ValueError(f"Report value mismatch: {path}")

def main():
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,default=Path("research-data"));p.add_argument("--out",type=Path,default=Path("research-results"))
    p.add_argument("--season",choices=["pre_monsoon"],help="Separate restricted benchmark, not a replacement for multi-season evaluation")
    p.add_argument("--verify",type=Path,help="Replay a previously published report without retraining final deployable weights")
    a=p.parse_args()
    df,manifest=load(a.data)
    report=build_report(df,manifest,a.season)
    if a.verify:
        verify(json.loads(a.verify.read_text()),report);print("Verified supervised report and source checksums");return
    a.out.mkdir(parents=True,exist_ok=True)
    import joblib
    final_rows=df[df.season==a.season] if a.season else df
    # Final research model trained on acquired observations only AFTER fixed holdout evaluation.
    final=model().fit(final_rows[FEATURES["land_cover_optical"]],final_rows.lst_c)
    joblib.dump({"model":final,"features":FEATURES["land_cover_optical"],"scope":report["scope"]},a.out/"observed_model.joblib")
    (a.out/"observed_supervised.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("OBSERVED_REPORT_SUMMARY",json.dumps({k:report[k] for k in ("seasonal_scope","data_rows","cities","scene_count","years","summary")},allow_nan=False),flush=True)
if __name__=="__main__":main()
