# Project Plan: Present-day transportation infrastructure exposure to long-term lake expansion across the Qinghai–Xizang Plateau

## 1. Research background

The Qinghai–Xizang Plateau (QXP) hosts thousands of lakes that have undergone substantial area changes over recent decades. Previous studies have linked these changes to climate warming, glacier melt, precipitation change, and permafrost-related hydrological processes. While lake expansion has been widely documented, the spatial relationship between expanding lakes and transportation infrastructure (roads and railways) remains poorly quantified.

## 2. Core scientific question

**What is the present-day exposure of current transportation infrastructure to long-term (1999–2023) lake expansion across the QXP, and where are the spatial hotspots of this exposure?**

Key framing:
- We assess **present-day** exposure, not historical risk evolution.
- We overlay observed long-term lake expansion onto the **current** transportation network.
- We do not reconstruct historical road/rail alignments.

## 3. Data sources

| Dataset | Role | Source |
|---------|------|--------|
| HydroLAKES | Lake polygon base map | HydroLAKES v1.0 |
| GLAD global surface water dynamics waterC2 | Primary annual lake water area (1999–2023) | GLAD public Landsat Collection 2 waterC2 tiles |
| JRC Global Surface Water (Yearly History) | Historical/reference lake water area and GLAD/JRC overlap diagnostics (1984–2021; overlap 1999–2021) | GEE: JRC/GSW1_4/YearlyHistory |
| QXP boundary | Study area mask | Project polygon with source attribute `TP_Lake v3.1` |
| Roads (present-day) | Transportation exposure | OSM trunk highways + Natural Earth 1:10m major roads |
| Railways (present-day) | Transportation exposure | OpenStreetMap |

## 4. Method workflow

1. **Lake area change extraction** (GEE): For each uploaded HydroLAKES polygon asset, extract annual water area from GLAD waterC2 annual water-percent tiles for 1999–2023. Annual area is computed as the pixel-area-weighted sum of `water_percent / 100`. Export as CSV.

2. **GLAD/JRC consistency diagnostics** (Python): Compare GLAD and JRC annual lake-area series during the 1999–2021 overlap using lake-level correlation, RMSE, and expansion-class agreement.

3. **Lake expansion identification** (Python): Compute start-area, end-area, absolute change (ΔA), expansion rate (%), and linear slope from the GLAD primary series. Classify lakes as "expanding" if ΔA > threshold and expansion rate > threshold.

4. **Transport network processing** (Python): Merge roads and railways into a unified transport layer. Reproject all data to EPSG:6933 (WGS 84 / NSIDC EASE-Grid 2.0 Global, an equal-area projection) for area and distance calculations.

5. **Proximity analysis** (Python): For each expanding lake, compute nearest distance to transport and total transport length within buffer zones (1, 3, 5, 10 km).

6. **Lake–Infrastructure Exposure Index (LIEI)** (Python): Log-transform ΔA and expansion rate, normalise four components (log ΔA, log expansion rate, 1 − distance, buffer transport length), apply weighted summation, and classify into quartile-based exposure categories (Low, Moderate, High, Very high).

## 5. Expected outputs

| Output | Format | Description |
|--------|--------|-------------|
| `lake_change_stats.csv` | CSV | Per-lake area change metrics |
| `expanding_lakes_qxp.gpkg` | GeoPackage | Vector of expanding lakes |
| `lake_transport_exposure_base.gpkg` | GeoPackage | Lakes with distance and buffer metrics |
| `qxp_lake_infrastructure_exposure.csv` | CSV | Full LIEI table |
| `qxp_lake_infrastructure_exposure.gpkg` | GeoPackage | LIEI as spatial layer |
| `top_30_high_exposure_lakes.csv` | CSV | Top-30 high-exposure lakes |
| Figures | PNG/PDF | Histograms, bar charts, spatial map |
| `transport_network_summary.csv` | CSV | Transport segment counts and lengths by infrastructure type, source, and class |
| `water_product_consistency.csv` | CSV | GLAD/JRC overlap diagnostics by lake |
| `water_product_consistency_summary.csv` | CSV | Summary of GLAD/JRC consistency diagnostics |

## 6. Planned figures

1. Histogram of lake area expansion (ΔA, km²)
2. Histogram of lake-to-transport nearest distance (km)
3. Bar chart of LIEI categories by lake count
4. Spatial map: expanding lakes coloured by LIEI category, overlaid with transport network
5. Table of top-30 high-exposure lakes

## 7. Limitations

- **Present-day network assumption**: We use the current transportation network, not historical alignments. Results represent present-day exposure, not historical risk evolution.
- **Lake boundary accuracy**: HydroLAKES polygons represent approximate lake boundaries and may not capture seasonal or interannual shoreline variations precisely.
- **Cross-product consistency**: GLAD and JRC use different water variables and algorithms. The 1999–2021 overlap must be checked before interpreting the 2022–2023 GLAD extension.
- **GLAD water-percent interpretation**: The primary GLAD area metric represents the pixel-area-weighted annual water fraction, not an end-of-season shoreline snapshot.
- **Buffer-based proximity**: Buffer distances are simple Euclidean measures and do not account for topography, permafrost, or hydrological connectivity.
- **Weight subjectivity**: LIEI weights are expert-assigned; sensitivity analysis is recommended.
- **Infrastructure scope**: The analysis covers trunk highways and major roads. Local roads, unpaved tracks, and construction-access routes are outside the scope of the present study.

## 8. One-week advancement plan

| Day | Task |
|-----|------|
| Day 1 | Project skeleton, config, scripts created. Confirm GEE access and data availability. |
| Day 2 | Prepare input data: QXP boundary, HydroLAKES clip, roads, railways. |
| Day 3 | Run GEE scripts to extract lake area CSV. |
| Day 4 | Run pipeline in debug mode; verify outputs at each step. |
| Day 5 | Full run with `debug: false`; inspect results. |
| Day 6 | Refine figures, check LIEI distribution, sensitivity to weights. |
| Day 7 | Draft manuscript methods and results section. |
