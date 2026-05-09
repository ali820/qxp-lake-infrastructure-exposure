"""
Local GLAD lake-area extraction - memory-safe version.

Strategy: read ONE window per tile per year from GCS, then process each lake
individually in memory using tiny sub-windows. Never creates large 2D float
arrays — only the uint8 data array (~1.6 GB worst case) and lake-sized masks.

Affine transform element reference (rasterio / GDAL convention):
  Affine(dx, 0, x_origin,  0, dy, y_origin)
  indices: [0]=dx, [1]=0, [2]=x_origin, [3]=0, [4]=dy, [5]=y_origin
  For north-up rasters: dx > 0, dy < 0

Memory:   1 tile data array at a time (uint8, ~1.6 GB max)
          + small sub-window per lake (a few KB to MB)
          No int32 labeled array, no area_grid.copy(), no weighted array
          Peak ~1.6 GB per worker x 2 workers = ~3.2 GB

Speed:    1 GCS read per tile per year (same I/O count as original)
          Lake-by-lake rasterization is fast in-memory

Usage:
    conda activate gee
    GS_NO_SIGN_REQUEST=YES python scripts/gee_extract_glad_local.py
"""

import json
import math
import os
import sys
import time
import numpy as np
import geopandas as gpd
import pandas as pd
import rasterio
from rasterio import features as rio_features
from rasterio.transform import from_origin as transform_from_origin
from shapely.geometry import box
from shapely.ops import unary_union
import multiprocessing as mp

os.environ.setdefault("GS_NO_SIGN_REQUEST", "YES")

GLAD_GS_BASE = "gs://earthenginepartners-hansen/waterC2"
START_YEAR = 1999
END_YEAR = 2023
HYDROLAKES_PATH = "data/raw/hydrolakes/hydrolakes_qxp.shp"
OUTPUT_PATH = "data/raw/lake_area_csv/qxp_lake_area_glad_1999_2023.csv"

GLAD_TILES = [
    (lat, lon)
    for lat in [50, 40, 30]
    for lon in [60, 70, 80, 90, 100]
]

METERS_PER_DEG_LAT = 111320.0
METERS_PER_DEG_LON_EQ = 111320.0
TILE_SIZE_DEG = 10.0
PAD_DEG = 0.01
N_WORKERS = 2
MAX_READ_RETRIES = 3


def tile_url(year, lat_top, lon_left):
    lat = f"{abs(int(lat_top))}{'S' if lat_top < 0 else 'N'}"
    lon = f"{abs(int(lon_left)):03d}{'W' if lon_left < 0 else 'E'}"
    return f"{GLAD_GS_BASE}/{lat}_{lon}/{year}_percent.tif"


def tile_wgs84_bounds(lat_top, lon_left):
    return (lon_left, lat_top - TILE_SIZE_DEG,
            lon_left + TILE_SIZE_DEG, lat_top)


def read_with_retry(src, window):
    """Read a raster window with retry on transient GCS errors."""
    last_err = None
    for attempt in range(1, MAX_READ_RETRIES + 1):
        try:
            data = src.read(1, window=window)
            return data
        except rasterio.errors.RasterioIOError as e:
            last_err = e
            if attempt < MAX_READ_RETRIES:
                wait = 2 ** attempt
                print(f"    [retry {attempt}/{MAX_READ_RETRIES}] GCS read error, "
                      f"waiting {wait}s: {e}", flush=True)
                time.sleep(wait)
    raise last_err


def process_tile(year, lat_top, lon_left, subset, results_list):
    """
    Read one GLAD tile window, then process each lake in `subset`
    individually. Appends (Hylak_id, year, water_area_km2) tuples to
    results_list.

    The number of lakes in `subset` has no impact on peak memory because
    each lake is processed with its own tiny sub-window, one at a time.
    """
    tb = tile_wgs84_bounds(lat_top, lon_left)

    # Union bounding box of all lakes intersecting this tile
    try:
        union_geom = unary_union(subset.geometry.values)
    except Exception:
        union_geom = subset.geometry.unary_union
    minx, miny, maxx, maxy = union_geom.bounds
    minx -= PAD_DEG; miny -= PAD_DEG
    maxx += PAD_DEG; maxy += PAD_DEG
    minx = max(minx, tb[0]); miny = max(miny, tb[1])
    maxx = min(maxx, tb[2]); maxy = min(maxy, tb[3])

    if minx >= maxx or miny >= maxy:
        for _, lake in subset.iterrows():
            results_list.append((int(lake["Hylak_id"]), year, 0.0))
        return

    try:
        src = rasterio.open(tile_url(year, lat_top, lon_left))
    except rasterio.errors.RasterioIOError:
        for _, lake in subset.iterrows():
            results_list.append((int(lake["Hylak_id"]), year, 0.0))
        return

    try:
        # Read the window covering all lakes in this tile (ONE GCS read, with retry)
        win_full = src.window(minx, miny, maxx, maxy)
        data = read_with_retry(src, win_full)  # uint8, (rows, cols)
        if data.size == 0:
            for _, lake in subset.iterrows():
                results_list.append((int(lake["Hylak_id"]), year, 0.0))
            return

        wt = src.window_transform(win_full)
        # Affine elements: [0]=dx, [2]=x_origin, [4]=dy, [5]=y_origin
        dx = wt[0]   # pixel width in degrees (> 0)
        dy = wt[4]   # pixel height in degrees (< 0 for north-up)
        x0 = wt[2]   # left edge
        y0 = wt[5]   # top edge
        rows, cols = data.shape

        # 1D pixel area per row (float64, rows elements only)
        lats = y0 + (np.arange(rows) + 0.5) * dy
        lat_rad = np.radians(lats)
        dx_m = abs(dx) * METERS_PER_DEG_LON_EQ * np.cos(lat_rad)
        dy_m = abs(dy) * METERS_PER_DEG_LAT
        row_area_m2 = (dy_m * dx_m).astype(np.float64)

        abs_dx = abs(dx)
        abs_dy = abs(dy)

        # Process each lake individually using tiny sub-windows
        for _, lake in subset.iterrows():
            geom = lake.geometry
            hid = int(lake["Hylak_id"])

            if geom is None or geom.is_empty:
                results_list.append((hid, year, 0.0))
                continue

            lx, ly, ux, uy = geom.bounds

            # Convert geographic bounds to pixel row/col
            r1 = int(math.floor((y0 - uy) / abs_dy))
            c1 = int(math.floor((lx - x0) / abs_dx))
            r2 = int(math.ceil((y0 - ly) / abs_dy))
            c2 = int(math.ceil((ux - x0) / abs_dx))

            r1 = max(0, r1); c1 = max(0, c1)
            r2 = min(rows, r2); c2 = min(cols, c2)

            if r1 >= r2 or c1 >= c2:
                results_list.append((hid, year, 0.0))
                continue

            sub_data = data[r1:r2, c1:c2]
            sr, sc = sub_data.shape

            # Sub-window geographic bounds
            sub_minx = x0 + c1 * dx
            sub_maxy = y0 + r1 * dy
            sub_wt = transform_from_origin(sub_minx, sub_maxy, abs_dx, abs_dy)

            # Rasterize lake geometry -> binary mask (small)
            mask = rio_features.rasterize(
                [(geom, 1)],
                out_shape=(sr, sc),
                transform=sub_wt,
                dtype=np.uint8,
                all_touched=False,
            ).astype(bool)

            # Water area: sum(mask * water_fraction * pixel_area) / 1e6
            valid = (sub_data != 255)
            water_frac = np.where(valid & mask,
                                  sub_data.astype(np.float32) / 100.0,
                                  0.0)
            sub_row_area = row_area_m2[r1:r2, np.newaxis]  # (sr, 1), broadcasts
            water_area_m2 = float(np.sum(water_frac * sub_row_area))
            water_area_km2 = round(water_area_m2 / 1e6, 6)

            results_list.append((hid, year, water_area_km2))

    finally:
        src.close()


def process_year(args):
    """Process one year. Returns list of (Hylak_id, year, water_area_km2)."""
    year, lakes_json = args
    lakes = gpd.GeoDataFrame.from_features(json.loads(lakes_json), crs="EPSG:4326")
    lakes = lakes[lakes["geometry"].notna()].copy()
    results = []

    for lat_top, lon_left in GLAD_TILES:
        tb = tile_wgs84_bounds(lat_top, lon_left)
        tile_box = box(*tb)
        idx = list(lakes.sindex.query(tile_box, predicate="intersects"))
        if not idx:
            continue
        subset = lakes.iloc[idx]
        try:
            process_tile(year, lat_top, lon_left, subset, results)
        except Exception as e:
            print(f"    [WARN] Tile ({lat_top}N, {lon_left}E) year {year} "
                  f"failed after retries: {e}", flush=True)
            # Don't write zero data; missing entries signal a year to re-run

    return results


def _save_partial(results, path):
    """Save partial results as CSV checkpoint."""
    df = pd.DataFrame(results, columns=["Hylak_id", "year", "water_area_km2"])
    df = df.groupby(["Hylak_id", "year"], as_index=False)["water_area_km2"].sum()
    df = df.sort_values(["Hylak_id", "year"]).reset_index(drop=True)
    df.to_csv(path, index=False)


def main():
    print("=" * 60)
    print(" GLAD Local Extraction (memory-safe, 1-read-per-tile)")
    print(f" Period: {START_YEAR}–{END_YEAR}")
    print(f" Workers: {N_WORKERS}")
    print("=" * 60)

    print(f"\nLoading {HYDROLAKES_PATH}...")
    lakes = gpd.read_file(HYDROLAKES_PATH)
    if lakes.crs is None:
        lakes = lakes.set_crs("EPSG:4326")
    else:
        lakes = lakes.to_crs("EPSG:4326")
    lakes = lakes[lakes["geometry"].notna()].copy()
    print(f"  {len(lakes)} lakes loaded")

    lakes_json = lakes.to_json()
    years = list(range(START_YEAR, END_YEAR + 1))
    all_results = []
    t0 = time.time()

    print(f"\nProcessing {len(years)} years...")

    failed_years = []
    try:
        with mp.Pool(processes=N_WORKERS) as pool:
            args = [(yr, lakes_json) for yr in years]
            for i, yr_results in enumerate(pool.imap(process_year, args)):
                yr = years[i]
                all_results.extend(yr_results)
                nz = sum(1 for r in yr_results if r[2] > 0)
                elapsed = time.time() - t0
                n_done = i + 1
                rate = elapsed / n_done if n_done > 0 else 1
                remaining = rate * (len(years) - n_done)
                print(f"  [{n_done}/{len(years)}] Year {yr}: {len(yr_results)} records, "
                      f"{nz} nonzero — {elapsed:.0f}s elapsed, ~{remaining:.0f}s remaining",
                      flush=True)

                # Save partial results every 5 years as checkpoint
                if (n_done % 5 == 0) and all_results:
                    _save_partial(all_results, OUTPUT_PATH + ".partial")
    except Exception as e:
        failed_years = years[len(all_results) // len(lakes):]  # approximate
        print(f"\n[ERROR] Extraction interrupted: {e}", flush=True)
        if all_results:
            _save_partial(all_results, OUTPUT_PATH + ".partial")
            print(f"Partial results saved to {OUTPUT_PATH}.partial", flush=True)
        raise

    elapsed = time.time() - t0
    print(f"\nTotal time: {elapsed:.0f}s ({elapsed/60:.1f} min)")

    # Build DataFrame and deduplicate cross-tile lakes
    df = pd.DataFrame(all_results, columns=["Hylak_id", "year", "water_area_km2"])
    n_before = len(df)
    df = df.groupby(["Hylak_id", "year"], as_index=False)["water_area_km2"].sum()
    if len(df) < n_before:
        print(f"  Cross-tile dedup: {n_before} -> {len(df)} rows")

    df = df.sort_values(["Hylak_id", "year"]).reset_index(drop=True)
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    df.to_csv(OUTPUT_PATH, index=False)
    print(f"Saved: {OUTPUT_PATH} ({len(df)} rows)")
    print("Done.")


if __name__ == "__main__":
    main()
