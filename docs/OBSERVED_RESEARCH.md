# Observed-data supervised research and intervention validation

## Status and separation

This is a separate research pipeline, not a replacement for the synthetic map and scenario model. The first acquisition and training workflow completed successfully; the measured pilot results are below. No empirical intervention effect is claimed until independent intervention records are supplied and evaluated. The archived single-scene validation remains intact.

## Acquisition design

A bounded, fixed pilot uses six cities (Delhi, Ahmedabad, Bengaluru, Hyderabad, Kolkata and Pune), 2024 and 2025, and four predefined seasonal windows (Jan–Feb, Mar–May, Jun–Sep, Oct–Dec). These windows are calendar strata, not precise regional monsoon onset definitions. The city center defines a 12 × 12 km UTM research grid of 1,600 300 m cells; it is not the existing full synthetic city grid. Selection is at most one accepted Landsat 8/9 L2SP scene in each city-period, checking up to three lowest scene-cloud candidates in the initial pilot with at least 95% AOI overlap. Clear-scene selection and missing seasonal coverage can bias results; failures are explicitly recorded. Up to 48 accepted scenes, not a promised sample count.

- [USGS Collection 2 QA bands](https://www.usgs.gov/landsat-missions/landsat-collection-2-quality-assessment-bands): reject fill, dilated cloud, cirrus, cloud, shadow and snow; reject saturated/terrain-occluded pixels. Water is retained.
- Thermal DN scaling: 0.00341802 × DN + 149 K, converted to Celsius. Reject missing/out-of-range values; ST_QA ≤ 2 K and cloud distance ≥ 1 km. These stricter cutoffs are predeclared engineering choices, not official universal adequacy criteria.
- Surface reflectance: DN × 0.0000275 − 0.2; require finite [0,1] on all four optical bands. Compute NDVI, NDBI and MNDWI per valid pixel. Joint quality mask prevents differing target/predictor support.
- ESA WorldCover 2021 is independent classified land cover, resampled to an aligned 10 m grid; derive tree/mangrove, built, crop, grass/shrub, water/wetland and bare fractions among valid classes. Other classes are not silently relabeled. It predates all target dates, so land-cover changes after 2021 may not be represented.
- Co-register with nearest-neighbor resampling in local UTM; Landsat pixels from the 30 m product are aggregated to 300 m cells only when ≥70% of the 100 joint pixels pass QA and ≥95% of 900 WorldCover pixels have valid classes. Thermal native resolution is coarser than its distributed grid; pixels are not treated as independent measurements.
- Retain acquisition ID/date, land-cover tile IDs, source catalog, grid geometry, scene selection/exclusions, and SHA-256 of extracted data. No generated samples or fallback labels. SAS credentials are not stored in artifacts.

Sources: [Microsoft STAC Landsat asset documentation](https://planetarycomputer.microsoft.com/docs/quickstarts/reading-stac-r/), [ESA WorldCover](https://esa-worldcover.org/en), [USGS scaling factors](https://www.usgs.gov/faqs/how-do-i-use-a-scale-factor-landsat-level-2-science-products).

## Model and fixed evaluation

Fit fixed histogram gradient boosting (max 120 iterations, 15 leaves, seed 21, no tuning on test data). Compare a training-only seasonal mean against geographic/calendar features, geographic/calendar + WorldCover, and those plus same-acquisition optical indices. No LST, thermal QA, adjacent labels or synthetic attributes are predictor inputs. QA selects valid rows only. Two protocols:
1. Train on 2024 and predict 2025 in known cities (temporal evaluation).
2. Train on 2024 in other cities and predict 2025 in a completely withheld city (joint spatial/temporal transfer).

Require at least four cities with at least 100 records in each year and at least three seasons in each year across the eligible cohort. Reject duplicate cells/scene IDs, missing features, incorrect years and QA violations. Report pooled RMSE, MAE and bias, mean scene-level RMSE, per-season and per-city results. Cell-weighted metrics can overrepresent well-covered scenes; scene-weighted metrics provide a complementary view. No random split of repeated cells, no training on held-out-year labels. The model uses optical measurements from the target acquisition and static land-cover features: it is scene-conditioned estimation, not a weather or LST forecast. No independent in-situ sensor comparison is implied. After evaluation, train a separate final artifact on all acquired data, without using its training error as a validation score.

## Run
Use the [Observed satellite research workflow](https://github.com/Zephyrex21/urban-heat-mitigation/actions/workflows/observed-research.yml) (manual dispatch); it is also automatically triggered on the dedicated pilot branch. Read-only repository permissions, bounded city jobs, no cloud credentials, no automatic deployment of unreviewed results. CSV tables/manifest and model/report are retained as workflow artifacts for 30 days. Download and preserve the artifacts before expiry for exact replay.

Alternatively, on a normal network-enabled machine:
```sh
pip install numpy pandas scipy scikit-learn==1.7.2 joblib rasterio shapely pystac-client planetary-computer
python -m pipeline.acquire_observed --city new_delhi
# Repeat for ahmedabad, bengaluru, hyderabad, kolkata, pune.
python -m models.train_observed --data research-data --out research-results
```
The model refuses an incomplete cohort rather than inventing results. The initial actual report, compressed source tables and final fitted model are committed. The separate expansion workflow resumes accepted scenes and tries up to eight candidates per missing city-period, using the identical quality thresholds and short-circuiting optical downloads when the thermal QA coverage cannot pass. Never publish fixture/test outcomes.

## Independent intervention verification

The template [intervention_evidence_template.csv](../data/research/intervention_evidence_template.csv) is deliberately empty. Use independent documented interventions and matched contemporaneous treated/control LST measurements; identical outcome units and acquisition dates for both groups, same spatial support and quality controls, two pre-intervention time points and one after. Record source URLs and prediction frozen before seeing the measured after-outcome. Select controls using comparable baseline morphology, pre-LST trend, geography and weather; record matching rationale outside the CSV. Do not choose controls based on post-outcomes.

For each pair, estimate (treated post − treated latest pre) − (control post − control latest pre). Exclude pairs whose pre-period difference in change exceeds 2°C, as a fixed screening criterion, not a statistical proof of parallel trends. Aggregate by project; require five eligible independent projects, refuse site reuse across projects, report project-weighted RMSE against observed difference-in-differences, zero-effect baseline, directional agreement and project bootstrap interval. Five projects is a minimal pilot, not strong inferential power. Confounding, changing land use, weather interactions and parallel trends remain limitations. The model does not infer or certify causal effects from cross-sectional tree/temperature associations.

```sh
python -m models.validate_interventions --input independent_measurements.csv --out models/artifacts/intervention_validation.json
```

## Reproducibility tests
Fixtures exercise QA masks, calibrated temperature, cell coverage, land-cover fractions, city/year isolation, supervised training execution and intervention difference-in-differences. All fixtures are synthetic solely for testing mechanics; fixture outputs are not scientific evidence.


## Executed pilot — 29 December 2026

[GitHub Actions run 52472227523](https://github.com/Zephyrex21/urban-heat-mitigation/actions/runs/52472227523) completed both the six city acquisition jobs and the supervised training job. 18,420 QA-screened cell dates across 16 city-scenes, six cities and two years. Hyderabad lacked sufficient eligible observations for both years, so the evaluation used five cities, 7,135 test cell dates and seven 2025 city-scenes. The full model RMSE was 3.258°C in known cities and 7.991°C in unseen cities. The observed land-cover-only model slightly outperformed the full model in known cities (3.224°C); this is an ablation, not grounds for selecting a winner on test data.

| 2025 seasonal subset | Scored cell dates | Full model RMSE, known city | Full model RMSE, unseen city |
| --- | ---: | ---: | ---: |
| Pre-monsoon | 4,151 | 2.25°C | 3.46°C |
| Winter | 1,573 | 5.54°C | 8.69°C |
| Post-monsoon | 1,411 | 2.13°C | 14.27°C |

Monsoon test coverage is absent. Winter/post-monsoon scores largely reflect a single city (Kolkata), not season-wide generalization. High unseen-city error and warm bias warrant more spatial/temporal data and meteorological covariates. RMSE reduction is relative to this specific baseline, not accuracy percentage.

The source tables are stored as deterministic gzip-compressed CSV alongside acquisition manifests in [data/research/pilot](../data/research/pilot). Each hash covers the original uncompressed extracted CSV, verified at load. Data originate from USGS Landsat and ESA WorldCover 2021; retain source attribution (WorldCover is CC BY 4.0). The final model [observed_model.joblib](../models/artifacts/observed_model.joblib) was trained after evaluation on all extracted pilot records; only load the trusted repository artifact in its pinned environment. The final model's own training error is not reported as independent performance. The application does not apply it to the synthetic full-city grids or scenario engine.

Exact evaluated report replay:
```sh
pip install -r requirements-research.txt
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 python -m models.train_observed --data data/research/pilot --verify models/artifacts/observed_supervised.json
```


## Targeted seasonal expansion (executed)

[Actions run 52503972306](https://github.com/Zephyrex21/urban-heat-mitigation/actions/runs/52503972306) completed all six resumed acquisition jobs and the training job. Two additional qualifying scenes contributed 3,086 cell dates (Bengaluru winter 2024 and Ahmedabad post-monsoon 2025). The expanded snapshot has 21,506 cell dates and 18 city-scenes; five cities, eight 2025 scenes and 8,660 rows were scored. The initial pilot is preserved, not overwritten.

| Seasonal subset | Test cell dates | Known city full model RMSE | Unseen city full model RMSE |
| --- | ---: | ---: | ---: |
| Pre-monsoon | 4,151 | 1.550°C | 2.123°C |
| Winter | 1,573 | 6.584°C | 7.277°C |
| Post-monsoon | 2,936 | 1.712°C | 11.365°C |

Overall known-city/full-model RMSE 3.165°C against 6.985°C seasonal baseline; unseen-city/full-model RMSE 7.454°C against 9.109°C seasonal baseline. The known-city land-cover-only model scores 2.978°C, an ablation and not a test-selected deployment decision. Monsoon test coverage remains absent despite additional searches. Changed test support makes cross-run error improvements non-comparable. The pipeline replays the [expanded snapshot](../data/research/expanded) and [expanded report](../models/artifacts/observed_supervised_expanded.json) separately; the original pilot remains available. The trained expanded artifact is not used by the synthetic scenario engine.

## Independent evidence candidates and non-equivalence

A [multi-season Delhi urban park study](https://link.springer.com/article/10.1186/s12982-024-00368-7) supplies relevant observational context but not independently documented before/after intervention pairs for this model. The [Ahmedabad Mahila Housing Trust cool-roof study](https://www.mahilahousingtrust.org/wp-content/uploads/2022/09/MHT_Combating-Climate-Change%E2%80%91induced-Heatstress-2.pdf) studies indoor air and roof-scale measurements, not equivalent to 300 m land-surface temperature. The [Hyderabad cool roof study](https://www.orfonline.org/public/uploads/posts/pdf/20240716154535.pdf) reports roof and indoor sensors before and after installation; the available report is not a matched cell-level intervention dataset with a frozen model prediction. These studies are plausible contextual references, not direct validation evidence.
