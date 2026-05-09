"""
01_prepare_vectors.py
Load, clean, reproject, clip, and merge input vector layers.

Output:
  data/processed/lakes_qxp.gpkg
  data/processed/roads_qxp.gpkg
  data/processed/railways_qxp.gpkg
  data/processed/transport_qxp.gpkg

In debug mode, subsets to the first N lakes and clips transport
to a 20 km buffer around them.
"""

import sys
import geopandas as gpd
import pandas as pd
from utils import read_config, ensure_dir, clean_geometries, safe_to_file


OSM_ROAD_CLASSES = {"trunk"}
NATURAL_EARTH_ROAD_CLASSES = {"unknown", "road", "major highway", "track"}


def _normalise_class(value):
    """Convert missing class labels to a stable string."""
    if value is None or pd.isna(value) or str(value).strip() == "":
        return "unknown"
    return str(value).strip()


def infer_road_source(transport_class, original_value=None):
    """
    Infer road data source from the current merged road class field.

    The raw road file contains OSM trunk features and Natural Earth major-road
    features. The Natural Earth records are represented by non-OSM class labels
    in the `highway` field.
    """
    if transport_class in OSM_ROAD_CLASSES:
        return "OpenStreetMap"
    if transport_class in NATURAL_EARTH_ROAD_CLASSES:
        return "Natural Earth"
    return "unknown"


def standardize_roads(roads):
    """Add consistent source and transport class fields for road features."""
    roads = roads.copy()
    raw_highway = roads["highway"] if "highway" in roads.columns else pd.Series([None] * len(roads), index=roads.index)
    roads["infra_type"] = "road"
    roads["transport_class"] = raw_highway.apply(_normalise_class)
    roads["source"] = [
        infer_road_source(transport_class, original_value)
        for transport_class, original_value in zip(roads["transport_class"], raw_highway)
    ]
    return roads


def standardize_railways(railways):
    """Add consistent source and transport class fields for railway features."""
    railways = railways.copy()
    raw_railway = (
        railways["railway"]
        if "railway" in railways.columns
        else pd.Series([None] * len(railways), index=railways.index)
    )
    railways["infra_type"] = "railway"
    railways["transport_class"] = raw_railway.apply(_normalise_class)
    railways["source"] = "OpenStreetMap"
    return railways


def transport_summary(transport):
    """Summarise segment counts and lengths by infrastructure type, source, and class."""
    df = transport.copy()
    df["length_km"] = df.geometry.length / 1000.0
    summary = (
        df.groupby(["infra_type", "source", "transport_class"], dropna=False)
        .agg(segment_count=("geometry", "size"), length_km=("length_km", "sum"))
        .reset_index()
    )
    summary["length_km"] = summary["length_km"].round(3)
    return summary.sort_values(["infra_type", "source", "transport_class"]).reset_index(drop=True)


def main():
    config = read_config("config.yaml")
    paths = config["paths"]
    target_crs = config["crs"]["target"]
    debug = config["analysis"]["debug"]
    debug_n = config["analysis"]["debug_lake_count"]

    ensure_dir(paths["processed_dir"])

    # ----------------------------------------------------------
    # 1. Load QXP boundary
    # ----------------------------------------------------------
    print("[1/5] Loading QXP boundary...")
    qxp = gpd.read_file(paths["qxp_boundary"])
    qxp = clean_geometries(qxp)
    qxp = qxp.to_crs(target_crs)
    # Dissolve to a single polygon (in case of multi-part boundary)
    qxp_boundary = qxp.dissolve()
    print(f"  QXP boundary: {len(qxp_boundary)} polygon(s)")

    # ----------------------------------------------------------
    # 2. Load and process HydroLAKES
    # ----------------------------------------------------------
    print("[2/5] Loading HydroLAKES...")
    lakes = gpd.read_file(paths["hydrolakes"])
    lakes = clean_geometries(lakes)
    lakes = lakes.to_crs(target_crs)
    # Clip to QXP boundary
    lakes = gpd.clip(lakes, qxp_boundary)
    # Compute area in km²
    lakes["area_km2"] = lakes.geometry.area / 1e6
    print(f"  Lakes within QXP: {len(lakes)}")

    # ----------------------------------------------------------
    # 3. Load and process roads
    # ----------------------------------------------------------
    print("[3/5] Loading roads...")
    roads = gpd.read_file(paths["roads"])
    roads = clean_geometries(roads)
    roads = roads.to_crs(target_crs)
    roads = gpd.clip(roads, qxp_boundary)
    roads = standardize_roads(roads)
    print(f"  Road segments within QXP: {len(roads)}")

    # ----------------------------------------------------------
    # 4. Load and process railways
    # ----------------------------------------------------------
    print("[4/5] Loading railways...")
    railways = gpd.read_file(paths["railways"])
    railways = clean_geometries(railways)
    railways = railways.to_crs(target_crs)
    railways = gpd.clip(railways, qxp_boundary)
    railways = standardize_railways(railways)
    print(f"  Railway segments within QXP: {len(railways)}")

    # ----------------------------------------------------------
    # 5. Merge transport and apply debug subset
    # ----------------------------------------------------------
    print("[5/5] Merging transport and applying debug settings...")
    # Combine roads and railways
    transport = gpd.GeoDataFrame(
        gpd.pd.concat([roads, railways], ignore_index=True),
        crs=target_crs
    )

    if debug:
        print(f"  DEBUG: keeping first {debug_n} lakes")
        lakes = lakes.head(debug_n).copy()

        # Clip transport to 20 km buffer around debug lakes
        buffer_20km = lakes.geometry.buffer(20000)  # 20 km in metres
        buffer_union = buffer_20km.union_all()
        transport = gpd.clip(transport, buffer_union)
        print(f"  DEBUG: transport clipped to lake 20 km buffers -> {len(transport)} segments")

    # ----------------------------------------------------------
    # 6. Save outputs
    # ----------------------------------------------------------
    print("\nSaving outputs...")
    safe_to_file(lakes, f"{paths['processed_dir']}/lakes_qxp.gpkg", layer="lakes")
    safe_to_file(roads, f"{paths['processed_dir']}/roads_qxp.gpkg", layer="roads")
    safe_to_file(railways, f"{paths['processed_dir']}/railways_qxp.gpkg", layer="railways")
    safe_to_file(transport, f"{paths['processed_dir']}/transport_qxp.gpkg", layer="transport")
    safe_to_file(
        transport_summary(transport),
        f"{paths['processed_dir']}/transport_network_summary.csv"
    )

    print("\nDone — 01_prepare_vectors.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
