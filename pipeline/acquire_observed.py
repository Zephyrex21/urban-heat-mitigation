"""Bounded, keyless acquisition of actual paired Landsat/WorldCover data.
Run from a network-enabled machine; no synthetic fallback, no signed URLs saved.
"""
import argparse, json, hashlib, os
from pathlib import Path
from datetime import date
import numpy as np
import pandas as pd
from pipeline.config import CITIES, utm_epsg_for
from pipeline.observed_quality import cell_features, cover_features, quality_mask, aggregate, MIN_VALID_FRACTION

STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
CITIES_PILOT = ["new_delhi","ahmedabad","bengaluru","hyderabad","kolkata","pune"]
YEARS = (2024, 2025)
SEASONS = {"winter":("01-01","02-29"),"pre_monsoon":("03-01","05-31"),
           "monsoon":("06-01","09-30"),"post_monsoon":("10-01","12-31")}
BANDS = ["lwir11","qa_pixel","qa_radsat","qa","cdist","red","nir08","swir16","green"]
GRID_N = 40
CELL_M = 300

def dates(year, season):
    lo, hi = SEASONS[season]
    if season == "winter":
        import calendar
        hi = f"02-{calendar.monthrange(year,2)[1]}"
    return f"{year}-{lo}/{year}-{hi}"

def grid(city):
    from rasterio.transform import from_origin
    from rasterio.warp import transform, transform_bounds
    lon,lat=CITIES[city]["center"]
    crs=utm_epsg_for(lon,lat)
    x,y=transform("EPSG:4326",crs,[lon],[lat])
    half=GRID_N*CELL_M/2
    west,south,east,north=x[0]-half,y[0]-half,x[0]+half,y[0]+half
    bbox=transform_bounds(crs,"EPSG:4326",west,south,east,north)
    return crs,west,north,bbox,from_origin

def read_aligned(item,key,crs,west,north,size,pixel_m,from_origin):
    import rasterio
    from rasterio.vrt import WarpedVRT
    from rasterio.enums import Resampling
    import planetary_computer
    href=planetary_computer.sign(item.assets[key].href)
    with rasterio.Env(GDAL_HTTP_TIMEOUT="35", GDAL_HTTP_MAX_RETRY="2", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(href) as src:
            # Float VRT permits explicit NaN nodata even for integer QA.
            with WarpedVRT(src,crs=crs,transform=from_origin(west,north,pixel_m,pixel_m),
                           width=size,height=size,dtype="float32",nodata=np.nan,
                           resampling=Resampling.nearest) as vrt:
                return vrt.read(1,masked=True).filled(np.nan).astype(float)

def fetch_city(catalog,city,out,resume=None,max_candidates=3):
    crs,west,north,bbox,origin=grid(city)
    from shapely.geometry import shape, box
    aoi=box(*bbox)
    def overlap(item):
        return shape(item.geometry).intersection(aoi).area/aoi.area
    # Static, independent classified land cover; explicit date lag.
    items=list(catalog.search(collections=["esa-worldcover"],bbox=bbox,
                             datetime="2021-01-01/2021-12-31").items())
    cover=np.full((GRID_N*30,GRID_N*30),np.nan)
    cover_ids=[]
    for item in sorted(items,key=lambda i:i.id):
        if "map" not in item.assets: continue
        data=read_aligned(item,"map",crs,west,north,GRID_N*30,10,origin)
        good=np.isfinite(data)&(data>0)
        cover[good]=data[good];cover_ids.append(item.id)
    cover_data=cover_features(cover)
    if not cover_ids or not (cover_data["cover_fraction"]>=.95).any():
        raise RuntimeError("No adequate 2021 WorldCover coverage")
    # Cell IDs stable between dates; center position is city-local, not LST.
    from rasterio.warp import transform
    iy,ix=np.indices((GRID_N,GRID_N))
    lon,lat=transform(crs,"EPSG:4326",(west+(ix.ravel()+.5)*CELL_M).tolist(),
                      (north-(iy.ravel()+.5)*CELL_M).tolist())
    rows=[];log=[]
    if resume:
        import gzip
        meta_path=resume/f"{city}.json"
        if meta_path.exists():
            old=json.loads(meta_path.read_text())
            if old["worldcover_ids"]!=cover_ids or old["grid_cells"]!=GRID_N**2 or old["cell_m"]!=CELL_M:
                raise ValueError("Prior land-cover/grid provenance mismatch")
            if old["records"]:
                raw_path=resume/f"{city}.csv"
                raw=raw_path.read_bytes() if raw_path.exists() else gzip.decompress((resume/f"{city}.csv.gz").read_bytes())
                if hashlib.sha256(raw).hexdigest()!=old["sha256"]:raise ValueError("Prior extraction checksum mismatch")
                import io
                rows.append(pd.read_csv(io.BytesIO(raw)))
            log.extend(old["scene_attempts"])
    for year in YEARS:
        for season in SEASONS:
            period=dates(year,season)
            if any(x.get("period")==period and x.get("status")=="accepted" for x in log):continue
            try:
                candidates=list(catalog.search(collections=["landsat-c2-l2"],bbox=bbox,datetime=period,
                    query={"eo:cloud_cover":{"lt":80},"platform":{"in":["landsat-8","landsat-9"]}}).items())
                candidates=[i for i in candidates if all(k in i.assets for k in BANDS)
                            and "_L2SP_" in i.id and overlap(i)>=.95]
                candidates=sorted(candidates,key=lambda i:(i.properties.get("eo:cloud_cover",100),i.id))[:max_candidates]
                rejected={x.get("scene_id") for x in log if x.get("period")==period and x.get("status")=="insufficient_cells"}
                candidates=[i for i in candidates if i.id not in rejected]
                selected=False
                for item in candidates:
                    try:
                        bands=[read_aligned(item,k,crs,west,north,GRID_N*10,30,origin) for k in BANDS[:5]]
                        thermal_valid,_,_=quality_mask(*bands,[])
                        thermal_coverage=aggregate(thermal_valid).mean(axis=2)
                        potential=int(((thermal_coverage>=MIN_VALID_FRACTION)&(cover_data["cover_fraction"]>=.95)).sum())
                        if potential<100:
                            log.append({"period":period,"scene_id":item.id,"date":item.datetime.isoformat(),
                                "status":"insufficient_cells","valid_cells_upper_bound":potential,"stage":"thermal_qa",
                                "cloud_cover_pct":item.properties.get("eo:cloud_cover")})
                            continue
                        bands.extend(read_aligned(item,k,crs,west,north,GRID_N*10,30,origin) for k in BANDS[5:])
                        values=cell_features(*bands)
                        valid=(values["valid_fraction"]>=MIN_VALID_FRACTION)&(cover_data["cover_fraction"]>=.95)
                        n=int(valid.sum())
                        log.append({"period":period,"scene_id":item.id,"date":item.datetime.isoformat(),
                                    "valid_cells":n,"cloud_cover_pct":item.properties.get("eo:cloud_cover"),
                                    "status":"accepted" if n>=100 else "insufficient_cells",
                                    "asset_names":BANDS})
                        if n<100:continue
                        frame=pd.DataFrame({"city":city,"scene_id":item.id,"date":item.datetime.date().isoformat(),
                            "season":season,"year":year,"cell_id":[f"{r}:{c}" for r,c in zip(iy.ravel(),ix.ravel())],
                            "x":ix.ravel(),"y":iy.ravel(),"longitude":lon,"latitude":lat,
                            **{k:v.ravel() for k,v in {**values,**cover_data}.items()}})
                        rows.append(frame.loc[valid.ravel()].copy())
                        selected=True;break
                    except Exception as exc:
                        # Do not echo exception text, which may contain a signed SAS URL.
                        log.append({"period":period,"scene_id":item.id,"status":"read_failed","error_type":type(exc).__name__})
                if not selected:log.append({"period":period,"status":"no_eligible_scene"})
            except Exception as exc:
                log.append({"period":period,"status":"search_failed","error_type":type(exc).__name__})
    frame=pd.concat(rows,ignore_index=True) if rows else pd.DataFrame()
    path=out/f"{city}.csv"
    if not frame.empty:frame.to_csv(path,index=False,float_format="%.8f")
    meta={"city":city,"crs":crs,"bbox":bbox,"grid_cells":GRID_N**2,"cell_m":CELL_M,
          "worldcover_ids":cover_ids,"records":len(frame),"scene_attempts":log,
          "sha256":hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None}
    (out/f"{city}.json").write_text(json.dumps(meta,indent=2))
    print(city,len(frame),"records",sum(x.get("status")=="accepted" for x in log),"accepted scenes",flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--city",choices=CITIES_PILOT,required=True)
    parser.add_argument("--out",type=Path,default=Path("research-data"))
    parser.add_argument("--resume",type=Path)
    parser.add_argument("--max-candidates",type=int,choices=range(3,11),default=3)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    import pystac_client
    catalog=pystac_client.Client.open(STAC)
    fetch_city(catalog,args.city,args.out,args.resume,args.max_candidates)
if __name__=="__main__":main()
