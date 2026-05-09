"""
GEE Python fallback script: annual GLAD lake-area extraction from a local
HydroLAKES QXP shapefile.

Usage:
    conda activate gee
    # Optional, only when Earth Engine requires an explicit project:
    # export EE_PROJECT=your-earth-engine-project
    python scripts/gee_extract_full.py

Output: CSV exported to Google Drive — qxp_lake_area_glad_1999_2023.csv

The canonical project workflow uses scripts/gee_extract_lake_area.py with an
uploaded GEE asset. This fallback keeps HydroLAKES geometries unsimplified by
default; set SIMPLIFY_TOLERANCE_DEGREES explicitly only for exploratory runs.
"""

import ee
import geopandas as gpd
import json
import os
import sys
import urllib.error
import urllib.request

# Config
GLAD_WATERC2_HTTPS_BASE = 'https://storage.googleapis.com/earthenginepartners-hansen/waterC2'
GLAD_WATERC2_GS_BASE = 'gs://earthenginepartners-hansen/waterC2'
START_YEAR = 1999
END_YEAR = 2023
HYDROLAKES_PATH = 'data/raw/hydrolakes/hydrolakes_qxp.shp'
OUTPUT_PREFIX = 'qxp_lake_area_glad_1999_2023'
DRIVE_FOLDER = 'GEE_exports'
SIMPLIFY_TOLERANCE_DEGREES = 0.005
VERIFY_TILE_AVAILABILITY = False

GLAD_TILE_TOP_LEFT_LATS = [50, 40, 30]
GLAD_TILE_TOP_LEFT_LONS = [60, 70, 80, 90, 100]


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


def verify_glad_tile_availability(years=None):
    """Fail before submitting a GEE task if required GLAD GeoTIFF URLs are unavailable."""
    years = list(years) if years is not None else list(range(START_YEAR, END_YEAR + 1))
    missing = []
    for year in years:
        for lat_top in GLAD_TILE_TOP_LEFT_LATS:
            for lon_left in GLAD_TILE_TOP_LEFT_LONS:
                url = glad_tile_url(year, lat_top, lon_left)
                request = urllib.request.Request(url, method='HEAD')
                try:
                    with urllib.request.urlopen(request, timeout=20):
                        pass
                except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
                    missing.append(url)

    if missing:
        examples = '\n    '.join(missing[:5])
        raise RuntimeError(
            'Required GLAD waterC2 annual-percent tiles are not accessible. '
            'Do not run the 1999-2023 extraction until the missing public tiles are available, '
            'or replace the workflow with a custom Landsat Collection 2 extraction.\n'
            f'  Missing examples:\n    {examples}'
        )


def annual_glad_water_fraction(year):
    """Build a QXP-covering GLAD annual water-fraction image for one year."""
    tile_images = [
        ee.Image.loadGeoTIFF(glad_tile_gs_url(year, lat_top, lon_left))
        for lat_top in GLAD_TILE_TOP_LEFT_LATS
        for lon_left in GLAD_TILE_TOP_LEFT_LONS
    ]
    annual_percent = ee.ImageCollection(tile_images).mosaic().rename('water_percent')
    valid = annual_percent.neq(255)
    return annual_percent.updateMask(valid).clamp(0, 100).divide(100.0).rename('water_fraction')


def initialize_gee():
    try:
        project = os.environ.get('EE_PROJECT')
        if project:
            ee.Initialize(project=project)
        else:
            ee.Initialize()
        print('GEE initialized OK')
    except Exception as e:
        print(f'GEE init failed: {e}')
        print('Run: earthengine authenticate')
        sys.exit(1)


def prepare_hydrolakes_gdf(hydro, simplify_tolerance_degrees=SIMPLIFY_TOLERANCE_DEGREES):
    """Convert HydroLAKES geometries to WGS84 without simplification by default."""
    prepared = hydro.to_crs('EPSG:4326').copy()
    if simplify_tolerance_degrees is not None and simplify_tolerance_degrees > 0:
        prepared['geometry'] = prepared['geometry'].simplify(
            simplify_tolerance_degrees,
            preserve_topology=True
        )
    return prepared


def load_hydrolakes_fc(shapefile_path):
    """Load shapefile and convert to a GEE FeatureCollection."""
    print(f'Loading {shapefile_path}...')
    hydro = gpd.read_file(shapefile_path)
    hydro = prepare_hydrolakes_gdf(hydro)
    print(f'  {len(hydro)} lakes loaded')

    # Convert to GeoJSON and create GEE FeatureCollection
    print('  Converting to GEE FeatureCollection...')
    geojson_str = hydro.to_json()
    geojson = json.loads(geojson_str)

    features = []
    for feat in geojson['features']:
        props = {
            'Hylak_id': ee.Number(feat['properties'].get('Hylak_id', 0)),
        }
        features.append(ee.Feature(ee.Geometry(feat['geometry']), props))

    fc = ee.FeatureCollection(features)
    return fc


def extract_lake_areas(hydrolakes_fc):
    """Extract annual water area for each lake and year."""
    def extract_year(year):
        """Build one annual lake-area FeatureCollection."""
        water_fraction = annual_glad_water_fraction(year)
        pixel_area = ee.Image.pixelArea().multiply(water_fraction)

        lake_areas = pixel_area.reduceRegions(
            collection=hydrolakes_fc,
            reducer=ee.Reducer.sum(),
            scale=30,
        )

        # Convert m2 to km2 and add year.
        return lake_areas.map(lambda f: ee.Feature(None, {
            'Hylak_id': f.get('Hylak_id'),
            'year': year,
            'water_area_km2': ee.Number(f.get('sum')).divide(1e6)
        }))

    print(f'Extracting for years {START_YEAR}–{END_YEAR}...')
    yearly_results = [extract_year(year) for year in range(START_YEAR, END_YEAR + 1)]
    all_results = ee.FeatureCollection(yearly_results).flatten()
    return all_results


def export_to_drive(fc):
    """Export FeatureCollection as CSV to Google Drive."""
    task = ee.batch.Export.table.toDrive(
        collection=fc,
        description=OUTPUT_PREFIX,
        folder=DRIVE_FOLDER,
        fileNamePrefix=OUTPUT_PREFIX,
        fileFormat='CSV',
        selectors=['Hylak_id', 'year', 'water_area_km2']
    )
    task.start()
    print(f'Export task started: {task.status()}')
    print(f'Monitor at: https://code.earthengine.google.com/tasks')
    print(f'Output: Google Drive → {DRIVE_FOLDER}/{OUTPUT_PREFIX}.csv')
    return task


def main():
    initialize_gee()
    hydrolakes_fc = load_hydrolakes_fc(HYDROLAKES_PATH)
    results = extract_lake_areas(hydrolakes_fc)
    export_to_drive(results)
    print('\nDone! Check Google Drive for the CSV in a few hours.')
    print(f'Place at: data/raw/lake_area_csv/{OUTPUT_PREFIX}.csv')


if __name__ == '__main__':
    if VERIFY_TILE_AVAILABILITY:
        verify_glad_tile_availability()
    main()
