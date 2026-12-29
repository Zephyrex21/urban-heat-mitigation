# Public urban cooling intervention pilot

**Status: exploratory research, not causal intervention validation.** The scenario engine remains a synthetic demonstration. This protocol uses publicly documented urban park transformations and Landsat Collection 2 Level 2 surface-temperature observations; it does not require university access or private records.

## Design frozen before outcome extraction

The registry [sites.json](../data/research/interventions/sites.json) records five independently located projects, published dates, source links, coordinates, intervention descriptions and site-specific confounding risks. The public records describe physical works, not independently measured cooling. Some interventions include water, infrastructure and reclamation as well as vegetation. Coordinates are mapped points, not authoritative treatment polygons. The 150 m square sample is therefore a local spatial proxy, not the whole project.

| Site | Intervention window | Pre years | Post years |
|---|---|---|---|
| Baansera, Delhi | 2022–23 | 2019, 2021 | 2024, 2025 |
| Bopal, Ahmedabad | 2020–22 | 2018, 2019 | 2023, 2024 |
| Scissortail, Oklahoma City | 2017–22 | 2015, 2016 | 2023, 2024 |
| Westside, Atlanta | 2017–21 | 2015, 2016 | 2023, 2024 |
| La Gavia, Madrid | 2018–21 | 2016, 2017 | 2023, 2024 |

## Acquisition and analysis

- Landsat 8/9 L2SP, Microsoft Planetary Computer, same local seasonal window per site, lowest scene cloud cover first (up to five candidates per year), no thermal outcome selection.
- Local UTM grid: 21 × 21 cells of 150 m each, 30 m product pixels, fixed central sample. Thermal native resolution is coarser (approximately 100 m); resampled pixels are not independent observations.
- Existing QA mask: cloud, shadow, cirrus, snow, saturation and fill rejected; uncertainty at most 2 K, cloud distance at least 1 km, joint optical/thermal coverage at least 70%.
- First pre-period only: match up to eight control candidates between 600 and 1,450 m by temperature, NDVI, NDBI and MNDWI; normalized distances capped at two and spatial separation at least 300 m. At least four fixed controls must have data in all four years; no replacements based on post outcomes. Untreated status cannot be confirmed from these spectral features.
- Estimate difference-in-differences: mean post treated-minus-control gap minus mean pre gap. Report individual annual gaps, pretrend placebo, and leave-one-control range (sensitivity, **not a confidence interval**). Flag absolute pretrend above 2 °C. Do not pool or interpret as causal; two pre observations cannot establish parallel trends.
- The 500 m synthetic tree-cover scenario (25%, 50%, 100% intensity) is independently computed for the nearest supported grid cells without reading post LST. Outside geographic coverage, no prediction is made. No MAE/RMSE or calibration claim: treatment dose, intervention mixture and spatial support differ.

## Reproduce

From the repository root, use a network-enabled Python environment:

```bash
pip install numpy pandas rasterio shapely pystac-client planetary-computer
for site in baansera bopal scissortail westside gavia; do
  python -m pipeline.acquire_interventions --site "$site"
done
python -m models.research_intervention_pilot
pip install 'scikit-learn==1.7.2' 'xgboost>=2,<3' joblib pyarrow
python -m models.compare_intervention_scenarios
python -m unittest discover -s tests -p test_intervention_pilot.py
```

The workflow artifacts contain per-scene acquisition logs, CSV checksums and annual sample values. A failed acquisition or poor match is reported as insufficient evidence, never replaced with fabricated data.

## Requirements before confirmatory validation

Obtain independently verified project polygons and dates of physical works, document treatment intensity (canopy, albedo, water change), verify untreated controls and parallel trends with additional time points, account for precipitation, flooding and meteorology, and align the actual treatment and prediction footprints. A project-level holdout benchmark requires a sufficiently large independent set, uncertainty estimates, and an independently frozen intervention model rather than the illustrative synthetic scenario. Surface temperature is not air temperature or a direct measure of human heat exposure.

## Executed observational pilot

The [first acquisition run](https://github.com/Zephyrex21/urban-heat-mitigation/actions/runs/52507157401) acquired 2,875 QA-screened cell-date records across seven scenes. The [additional archive search](https://github.com/Zephyrex21/urban-heat-mitigation/actions/runs/52507830085) searched up to 15 candidates for missing annual observations without weakening the QA criteria or replacing accepted scenes. The [frozen scenario workflow](https://github.com/Zephyrex21/urban-heat-mitigation/actions/runs/52507523767) produced independent dose sweeps from the original synthetic model.

| Site | QA-accepted scenes | Cell-date records | Disposition |
|---|---:|---:|---|
| Baansera | 3 | 1,304 | Missing 2021 pre-period |
| Bopal | 4 | 1,571 | Exploratory matched comparison |
| Scissortail | 0 | 0 | No scene passed fixed QA and coverage gates |
| Westside | 0 | 0 | No scene passed fixed QA and coverage gates |
| La Gavia | 0 | 0 | No scene passed fixed QA and coverage gates |

The expanded search did not add eligible annual acquisitions. The missingness may be systematic; no absent project is counted as zero cooling. This small sample cannot estimate a population effect, and four incomplete Bopal controls may introduce complete-case selection bias.

### Case study: Bopal Ecology Park

Four complete controls out of eight fixed pre-matched candidates. The sample's vegetation index increased from a pre-period average of 0.285 to a post-period average of 0.363. The treated-minus-control LST gap changed by **−1.008 °C**. The pre-period gap change was +0.519 °C, and leave-one-control sensitivity ranged from −1.496 to −0.445 °C. These are point estimates and sensitivity bounds, not significance or causal proof.

| Acquisition | Project sample LST | Fixed control mean LST |
|---|---:|---:|
| 2018-03-13 | 43.09 °C | 42.85 °C |
| 2019-04-01 | 49.18 °C | 48.43 °C |
| 2023-03-11 | 40.64 °C | 41.66 °C |
| 2024-04-23 | 49.04 °C | 49.05 °C |

### Existing model sensitivity (not measured model accuracy)

| Site | 25% tree-cover intensity | 50% | 100% |
|---|---:|---:|---:|
| Bopal | −1.35 °C | −2.57 °C | −4.63 °C |
| Baansera | −1.41 °C | −3.43 °C | −4.82 °C |

The model predictions and observational effect have the same direction at Bopal but neither their spatial support nor intervention doses are comparable. Observed park change includes waste removal, landscaping and water features. Three international sites are outside the synthetic scenario model's coverage. No mitigation RMSE is reported.

### Replay the published snapshot

The [archive](../data/research/interventions/archive) contains gzip-compressed exact CSV bytes and complete acquisition logs; the [first-pass snapshot](../data/research/interventions/first_pass) preserves the original outcome-independent screen. The [measured report](../models/artifacts/intervention_pilot.json) is reproducible in CI:

```bash
python -m models.research_intervention_pilot --data data/research/interventions/archive --verify models/artifacts/intervention_pilot.json
```
