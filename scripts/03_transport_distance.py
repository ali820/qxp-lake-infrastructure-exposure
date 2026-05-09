"""
03_transport_distance.py
Compute proximity metrics between expanding lakes and the current
transportation network.

For each expanding lake, calculates:
  - Nearest distance to transport (km)
  - Total transport length within 1, 3, 5, and 10 km buffers (km)

Output:
  data/processed/lake_transport_exposure_base.csv
  data/processed/lake_transport_exposure_base.gpkg
"""

import sys
import numpy as np
import geopandas as gpd
import pandas as pd
from utils import read_config, ensure_dir, safe_to_file


def nearest_distance_km(lake_geom, transport_gdf):
    """Compute nearest distance (km) from a lake geometry to transport lines."""
    distances = transport_gdf.geometry.distance(lake_geom)
    return distances.min() / 1000.0


def transport_length_in_buffer(lake_geom, transport_gdf, buffer_m):
    """
    Compute total transport length (km) within a buffer (in metres)
    around the lake geometry.
    """
    buffered = lake_geom.buffer(buffer_m)
    clipped = gpd.clip(transport_gdf, buffered)
    if len(clipped) == 0:
        return 0.0
    return clipped.geometry.length.sum() / 1000.0


def main():
    config = read_config("config.yaml")
    paths = config["paths"]
    buffers_km = config["analysis"]["buffer_distances_km"]
    debug = config["analysis"]["debug"]

    ensure_dir(paths["processed_dir"])

    # ----------------------------------------------------------
    # 1. Load data
    # ----------------------------------------------------------
    print("[1/3] Loading expanding lakes and transport...")
    expanding = gpd.read_file(
        f"{paths['processed_dir']}/expanding_lakes_qxp.gpkg",
        layer="expanding_lakes"
    )
    transport = gpd.read_file(
        f"{paths['processed_dir']}/transport_qxp.gpkg",
        layer="transport"
    )
    print(f"  Expanding lakes: {len(expanding)}")
    print(f"  Transport segments: {len(transport)}")

    if len(expanding) == 0:
        print("  No expanding lakes to process. Creating empty output files.")
        empty_cols = ["Hylak_id", "dist_to_transport_km"] + \
                     [f"transport_len_{b}km" for b in buffers_km]
        empty_df = pd.DataFrame(columns=empty_cols)
        empty_gdf = gpd.GeoDataFrame(columns=expanding.columns, crs=expanding.crs)
        safe_to_file(empty_df, f"{paths['processed_dir']}/lake_transport_exposure_base.csv")
        safe_to_file(empty_gdf, f"{paths['processed_dir']}/lake_transport_exposure_base.gpkg",
                     layer="transport_exposure")
        return 0

    # ----------------------------------------------------------
    # 2. Compute proximity metrics per lake
    # ----------------------------------------------------------
    print("[2/3] Computing proximity metrics...")

    results = []
    total = len(expanding)

    for idx, row in expanding.iterrows():
        geom = row.geometry
        hylak_id = row["Hylak_id"]

        # Nearest distance to transport
        dist = nearest_distance_km(geom, transport)

        # Build result dict
        lake_result = {
            "Hylak_id": hylak_id,
            "dist_to_transport_km": round(dist, 3),
        }

        # Transport length in each buffer
        for b_km in buffers_km:
            b_m = b_km * 1000
            t_len = transport_length_in_buffer(geom, transport, b_m)
            lake_result[f"transport_len_{b_km}km"] = round(t_len, 3)

        results.append(lake_result)

        if (idx + 1) % 50 == 0 or (idx + 1) == total:
            print(f"  Processed {idx + 1}/{total} lakes")

    # ----------------------------------------------------------
    # 3. Merge and save
    # ----------------------------------------------------------
    print("[3/3] Merging and saving...")

    exposure_df = pd.DataFrame(results)
    exposure_gdf = expanding.merge(exposure_df, on="Hylak_id", how="inner")

    safe_to_file(exposure_df,
                 f"{paths['processed_dir']}/lake_transport_exposure_base.csv")
    safe_to_file(exposure_gdf,
                 f"{paths['processed_dir']}/lake_transport_exposure_base.gpkg",
                 layer="transport_exposure")

    print("\nDone — 03_transport_distance.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
