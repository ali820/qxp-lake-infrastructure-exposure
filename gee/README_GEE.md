# GEE Scripts for QXP Lake Area Extraction

## Prerequisites

1. A Google Earth Engine account with Python API authentication in the local conda `gee` environment.
2. HydroLAKES polygons clipped to the QXP uploaded as a GEE asset (`users/yourname/HydroLAKES_QXP`).
3. QXP boundary uploaded as a GEE asset (`users/yourname/QXP_boundary`).

The canonical extraction script for the project is `scripts/gee_extract_lake_area.py`, run with `/opt/miniconda3/envs/gee/bin/python`. The JavaScript files in this directory are Code Editor templates kept for manual inspection or rerunning exports from the browser.

## Scripts

### `../scripts/gee_extract_lake_area.py`

Primary local conda `gee` extraction script. It extracts annual lake water area (km²) for each HydroLAKES polygon from GLAD global surface water dynamics waterC2 annual percent tiles and exports the table to Google Drive. The control flow mirrors the JRC workflow: load assets, define annual extraction, map/flatten annual FeatureCollections, and submit a Drive export.

- **Input assets**: update `HYDROLAKES_ASSET` and `QXP_BOUNDARY_ASSET`
- **Dataset**: GLAD waterC2 public GeoTIFF tiles, `1999_percent.tif` through `2023_percent.tif`
- **Water-area definition**: pixel-area-weighted sum of `water_percent / 100`
- **Period**: 1999-2023
- **Output**: CSV with columns `Hylak_id`, `year`, `water_area_km2`
- **Export destination**: Google Drive folder `GEE_exports/`

### `01_extract_glad_lake_area.js`

Code Editor template for the same GLAD 1999-2023 annual lake-area extraction. This is not the primary workflow.

- **Input asset**: `users/yourname/HydroLAKES_QXP`
- **Dataset**: GLAD waterC2 public GeoTIFF tiles
- **Water-area definition**: pixel-area-weighted sum of `water_percent / 100`
- **Output**: CSV with columns `Hylak_id`, `year`, `water_area_km2`
- **Export destination**: Google Drive folder `GEE_exports/`

### `01_extract_jrc_lake_area.js`

Legacy/reference Code Editor template for extracting JRC Global Surface Water YearlyHistory v1.4. Use this only to regenerate the JRC 1984-2021 reference CSV for GLAD/JRC overlap diagnostics.

### `02_export_water_boundary_key_years.js`

Exports JRC binary water masks as GeoTIFF rasters for key years (1984, 1990, 2000, 2010, 2021). Useful for supplementary maps and historical visual inspection, not for the GLAD primary analysis.

## Usage

1. For the Python API workflow, update asset paths in `scripts/gee_extract_lake_area.py`, authenticate Earth Engine, and run:

   ```bash
   /opt/miniconda3/envs/gee/bin/python scripts/gee_extract_lake_area.py
   ```

2. Monitor the export at https://code.earthengine.google.com/tasks.
3. Download the exported CSV from Google Drive and place it at `data/raw/lake_area_csv/qxp_lake_area_glad_1999_2023.csv`.
4. Only use `gee/01_extract_glad_lake_area.js` if the Python API workflow is unavailable.

## Notes

- This project uses GLAD waterC2 as the primary lake-area product for 1999-2023. JRC GSW YearlyHistory v1.4 (`JRC/GSW1_4/YearlyHistory`) is retained as an independent 1984-2021 historical/reference product and is compared with GLAD over 1999-2021.
- The Python extraction scripts preflight required GLAD GeoTIFF URLs before submitting an Earth Engine task. On 2026-05-08, configured QXP tile URLs for 2024 and 2025 returned 404 while 2023 tile URLs all passed. The study period has been set to 1999–2023 accordingly.
- The export may take significant time for large lake counts; monitor the GEE task queue.
- Scale is set to 30 m. For coarser preview runs, increase to 90 m or 300 m and do not use those preview exports for final analysis.
