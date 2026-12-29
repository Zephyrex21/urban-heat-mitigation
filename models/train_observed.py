"""Supervised cell LST learning on matched QA-screened real observations only."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.dummy import DummyRegressor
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
        if hashlib.sha256(csv.read_bytes()).hexdigest()!=meta["sha256"]:raise ValueError(f"Source hash mismatch: {csv}")
        df=pd.read_csv(csv)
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

def cohorts(df):
    """Whole future year validation, separately with test city absent from train."""
    cities=sorted(df.city.unique())
    train_year=int(df.year.min());test_year=int(df.year.max())
    if train_year==test_year:raise ValueError("Multi-year data required")
    eligible=[c for c in cities if all((df.city.eq(c)&df.year.eq(y)).sum()>=100 for y in (train_year,test_year))]
    if len(eligible)<4:raise ValueError("At least four cities with both years required")
    df=df[df.city.isin(eligible)]
    train=df[df.year==train_year];test=df[df.year==test_year]
    if train.season.nunique()<3 or test.season.nunique()<3:raise ValueError("At least three seasons in each year required")
    yield "future_year_seen_cities","all",train,test
    for city in eligible:
        yield "future_year_unseen_city",city,train[train.city!=city],test[test.city==city]

def model():
    return HistGradientBoostingRegressor(max_iter=120,max_leaf_nodes=15,min_samples_leaf=30,
                                         learning_rate=.075,l2_regularization=1,early_stopping=False,random_state=21)
def baseline(train,test):
    means=train.groupby("season").lst_c.mean()
    return test.season.map(means).fillna(train.lst_c.mean()).to_numpy()

def evaluate(df):
    results=[];pool={}
    for protocol,city,train,test in cohorts(df):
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
        for i in range(len(y)):
            group.append((test.city.iloc[i],test.season.iloc[i],test.scene_id.iloc[i],y[i],*(pred[n][i] for n in pred)))
    summary={}
    for protocol,rows in pool.items():
        f=pd.DataFrame(rows,columns=["city","season","scene","y","season_mean",*FEATURES])
        summary[protocol]={"tested_rows":len(f),"cities":f.city.nunique(),"scenes":f.scene.nunique(),
            "pooled_metrics":{n:metrics(f.y,f[n]) for n in ["season_mean",*FEATURES]},
            "mean_scene_rmse_c":{n:float(np.mean([metrics(s.y,s[n])["rmse_c"] for _,s in f.groupby(["city","scene"])])) for n in ["season_mean",*FEATURES]},
            "by_season":{s:{"rows":len(g),"metrics":{n:metrics(g.y,g[n]) for n in ["season_mean",*FEATURES]}} for s,g in f.groupby("season")}}
    return {"summary":summary,"folds":results}

def main():
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,default=Path("research-data"));p.add_argument("--out",type=Path,default=Path("research-results"))
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    df,manifest=load(a.data)
    report={"status":"evaluated","data_rows":len(df),"cities":sorted(df.city.unique()),"scene_count":int(df.groupby(["city","scene_id"]).ngroups),
            "years":sorted(map(int,df.year.unique())),"source_manifest":manifest,"features":FEATURES,
            "scope":"Same-scene optical predictors, static WorldCover 2021, future-year holdout. Not forecasts or intervention effects.",
            **evaluate(df)}
    import sklearn,joblib
    report["sklearn_version"]=sklearn.__version__
    # Final research model trained on all eligible observations only AFTER fixed holdout evaluation.
    final=model().fit(df[FEATURES["land_cover_optical"]],df.lst_c)
    joblib.dump({"model":final,"features":FEATURES["land_cover_optical"],"scope":report["scope"]},a.out/"observed_model.joblib")
    (a.out/"observed_supervised.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("OBSERVED_REPORT_SUMMARY",json.dumps({k:report[k] for k in ("data_rows","cities","scene_count","years","summary")},allow_nan=False),flush=True)
if __name__=="__main__":main()
