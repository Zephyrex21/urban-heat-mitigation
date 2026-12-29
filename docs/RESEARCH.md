# Research evidence and limitations

## Audit (v2)
The deployed application originally showed generated urban features and generated LST as its city maps. The shared XGBoost artifacts are trained on those generated targets, and historical leave-cities-out scores evaluate that synthetic task. They are not evidence of accurate real-world LST prediction.

Stored Landsat metadata for the configured 20 cities contains 19 usable paired comparisons. Unweighted mean of city-level RMSE: 6.606°C; MAE: 5.621°C; mean correlation: -0.118. Delhi: 6.43°C RMSE, 5.25°C MAE, -0.473 correlation (2026-06-09, 6,739 of 9,792 cells covered). Guwahati's archived scene has zero covered cells. No claims of real-world accuracy or calibration are made.

## Reproducibility
GET /api/v1/evidence/report returns source scene IDs, dates, coverage, stored metrics, and historical synthetic CV scores. GET /api/v1/evidence/cells?city=new_delhi joins the original synthetic grid and archived observations by grid ID, dropping missing and nonfinite observations. Residual is synthetic minus observed. The synthetic and observed maps share a fixed Celsius ramp. City-level averages are unweighted, not pooled residual metrics; historical metadata is not independently revalidated by these summaries.

The raster fetch pipeline's calibration-before-diagnostic ordering and masked raster reads were corrected. Existing scenes have not been reprocessed; pixel-level QA, acquisition differences, spatial and temporal matching, clouds, and incomplete coverage remain limitations. The validation artifacts compare one scene against a generated seasonal baseline, not an independent matched-test model prediction.

## Scenario model
Scenario comparisons use the same model's before/after estimates and fixed baseline tiers, with an optional selected-cell target set. Negative delta means modeled cooling, positive means warming. An explicit empty target set changes no rows; unknown IDs are rejected. Vegetation additions transfer available impervious/bare land rather than create additional area; this preserves input land-cover totals, which may themselves be imperfect. Dependent vegetation ratios, green deficit and cooling potential are recalculated for changed targets. Costs are illustrative configured units, not procurement estimates. SHAP attributes model behavior, not causal effects. Intervention feature rules remain approximate, and no physical feasibility or uncertainty interval is claimed.

## Model evaluation
Future CV runs fit preprocessing on training cities only, using the same zero-imputation policy as inference. The committed model, scaler, SHAP artifacts and historical scores remain unchanged. A new model needs actual multi-date LST, independently observed land surface/urban morphology predictors, QA masks, matched spatial/temporal support, city/date-held-out validation and baseline comparisons. Retraining against synthetic data alone would not resolve the real observation gap.

## Testing
Run python -m unittest discover -s tests -v and node --test frontend/tests/*.test.js. Fixtures test joins, missing values, residual signs, bounds, intervention invariants, no-op targets, warming efficiency, and whole-city splits. The frontend production build is checked in CI. Tests are not an absolute scientific accuracy certification.

## V2.1: observed-data validation (executed)

### Data and provenance

41,431 finite cell observations from the repository's archived Landsat scenes, 19 of 20 configured Indian cities. Guwahati has zero valid observations; Mumbai has 33 and is excluded by the fixed minimum of 100 observations. The remaining 18 cities contribute 41,398 scored held-out cells in the within-scene protocol. Per-city acquisition IDs, dates, original file Git-blob digests, normalized observation SHA-256 hashes, coverage counts, fold sizes, distances and all scores are recorded in the committed artifact. Data normalization uses polygon ring vertex averages (excluding the closing vertex), sequential left-to-right coordinate sums, coordinates rounded to 8 decimals and LST to 6 decimals with decimal half-up rounding; it does not fabricate missing data. The report was calculated from compact copies of the original observations and the CI replay reads the original GeoJSON files.

### Protocol A: buffered same-scene reconstruction

Coordinates are converted to a city-local planar approximation, assigned to complete 3 km grid blocks, then deterministically assigned to one of five folds by `(block_x + 2 * block_y) % 5`. For each fold, all its cells are withheld, and training cells closer than 1 km to any scored test-cell center are removed. No label-dependent split or hyperparameter selection occurs. Each evaluated test cell is predicted by (1) the training mean, (2) the nearest training observation, and (3) fixed inverse-distance weighting (12 nearest cells, squared-distance weights). Folds without sufficient buffered training data are explicitly excluded. The test-cell minimum train distance is checked for each evaluated fold.

| Method | Pooled RMSE °C | Pooled MAE °C | Mean city RMSE °C |
| --- | ---: | ---: | ---: |
| Training mean | 4.032 | 2.867 | 3.574 |
| Nearest training observation | 3.618 | 2.389 | 3.473 |
| Inverse-distance weighting | **3.034** | **2.029** | **2.896** |

The model lowers pooled RMSE by 24.8% versus the training mean and 16.1% versus nearest-neighbor. Delhi IDW RMSE is 2.078°C with 6,739 held-out cells. This is a reconstruction task with real same-scene neighbors; it does not establish new-city or future-date cell-level prediction.

### Protocol B: held-out city mean transfer

Each eligible city's Landsat scene mean is held out entirely. Other cities' observed means are used as training targets (one per city). The first baseline uses their unweighted mean; the second estimates the held-out mean using five nearest training cities by combined great-circle distance and acquisition-date distance (10 km per day), inverse-squared weighting. The held-out city's actual LST is used only for scoring. Each test city contributes one error equally; sparse cities are excluded as above.

| Method | RMSE °C | MAE °C |
| --- | ---: | ---: |
| Mean of other training cities | 5.774 | 4.308 |
| Geographic/date IDW | **5.401** | **4.145** |

RMSE is 6.4% lower than the mean baseline; the absolute error remains substantial. There are only 18 evaluated city scenes, no held-out dates within cities, no independently observed land-cover predictors, and no pixel-level QA reprocessing. These are descriptive benchmarks, not a clinical or operational heat-risk product. The synthetic XGBoost model and scenario weights are unchanged.

### Replay

```sh
python -m models.validate_observed --verify
```

CI runs this replay using the repository's original observation files. It checks exact source blob and normalized observation digests and all counts, folds and metrics (floating-point tolerance for numeric values). A new data acquisition run must regenerate the report and explicitly disclose changed inputs; do not overwrite the reference just to make CI green. The code uses fixed, transparent interpolation parameters rather than tuning on held-out observations. Further credibility requires multiple dates, QA masks, co-registered observed land-cover and meteorology, a real supervised cell-level model and held-out city/date test cohorts.

## V2.2: multi-date research and independent intervention protocol

See [Observed-data supervised research](OBSERVED_RESEARCH.md) for the QA-masked Landsat/WorldCover acquisition, fixed city/year testing, artifact status and matched independent intervention validation. The previous benchmark remains separate; a pipeline implementation is not itself a measured result.
