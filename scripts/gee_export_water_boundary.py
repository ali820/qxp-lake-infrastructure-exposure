"""
GEE Python script: export water boundary rasters for key years.

Python API counterpart to gee/02_export_water_boundary_key_years.js.

Key years: 1984, 1990, 2000, 2010, 2021

Output: GeoTIFF water masks exported to Google Drive for each key year.

Usage:
    conda activate gee
    python scripts/gee_export_water_boundary.py
"""

import ee
import sys

# ============================================================
# 0. Configuration
# ============================================================

QXP_BOUNDARY_ASSET = "users/aliababa/QXP_boundary"  # <-- UPDATE
GSW_COLLECTION = "JRC/GSW1_4/YearlyHistory"
DRIVE_FOLDER = "GEE_exports"

# Key years for water boundary export
KEY_YEARS = [1984, 1990, 2000, 2010, 2021]
# If any key year is unavailable in the JRC collection,
# substitute the nearest available year and note in comments.

EXPORT_SCALE = 30  # metres (native JRC resolution)
MAX_PIXELS = 1e12


def initialize_gee():
    """Initialize Earth Engine."""
    try:
        ee.Initialize()
        print("Earth Engine initialized successfully.")
    except ee.EEException:
        print("Earth Engine authentication required.")
        print("Run: earthengine authenticate")
        sys.exit(1)


def export_water_boundaries():
    """Export binary water masks for each key year."""

    print("Loading assets...")
    qxp_boundary = ee.FeatureCollection(QXP_BOUNDARY_ASSET)
    gsw = ee.ImageCollection(GSW_COLLECTION)

    print(f"Exporting water boundaries for years: {KEY_YEARS}")

    for year in KEY_YEARS:
        # Select the water class image for this year
        water_image = gsw.filterDate(
            ee.Date.fromYMD(year, 1, 1),
            ee.Date.fromYMD(year, 12, 31)
        ).first()

        # Binary water mask (waterClass 2 or 3), self-masked
        water_mask = (
            water_image.select("waterClass").eq(2)
            .Or(water_image.select("waterClass").eq(3))
            .selfMask()
            .clip(qxp_boundary)
        )

        # Start export
        task = ee.batch.Export.image.toDrive(
            image=water_mask,
            description=f"QXP_water_boundary_{year}",
            folder=DRIVE_FOLDER,
            fileNamePrefix=f"qxp_water_boundary_{year}",
            scale=EXPORT_SCALE,
            region=qxp_boundary.geometry().bounds(),
            maxPixels=MAX_PIXELS
        )
        task.start()
        print(f"  Export task for {year} started: {task.status()}")

    print(f"\nAll tasks submitted.")
    print(f"Monitor at: https://code.earthengine.google.com/tasks")
    print(f"Output will be in Google Drive folder: {DRIVE_FOLDER}/")


if __name__ == "__main__":
    initialize_gee()
    export_water_boundaries()
