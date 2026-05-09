"""
GEE Python script: extract annual lake water area from GLAD global surface
water dynamics (waterC2) for HydroLAKES polygons on the Qinghai-Xizang Plateau.

Canonical GEE extraction script for the project.

Output: CSV to Google Drive.
Columns: Hylak_id, year, water_area_km2

Usage:
    conda activate gee
    # Optional, only when Earth Engine requires an explicit project:
    # export EE_PROJECT=your-earth-engine-project
    python scripts/gee_extract_lake_area.py

Prerequisites:
    - ee.Authenticate() completed
    - HydroLAKES_QXP asset uploaded to GEE
    - QXP_boundary asset uploaded to GEE

Note:
    GLAD waterC2 annual percent tiles cover 1999-2023. Annual lake area is
    computed as the pixel-area-weighted sum of annual water percent
    (water_percent / 100) inside each HydroLAKES polygon.
"""

import ee
import sys
import os
import urllib.error
import urllib.request

# ============================================================
# 0. Configuration
# ============================================================

# Adjust these asset paths to match your GEE account
HYDROLAKES_ASSET = "users/aliababa/HydroLAKES_QXP"  # <-- UPDATE
QXP_BOUNDARY_ASSET = "users/aliababa/QXP_boundary"  # <-- UPDATE

# Year range for GLAD waterC2 annual percent tiles.
START_YEAR = 1999
END_YEAR = 2023

# Public GLAD waterC2 tile archive.
GLAD_WATERC2_HTTPS_BASE = "https://storage.googleapis.com/earthenginepartners-hansen/waterC2"
GLAD_WATERC2_GS_BASE = "gs://earthenginepartners-hansen/waterC2"

# 10 x 10 degree tile top-left coordinates covering the QXP boundary
# (approximately 69.5-104.1 E, 25.6-40.1 N). Keep the northern/eastern edge
# tiles because the study-area polygon slightly crosses 40 N and extends beyond
# 100 E.
GLAD_TILE_TOP_LEFT_LATS = [50, 40, 30]
GLAD_TILE_TOP_LEFT_LONS = [60, 70, 80, 90, 100]

# Google Drive export settings
DRIVE_FOLDER = "GEE_exports"
OUTPUT_FILENAME_PREFIX = "qxp_lake_area_glad_1999_2023"
VERIFY_TILE_AVAILABILITY = True


def _glad_tile_label(lat_top, lon_left):
    lat_label = f"{abs(int(lat_top))}{'S' if lat_top < 0 else 'N'}"
    lon_label = f"{abs(int(lon_left)):03d}{'W' if lon_left < 0 else 'E'}"
    return f"{lat_label}_{lon_label}"


def glad_tile_url(year, lat_top, lon_left):
    """Return the public GLAD waterC2 annual-percent HTTPS URL (for preflight checks)."""
    tile = _glad_tile_label(lat_top, lon_left)
    return f"{GLAD_WATERC2_HTTPS_BASE}/{tile}/{int(year)}_percent.tif"


def glad_tile_gs_url(year, lat_top, lon_left):
    """Return the GLAD waterC2 annual-percent gs:// URL (for GEE loadGeoTIFF)."""
    tile = _glad_tile_label(lat_top, lon_left)
    return f"{GLAD_WATERC2_GS_BASE}/{tile}/{int(year)}_percent.tif"


def verify_glad_tile_availability(years=None, stop_after_first_missing=True):
    """Fail before submitting a GEE task if required GLAD GeoTIFF URLs are unavailable."""
    if years is None:
        years = [END_YEAR] + [year for year in range(START_YEAR, END_YEAR) if year != END_YEAR]
    else:
        years = list(years)
    missing = []
    for year in years:
        for lat_top in GLAD_TILE_TOP_LEFT_LATS:
            for lon_left in GLAD_TILE_TOP_LEFT_LONS:
                url = glad_tile_url(year, lat_top, lon_left)
                request = urllib.request.Request(url, method="HEAD")
                try:
                    with urllib.request.urlopen(request, timeout=20):
                        pass
                except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
                    missing.append(url)
                    if stop_after_first_missing:
                        break
            if missing and stop_after_first_missing:
                break
        if missing and stop_after_first_missing:
            break

    if missing:
        examples = "\n    ".join(missing[:5])
        raise RuntimeError(
            "Required GLAD waterC2 annual-percent tiles are not accessible. "
            "Do not run the 1999-2023 extraction until the missing public tiles are available, "
            "or replace the workflow with a custom Landsat Collection 2 extraction.\n"
            f"  Missing examples:\n    {examples}"
        )


def initialize_gee():
    """Initialize Earth Engine with error handling."""
    try:
        project = os.environ.get("EE_PROJECT")
        if project:
            ee.Initialize(project=project)
        else:
            ee.Initialize()
        print("Earth Engine initialized successfully.")
    except ee.EEException:
        print("Earth Engine authentication required.")
        print("Run: earthengine authenticate")
        sys.exit(1)


def annual_glad_water_fraction(year):
    """Build a QXP-covering GLAD annual water-fraction image for one year."""
    tile_images = [
        ee.Image.loadGeoTIFF(glad_tile_gs_url(year, lat_top, lon_left))
        for lat_top in GLAD_TILE_TOP_LEFT_LATS
        for lon_left in GLAD_TILE_TOP_LEFT_LONS
    ]
    annual_percent = ee.ImageCollection(tile_images).mosaic().rename("water_percent")
    valid = annual_percent.neq(255)
    return annual_percent.updateMask(valid).clamp(0, 100).divide(100.0).rename("water_fraction")


def extract_lake_area():
    """
    Main function: extract annual water area per HydroLAKES polygon.
    """

    # ----------------------------------------------------------
    # 1. Load assets
    # ----------------------------------------------------------
    print("Loading assets...")
    hydrolakes = ee.FeatureCollection(HYDROLAKES_ASSET)
    qxp_boundary = ee.FeatureCollection(QXP_BOUNDARY_ASSET)
    hydrolakes = hydrolakes.filterBounds(qxp_boundary.geometry())

    print(f"  HydroLAKES asset: {HYDROLAKES_ASSET}")
    print(f"  QXP boundary asset: {QXP_BOUNDARY_ASSET}")
    print("  Primary water product: GLAD waterC2 annual water percent")

    # ----------------------------------------------------------
    # 2. Function: extract water area for one year
    # ----------------------------------------------------------
    def extract_year(year):
        """Extract GLAD fractional annual water area for a single year."""
        water_fraction = annual_glad_water_fraction(year)
        pixel_area = ee.Image.pixelArea().multiply(water_fraction)

        # Sum water area within each HydroLAKES polygon
        lake_areas = pixel_area.reduceRegions(
            collection=hydrolakes,
            reducer=ee.Reducer.sum(),
            scale=30,
        )

        # Convert m2 to km2 and add year field.
        lake_areas = lake_areas.map(lambda f: ee.Feature(None, {
            "Hylak_id": f.get("Hylak_id"),
            "year": year,
            "water_area_km2": ee.Number(f.get("sum")).divide(1e6)
        }))

        return lake_areas

    # ----------------------------------------------------------
    # 3. Build annual FeatureCollections and flatten
    # ----------------------------------------------------------
    print(f"Extracting water area for years {START_YEAR}–{END_YEAR}...")
    yearly_results = [extract_year(year) for year in range(START_YEAR, END_YEAR + 1)]
    all_results = ee.FeatureCollection(yearly_results).flatten()

    # ----------------------------------------------------------
    # 4. Export to Google Drive
    # ----------------------------------------------------------
    print("Submitting export task to Google Drive...")
    task = ee.batch.Export.table.toDrive(
        collection=all_results,
        description=OUTPUT_FILENAME_PREFIX,
        folder=DRIVE_FOLDER,
        fileNamePrefix=OUTPUT_FILENAME_PREFIX,
        fileFormat="CSV",
        selectors=["Hylak_id", "year", "water_area_km2"]
    )
    task.start()
    print(f"  Task started: {task.status()}")
    print(f"  Monitor at: https://code.earthengine.google.com/tasks")
    print(f"  Output will be in Google Drive folder: {DRIVE_FOLDER}/")
    print(f"  File: {OUTPUT_FILENAME_PREFIX}.csv")

    # ----------------------------------------------------------
    # 5. Optional preview
    # ----------------------------------------------------------
    print("\nPreview (first 10 features):")
    try:
        sample = all_results.limit(10).getInfo()
        for feat in sample["features"]:
            props = feat["properties"]
            print(f"  Hylak_id={props.get('Hylak_id')}, "
                  f"year={props.get('year')}, "
                  f"area={props.get('water_area_km2'):.3f} km²")
    except Exception as e:
        print(f"  Could not fetch preview: {e}")

    print("\nDone. Download the CSV from Google Drive and place it in:")
    print(f"  data/raw/lake_area_csv/{OUTPUT_FILENAME_PREFIX}.csv")


if __name__ == "__main__":
    if VERIFY_TILE_AVAILABILITY:
        verify_glad_tile_availability()
    initialize_gee()
    extract_lake_area()
