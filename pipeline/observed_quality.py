"""Landsat 8/9 Collection 2 L2 joint thermal/optical quality controls."""
import numpy as np

QA_BAD = 0b111111  # fill, dilated cloud, cirrus, cloud, shadow, snow
MAX_ST_UNCERTAINTY_K = 2.0
MIN_CLOUD_DISTANCE_KM = 1.0
MIN_VALID_FRACTION = 0.7

def quality_mask(dn, qa_pixel, qa_radsat, st_qa, cdist, optical):
    arrays = [np.asarray(a, dtype=float) for a in (dn, qa_pixel, qa_radsat, st_qa, cdist, *optical)]
    if any(a.shape != arrays[0].shape for a in arrays):
        raise ValueError("Bands must be co-registered")
    dn, pixel, rad, st, dist, *opt = arrays
    finite = np.logical_and.reduce([np.isfinite(a) for a in arrays])
    # NaNs are rejected before integer conversion; QA_RADSAT zero is valid.
    pixel = np.where(np.isfinite(pixel), pixel, 65535).astype(np.uint16)
    temp = dn * 0.00341802 + 149.0 - 273.15
    reflectance = [a * 0.0000275 - 0.2 for a in opt]
    valid = finite & ((pixel & QA_BAD) == 0) & (rad == 0)
    valid &= (dn > 0) & (temp >= -40) & (temp <= 80)
    valid &= (st >= 0) & (st * .01 <= MAX_ST_UNCERTAINTY_K)
    valid &= dist * .01 >= MIN_CLOUD_DISTANCE_KM
    for r in reflectance:
        valid &= (r >= 0) & (r <= 1)
    return valid, temp, reflectance

def index(a, b):
    return np.divide(a-b, a+b, out=np.full_like(a, np.nan, dtype=float), where=(a+b)>1e-6)

def aggregate(array, size=10):
    a = np.asarray(array, dtype=float)
    if a.ndim != 2 or any(s % size for s in a.shape):
        raise ValueError("Expected exactly divisible raster dimensions")
    return a.reshape(a.shape[0]//size, size, a.shape[1]//size, size).transpose(0,2,1,3).reshape(a.shape[0]//size,a.shape[1]//size,size*size)

def cell_features(dn, pixel, rad, st, dist, red, nir, swir, green):
    valid, temp, (red,nir,swir,green) = quality_mask(dn,pixel,rad,st,dist,[red,nir,swir,green])
    ndvi, ndbi, mndwi = index(nir,red), index(swir,nir), index(green,swir)
    valid &= np.isfinite(ndvi) & np.isfinite(ndbi) & np.isfinite(mndwi)
    coverage = aggregate(valid).mean(axis=2)
    def mean(a):
        x = aggregate(np.where(valid,a,np.nan))
        count = np.isfinite(x).sum(axis=2)
        return np.divide(np.nansum(x,axis=2),count,out=np.full(count.shape,np.nan),where=count>0)
    return {"valid_fraction": coverage, "lst_c":mean(temp), "ndvi":mean(ndvi), "ndbi":mean(ndbi),
            "mndwi":mean(mndwi), "st_uncertainty_k":mean(st*.01)}

def cover_features(cover):
    cells = aggregate(cover,30)
    valid = np.isin(cells,[10,20,30,40,50,60,70,80,90,95,100])
    n = valid.sum(axis=2)
    result = {"cover_fraction":n/900}
    for name, codes in {"tree":[10,95],"built":[50],"crop":[40],"grass_shrub":[20,30],"water":[80,90],"bare":[60]}.items():
        result[name] = np.divide(np.isin(cells,codes).sum(axis=2),n,out=np.full(n.shape,np.nan),where=n>0)
    return result
