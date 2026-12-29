"""Acquire archive Landsat L2SP around preregistered public project map points.
Point-centered samples, not validated intervention boundaries. No synthetic fallback.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from pipeline.acquire_observed import STAC, BANDS, read_aligned
from pipeline.config import utm_epsg_for
from pipeline.observed_quality import quality_mask, aggregate, index, MIN_VALID_FRACTION

REGISTRY = Path("data/research/interventions/sites.json")
N, CELL, PIX = 21, 150, 30

def site_grid(site):
    from rasterio.warp import transform, transform_bounds
    from rasterio.transform import from_origin
    if "utm" in site:
        crs = site["epsg"]
        x,y=site["utm"]
    else:
        crs=utm_epsg_for(site["lon"],site["lat"])
        xx,yy=transform("EPSG:4326",crs,[site["lon"]],[site["lat"]])
        x,y=xx[0],yy[0]
    west,north=x-N*CELL/2,y+N*CELL/2
    bbox=transform_bounds(crs,"EPSG:4326",west,north-N*CELL,west+N*CELL,north)
    return crs,west,north,bbox,from_origin

def summarize(bands):
    valid,t,(red,nir,swir,green)=quality_mask(*bands[:5],bands[5:])
    ndvi,ndbi,mndwi=index(nir,red),index(swir,nir),index(green,swir)
    valid &= np.isfinite(ndvi)&np.isfinite(ndbi)&np.isfinite(mndwi)
    coverage=aggregate(valid,5).mean(axis=2)
    def mean(a):
        v=aggregate(np.where(valid,a,np.nan),5)
        n=np.isfinite(v).sum(axis=2)
        return np.divide(np.nansum(v,axis=2),n,out=np.full(n.shape,np.nan),where=n>0)
    return {"coverage":coverage,"lst_c":mean(t),"ndvi":mean(ndvi),"ndbi":mean(ndbi),"mndwi":mean(mndwi)}

def acquire(catalog,site,out,resume=None,max_candidates=5):
    from shapely.geometry import shape, box
    crs,west,north,bbox,origin=site_grid(site)
    aoi=box(*bbox)
    ix,iy=np.meshgrid(np.arange(N),np.arange(N))
    rows=[]; attempts=[]
    if resume:
        old=json.loads((resume/f"{site['id']}.json").read_text())
        if old["site"]!=site["id"] or old["grid_n"]!=N or old["cell_m"]!=CELL or old["bbox"]!=list(bbox):
            raise ValueError("Resume grid mismatch")
        prior=resume/f"{site['id']}.csv"
        if old["records"]:
            if hashlib.sha256(prior.read_bytes()).hexdigest()!=old["sha256"]:
                raise ValueError("Resume checksum mismatch")
            rows.append(pd.read_csv(prior))
        attempts=list(old["attempts"])
    for phase in ("pre","post"):
        for year in site[phase]:
            if any(a["year"]==year and a["status"]=="accepted" for a in attempts):continue
            period=f"{year}-{site['months'][0]}/{year}-{site['months'][1]}"
            try:
                items=list(catalog.search(collections=["landsat-c2-l2"],bbox=bbox,datetime=period,
                    query={"eo:cloud_cover":{"lt":80},"platform":{"in":["landsat-8","landsat-9"]}}).items())
                items=[i for i in items if "_L2SP_" in i.id and all(k in i.assets for k in BANDS)
                       and shape(i.geometry).intersection(aoi).area/aoi.area>=.95]
                items=sorted(items,key=lambda i:(i.properties.get("eo:cloud_cover",100),i.id))[:max_candidates]
                rejected={a.get("scene") for a in attempts if a["year"]==year and a["status"] in ("thermal_qa_reject","joint_qa_reject")}
                items=[i for i in items if i.id not in rejected]
                for item in items:
                    try:
                        bands=[read_aligned(item,k,crs,west,north,N*5,PIX,origin) for k in BANDS[:5]]
                        mask,_,_=quality_mask(*bands,[])
                        cov=aggregate(mask,5).mean(axis=2)
                        if cov[N//2,N//2]<MIN_VALID_FRACTION or (cov>=MIN_VALID_FRACTION).sum()<40:
                            attempts.append({"year":year,"scene":item.id,"status":"thermal_qa_reject","core_coverage":float(cov[N//2,N//2]),"valid_cells":int((cov>=MIN_VALID_FRACTION).sum())});continue
                        bands.extend(read_aligned(item,k,crs,west,north,N*5,PIX,origin) for k in BANDS[5:])
                        values=summarize(bands)
                        good=values["coverage"]>=MIN_VALID_FRACTION
                        accepted=bool(good[N//2,N//2] and good.sum()>=40)
                        attempts.append({"year":year,"scene":item.id,"date":item.datetime.date().isoformat(),
                              "status":"accepted" if accepted else "joint_qa_reject","valid_cells":int(good.sum()),
                              "cloud_cover_pct":item.properties.get("eo:cloud_cover")})
                        if not accepted:continue
                        frame=pd.DataFrame({"site":site["id"],"phase":phase,"year":year,"date":item.datetime.date().isoformat(),
                            "scene_id":item.id,"cell_id":[f"{r}:{c}" for r,c in zip(iy.ravel(),ix.ravel())],
                            "x":ix.ravel(),"y":iy.ravel(),**{k:v.ravel() for k,v in values.items()}})
                        rows.append(frame.loc[good.ravel()]);break
                    except Exception as e:
                        attempts.append({"year":year,"scene":item.id,"status":"read_error","type":type(e).__name__})
                if not any(a["year"]==year and a["status"]=="accepted" for a in attempts):
                    attempts.append({"year":year,"status":"no_eligible_scene"})
            except Exception as e:
                attempts.append({"year":year,"status":"search_error","type":type(e).__name__})
    frame=pd.concat(rows,ignore_index=True) if rows else pd.DataFrame()
    path=out/f"{site['id']}.csv"
    if not frame.empty:frame.to_csv(path,index=False,float_format="%.7f")
    elif path.exists():path.unlink()
    meta={"site":site["id"],"crs":crs,"west":west,"north":north,"cell_m":CELL,"grid_n":N,"bbox":bbox,
          "catalog":STAC,"attempts":attempts,"records":len(frame),
          "sha256":hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None}
    (out/f"{site['id']}.json").write_text(json.dumps(meta,indent=2))
    print(site["id"],len(frame),"records",sum(a["status"]=="accepted" for a in attempts),"scenes",flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument("--site",required=True);p.add_argument("--out",type=Path,default=Path("intervention-data"))
    p.add_argument("--resume",type=Path);p.add_argument("--max-candidates",type=int,choices=range(5,16),default=5)
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    import pystac_client
    site=next(s for s in json.loads(REGISTRY.read_text()) if s["id"]==args.site)
    acquire(pystac_client.Client.open(STAC),site,args.out,args.resume,args.max_candidates)
if __name__=="__main__":main()
