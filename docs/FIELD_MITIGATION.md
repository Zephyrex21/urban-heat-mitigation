# Field-measured mitigation benchmark (V2.4)

This is a retrospective, reproducible benchmark of **direct pavement surface temperature contrasts** (treated minus uncoated asphalt). It adds a measured, independently sourced field-evidence track to the separate satellite intervention pilot and synthetic XGBoost sensitivity engine. It does not validate the XGBoost engine, tree planting, roofs, water interventions, Indian city-scale LST or exposure to heat.

## Data and provenance

The numerical source tables are preserved in [data/research/field_mitigation](../data/research/field_mitigation) with article/report URLs and precise locators. Transcriptions retain published differences and, where available, treatment/control means and counts. The official Phoenix report was used because the journal's source workbook download was unavailable during acquisition. Its related paper's dataset is still identified in the registry. These are public numerical study summaries, not newly collected or individual raw sensor measurements.

| Study | Source | Periods | Sampled locations | Site-period contrasts |
|---|---|---:|---:|---:|
| Phoenix, 2020 | City of Phoenix / Arizona State University, 2021, Table 6 (printed p. 15); related DOI 10.1038/s41467-023-36972-5 | 4 | 3 | 12 |
| San Antonio, 2023 | City of San Antonio / UTSA, 2024, Table 6 (printed p. 21); related DOI 10.1175/JAMC-D-24-0139.1 | 4 | 6 | 24 |
| Pacoima, 2023 | Taha, 2024, Table 4 (printed p. 17); DOI 10.1088/2515-7620/ad2a8e | 1 | 6 | 6 |

The Phoenix 23 traverse summaries are aggregated within each site-period (rather than treating repeats as independent); the single Garfield noon sample uses MaRTy because the vehicle sensor failed. San Antonio is 24 aggregated matched comparisons; reported differences in Fahrenheit convert by multiplying 5/9, not subtracting 32. Pacoima consists of all six rows of a **single illustrative transect**, at 17:42–18:09 PDT; its side-by-side RT contrasts are the compatible outcome, not its difference-of-differences. It is a distinct study, but the streets are correlated and not six independent projects. The three studies use different calendars, materials, instruments, weather and time windows.

## Estimation and evaluation

The benchmark uses a deliberately small model: mean observed contrast by local time-of-day category from the training locations only. It compares with two fixed baselines: zero effect and the training-only global mean. No target, test city, synthetic grid temperature or product labels enter the estimator. Within Phoenix and San Antonio, leave an entire location out. For the retrospective chronological external check, fit to Phoenix 2020 and test on the two 2023 studies entirely held out. Source tables were publicly available before this retrospective benchmark; it is not a blinded prospective trial. Do not infer population significance from 42 correlated site-periods.

| Test | Zero-effect RMSE | Training mean RMSE | Time-of-day RMSE |
|---|---:|---:|---:|
| Held-out locations, Phoenix | 4.765°C | 2.542°C | 1.407°C |
| Held-out locations, San Antonio | 1.984°C | 2.179°C | 2.348°C |
| Pooled within-study | 3.193°C | 2.306°C | 2.082°C |
| Phoenix-trained → San Antonio | 1.984°C | 4.514°C | 5.046°C |
| Phoenix-trained → Pacoima (example transect) | 3.910°C | 1.764°C | 2.822°C |

**Transfer gate: failed.** The time-of-day estimator does not beat zero-effect RMSE in every external study. Do not transfer coefficients or numeric cooling predictions to an unseen city. Even the within-study San Antonio result fails to beat zero. The pooled improvement is not a substitute for this failure. The benchmark documents 8 warming site-period contrasts in San Antonio; excluding them would bias results.

## Albedo-aware diagnostic

San Antonio Table 7 (printed p. 29) reports three sites' measured treatment and control albedos from a separate radiation campaign. The diagnostic uses all six corresponding daytime outcomes and the linearized relation ΔT ≈ −Δalbedo × incoming shortwave / effective conductance. Fixed reference assumptions: 800 W/m² (noon), 500 W/m² (afternoon), 20 W/m²/K effective conductance. They are illustrative assumptions, not co-temporal observed meteorology or a validated energy-balance solution. The full 27-case grid (600/800/1000, 300/500/700 W/m² and 15/20/30 W/m²/K) is preserved, not tuned or cherry-picked. The separate fitted model uses a nonnegative slope, a fixed 1:0.625 day-part proxy, and leaves each of the three sites out.

| Method | RMSE | Scope |
|---|---:|---|
| No effect | 3.485°C | Six contrasts |
| Fixed physics | 2.198°C | Post-hoc diagnostic; assumptions, no fitted outcome |
| Held-out site fit | 3.029°C | Three group folds |

Fixed-physics RMSE across the complete sensitivity grid ranges from 1.906 to 2.803°C; this is **not an uncertainty interval or prospective accuracy measure**. This post-hoc analysis shows why a darker treated material can warm rather than cool; it does not establish future performance.

## Independent difference-of-differences context

Pacoima Table 4's example reports both same-time contrasts and changes relative to pre-coating comparisons. Its six segment-level surface difference-of-differences average −5.778°C, ranging −8.410 to −3.080°C. This is a source-reported single-transect example, not a new causal estimate, not an independent location per segment and not the target for the RT model.

## Reproduce

```bash
pip install numpy pandas
python -m models.field_mitigation --verify
python -m unittest discover -s tests -p test_field_mitigation.py -v
```

[Archived benchmark](../models/artifacts/field_mitigation.json) includes source SHA-256 checksums, all site-period predictions and errors, complete cohort results, descriptive ranges, all sensitivity assumptions and the transfer gate. CI replays the committed source tables. The scenario endpoint exports evidence scope and explicitly disallows external quantitative forecasts for synthetic estimates; Evidence Lab presents results including failures.

## Limitations and next evidence

A prospective evaluation needs more independent interventions, representative repeated measurements, documented materials and baseline condition, co-temporal radiation and weather, verified untreated control surfaces, and common measurement support across study sites. Indian city-scale forecasts require independently measured Indian interventions. Air temperature, mean radiant temperature and human thermal comfort are distinct outcomes. The field reference demonstrates robust research workflow and uncertainty boundaries, not certification of cooling effectiveness.
