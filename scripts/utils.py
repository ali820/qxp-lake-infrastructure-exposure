"""
Shared utilities for qxp-lake-infrastructure-exposure pipeline.
"""

import os
import yaml

import geopandas as gpd
import pandas as pd
from shapely.validation import make_valid


def read_config(config_path="config.yaml"):
    """Read YAML configuration file and return a dict."""
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)
    return config


def ensure_dir(path):
    """Create directory if it does not exist."""
    os.makedirs(path, exist_ok=True)


def check_file_exists(path, description="File"):
    """Check whether a file exists. Print a message and return bool."""
    exists = os.path.exists(path)
    if exists:
        print(f"[OK] {description}: {path}")
    else:
        print(f"[MISSING] {description}: {path}")
    return exists


def clean_geometries(gdf):
    """
    Repair invalid geometries in a GeoDataFrame using make_valid.
    Drops rows where geometry is None or empty after repair.
    Returns a cleaned GeoDataFrame.
    """
    gdf = gdf.copy()
    # Repair invalid geometries
    gdf["geometry"] = gdf["geometry"].apply(
        lambda g: make_valid(g) if g is not None else None
    )
    # Drop rows with null or empty geometries
    gdf = gdf[gdf["geometry"].notna() & ~gdf["geometry"].is_empty].copy()
    # Ensure geometry type consistency: promote to Multi where needed
    gdf["geometry"] = gdf["geometry"].apply(
        lambda g: g.buffer(0) if not g.is_valid else g
    )
    return gdf


def minmax_normalize(series):
    """
    Min-max normalise a pandas Series to [0, 1].
    Returns a Series with the same index.
    """
    s_min = series.min()
    s_max = series.max()
    if s_max == s_min:
        return pd.Series(0.0, index=series.index)
    return (series - s_min) / (s_max - s_min)


def safe_to_file(gdf, path, layer=None):
    """
    Write a GeoDataFrame to file (GeoPackage or CSV).
    Auto-detects format from extension.
    For GeoPackage, uses the layer parameter if provided.
    """
    ensure_dir(os.path.dirname(path))
    ext = os.path.splitext(path)[1].lower()
    if ext in [".gpkg"]:
        if layer:
            gdf.to_file(path, layer=layer, driver="GPKG")
        else:
            gdf.to_file(path, driver="GPKG")
    elif ext in [".csv"]:
        gdf.to_csv(path, index=False)
    else:
        raise ValueError(f"Unsupported output format: {ext}")
    print(f"  Saved: {path} ({len(gdf)} rows)")
