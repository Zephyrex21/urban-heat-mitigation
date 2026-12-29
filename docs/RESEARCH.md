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
