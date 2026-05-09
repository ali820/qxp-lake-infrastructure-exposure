# qxp-lake-infrastructure-exposure

## Project purpose

This project assesses the **present-day exposure** of transportation infrastructure (roads and railways) to long-term lake expansion across the Qinghai–Xizang Plateau (QXP). It does **not** reconstruct historical road/rail networks, and it does **not** claim that historical infrastructure risk has increased over time. The core question is:

> Given the current (present-day) transportation network, which sections are spatially exposed to lakes that have undergone long-term expansion?

## Important framing note

- This study evaluates **current infrastructure exposure to past lake expansion**, not historical risk evolution.
- Historical road/railway networks are difficult to obtain consistently across the entire QXP; therefore, we overlay observed lake expansion onto the present-day transportation network.
- All results are interpreted as **present-day exposure** or **current spatial exposure**, never as "historical risk increase" or "historical infrastructure impact."
- GLAD is the configured primary product for the 1999–2023 analysis. The GLAD waterC2 extraction completed successfully (115,525 rows, 1999–2023, 4,621 HydroLAKES polygons).
- The QXP study-area boundary was refined to TPBoundary_HF (Krasovsky_1940_Albers → EPSG:4326, 2,609,757 km²), which is a tighter mask excluding western and marginal low-elevation areas. The refined boundary contains 3,803 HydroLAKES polygons, of which 944 are ≥ 1.0 km².
- The pipeline has been run to completion with the refined boundary. Key results: 72 expanding lakes (613 km² combined expansion), 48,115 km transport network, LIEI range 0.12–0.78, 18 of 65 assessed expanding lakes within 5 km of transport.

## Data requirements

Before running the pipeline, you need to prepare the following input data:

| Data | Expected path | Source |
|------|--------------|--------|
| QXP boundary | `data/raw/qxp_boundary/qxp_boundary.shp` | TPBoundary_HF (refined QXP boundary, converted to EPSG:4326) |
| HydroLAKES polygons | `data/raw/hydrolakes/hydrolakes_qxp.shp` | HydroLAKES database, clipped to QXP |
| Roads | `data/raw/roads/roads_qxp.shp` | OSM trunk highways + Natural Earth 1:10m major roads, clipped to QXP |
| Railways | `data/raw/railways/railways_qxp.shp` | OpenStreetMap railways, clipped to QXP |
| Primary lake area CSV | `data/raw/lake_area_csv/qxp_lake_area_glad_1999_2023.csv` | Local conda `gee` GEE export (see `scripts/gee_extract_lake_area.py`) |
| JRC reference lake area CSV | `data/raw/lake_area_csv/qxp_lake_area_1984_2021.csv` | JRC GSW v1.4 export used for 1999–2021 overlap diagnostics |

## Script descriptions

### `scripts/00_check_inputs.py`
Reads `config.yaml` and verifies that all required input files exist. Prints current debug settings, year range, and thresholds.

### `scripts/01_prepare_vectors.py`
Loads QXP boundary, HydroLAKES, roads, and railways. Repairs invalid geometries, reprojects to EPSG:6933, clips to the QXP extent, standardises transport source/class fields, and merges roads + railways into a single transport layer. Also writes `data/processed/transport_network_summary.csv`. In debug mode, subsets to a small number of lakes and their surrounding transport lines.

### `scripts/02_lake_area_change.py`
Reads the configured primary GLAD annual lake area CSV (1999–2023), joins it with lake vector geometries, and computes per-lake change metrics: ΔA (km²), expansion rate (%), and slope (km²/yr). Identifies expanding lakes based on configurable thresholds. By default the script fails if the configured start or end year is absent, so a missing 2023 export cannot silently fall back to a shorter period.

### `scripts/07_water_product_consistency.py`
Compares GLAD and JRC lake-area series during their overlapping years (1999–2021). It writes lake-level diagnostics and a summary of correlation, RMSE, and expansion-class agreement.

### `scripts/03_transport_distance.py`
For each expanding lake, computes the nearest distance to the current transport network and the total transport length within 1, 3, 5, and 10 km buffers.

### `scripts/04_exposure_index.py`
Computes the Lake–Infrastructure Exposure Index (LIEI) by log-transforming area expansion and expansion rate, min–max normalising four components, and applying weighted summation. Classifies lakes into Low, Moderate, High, and Very high exposure quartiles.

### `scripts/05_figures.py`
Generates summary figures: histograms of lake expansion and distance to transport, LIEI classification bar chart, top-30 high-exposure lake table, and a simple spatial distribution map.

### `scripts/06_sensitivity_analysis.py`
Tests the sensitivity of LIEI rankings to full-factorial weight multipliers (0.5, 0.75, 1.0, 1.25, and 1.5 for each component; 624 non-baseline combinations after renormalisation). Reports Spearman rank correlation, category change percentage, and top-30 overlap. Generates a three-panel sensitivity figure.

### `scripts/utils.py`
Shared utilities: config loading, directory creation, file existence checks, geometry cleaning, min–max normalisation, and safe file writing.

### `scripts/gee_extract_lake_area.py`
Canonical local conda `gee` Python script using the GEE Python API to extract annual lake water area from GLAD waterC2 annual percent tiles for 1999–2023. Annual area is computed as the pixel-area-weighted sum of `water_percent / 100`. The script follows the same asset-load, annual-extraction, flatten, and Drive-export pattern as the JRC extraction workflow.

### `gee/01_extract_glad_lake_area.js`
Code Editor template for the same GLAD extraction, retained for manual inspection or emergency reruns from the browser. It is not the primary workflow.

### `scripts/gee_extract_full.py`
Fallback Python script using a local HydroLAKES shapefile to construct a GEE FeatureCollection for the same GLAD 1999–2023 extraction. It does not simplify HydroLAKES geometries by default. Set `EE_PROJECT` only if your Earth Engine account requires an explicit project.

### `scripts/gee_export_water_boundary.py`
Python script using the GEE Python API to export JRC water boundary rasters for key historical years. This is retained for visual inspection, not for the GLAD primary analysis.

### `scripts/download_osm_roads.py`
Optional raw-data helper that downloads OSM highways and railways for the QXP using tiled Overpass API queries with JSON output. It can request motorway through residential road classes across multiple Overpass instances with automatic retry. The current manuscript analysis uses the prepared road layer described above: OSM trunk highways plus Natural Earth 1:10m major roads.

## How to run

```bash
cd qxp-lake-infrastructure-exposure
bash run_pipeline.sh
```

The pipeline stops on the first error (`set -e`). Each step depends on the outputs of the previous step. The script uses `/opt/miniconda3/envs/gee/bin/python` by default; override it with `PYTHON=/path/to/python bash run_pipeline.sh` if needed.

### Pipeline steps

| Step | Script | Description |
|------|--------|-------------|
| 00 | `scripts/00_check_inputs.py` | Verify all input files exist |
| 01 | `scripts/01_prepare_vectors.py` | Load, clean, reproject, clip vector layers |
| 02 | `scripts/02_lake_area_change.py` | Compute per-lake area change metrics |
| 03 | `scripts/07_water_product_consistency.py` | Compare GLAD and JRC over 1999–2021 |
| 04 | `scripts/03_transport_distance.py` | Compute lake-to-transport proximity |
| 05 | `scripts/04_exposure_index.py` | Compute LIEI and classify lakes |
| 06 | `scripts/05_figures.py` | Generate summary figures |
| 07 | `scripts/06_sensitivity_analysis.py` | Test LIEI weight sensitivity |

## Debug mode

Set `analysis.debug: true` in `config.yaml` to run the pipeline on a small subset of lakes. This is useful for:

- Testing the pipeline with new input data
- Checking outputs without long processing times
- Developing and debugging individual scripts

When `debug: true`:
- `01_prepare_vectors.py` keeps only the first `debug_lake_count` lakes and clips transport to a 20 km buffer around them
- `03_transport_distance.py` processes only the debug subset
- All other scripts automatically pick up the reduced datasets

Set `debug: false` for the full production run.
