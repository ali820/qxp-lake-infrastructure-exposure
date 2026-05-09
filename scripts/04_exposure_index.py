"""
04_exposure_index.py
Compute the Lake–Infrastructure Exposure Index (LIEI) for expanding lakes.

Components (each min-max normalised to [0, 1]):
  A_norm  — log-transformed absolute area expansion (delta_A_km2)
  R_norm  — log-transformed expansion rate (expansion_rate_percent)
  D_norm  — 1 − normalised distance to transport (closer = higher exposure)
  L_norm  — transport length within 5 km buffer

Default weights (without distance contraction):
  LIEI = 0.35 * A_norm + 0.25 * R_norm + 0.25 * D_norm + 0.15 * L_norm

Classification: quartile-based — Low, Moderate, High, Very High.

Output:
  data/outputs/qxp_lake_infrastructure_exposure.csv
  data/outputs/qxp_lake_infrastructure_exposure.gpkg
  data/outputs/top_30_high_exposure_lakes.csv
"""

import sys
import numpy as np
import pandas as pd
import geopandas as gpd
from utils import read_config, ensure_dir, minmax_normalize, safe_to_file


def classify_quartiles(series):
    """Assign quartile-based categories to a Series."""
    q25 = series.quantile(0.25)
    q50 = series.quantile(0.50)
    q75 = series.quantile(0.75)

    def _classify(val):
        if val <= q25:
            return "Low"
        elif val <= q50:
            return "Moderate"
        elif val <= q75:
            return "High"
        else:
            return "Very high"

    return series.apply(_classify)


def log_minmax_normalize(series):
    """
    Natural-log transform a strictly positive Series, then min-max normalise it.
    """
    if (series <= 0).any():
        raise ValueError("Log-normalised LIEI components must be strictly positive.")
    return minmax_normalize(np.log(series))


def add_liei_components(gdf):
    """
    Add normalised LIEI component columns to a DataFrame/GeoDataFrame.

    Area expansion and expansion rate are log-transformed before normalisation
    to reduce outlier compression in the composite index.
    """
    gdf = gdf.copy()
    gdf["A_norm"] = log_minmax_normalize(gdf["delta_A_km2"])
    gdf["R_norm"] = log_minmax_normalize(gdf["expansion_rate_percent"])
    gdf["D_norm"] = 1.0 - minmax_normalize(gdf["dist_to_transport_km"])

    col_5km = "transport_len_5km"
    if col_5km in gdf.columns:
        gdf["L_norm"] = minmax_normalize(gdf[col_5km])
    else:
        print("  WARNING: transport_len_5km not found; using zeros for L_norm")
        gdf["L_norm"] = 0.0

    return gdf


def compute_liei(gdf, weights):
    """Compute LIEI from already normalised component columns."""
    return (
        weights["area_expansion"] * gdf["A_norm"] +
        weights["expansion_rate"] * gdf["R_norm"] +
        weights["distance_to_transport"] * gdf["D_norm"] +
        weights["transport_length"] * gdf["L_norm"]
    )


def main():
    config = read_config("config.yaml")
    paths = config["paths"]
    exp_config = config["exposure_index"]

    ensure_dir(paths["output_dir"])

    use_contraction = exp_config["use_distance_contraction"]

    # Select weights
    if use_contraction:
        w = exp_config["weights_with_contraction"]
    else:
        w = exp_config["weights_without_contraction"]

    # ----------------------------------------------------------
    # 1. Load data
    # ----------------------------------------------------------
    print("[1/3] Loading transport exposure data...")
    gdf = gpd.read_file(
        f"{paths['processed_dir']}/lake_transport_exposure_base.gpkg",
        layer="transport_exposure"
    )
    print(f"  Lakes: {len(gdf)}")

    if len(gdf) == 0:
        print("  No lakes to process. Creating empty output files.")
        empty_df = pd.DataFrame(columns=["Hylak_id", "LIEI", "LIEI_category"])
        safe_to_file(empty_df, f"{paths['output_dir']}/qxp_lake_infrastructure_exposure.csv")
        safe_to_file(gdf, f"{paths['output_dir']}/qxp_lake_infrastructure_exposure.gpkg",
                     layer="lake_exposure")
        safe_to_file(empty_df, f"{paths['output_dir']}/top_30_high_exposure_lakes.csv")
        return 0

    # ----------------------------------------------------------
    # 2. Normalise components
    # ----------------------------------------------------------
    print("[2/3] Computing LIEI...")

    gdf = add_liei_components(gdf)

    # ----------------------------------------------------------
    # 3. Compute LIEI
    # ----------------------------------------------------------
    gdf["LIEI"] = compute_liei(gdf, w)

    # Optional: distance contraction term (if enabled)
    if use_contraction and "distance_contraction" in w:
        # Placeholder for future implementation
        print("  NOTE: distance contraction term not yet implemented; skipping.")

    # Classify
    gdf["LIEI_category"] = classify_quartiles(gdf["LIEI"])

    # Print summary
    print(f"  LIEI range: [{gdf['LIEI'].min():.4f}, {gdf['LIEI'].max():.4f}]")
    print(f"  LIEI mean:  {gdf['LIEI'].mean():.4f}")
    print("\n  Category counts:")
    for cat in ["Low", "Moderate", "High", "Very high"]:
        n = (gdf["LIEI_category"] == cat).sum()
        print(f"    {cat}: {n}")

    # ----------------------------------------------------------
    # 4. Save outputs
    # ----------------------------------------------------------
    print("\n[3/3] Saving outputs...")

    safe_to_file(gdf, f"{paths['output_dir']}/qxp_lake_infrastructure_exposure.csv")
    safe_to_file(gdf, f"{paths['output_dir']}/qxp_lake_infrastructure_exposure.gpkg",
                 layer="lake_exposure")

    # Top 30 high-exposure lakes
    top30 = gdf.nlargest(30, "LIEI")
    top_cols = ["Hylak_id", "delta_A_km2", "expansion_rate_percent",
                "dist_to_transport_km", "transport_len_5km",
                "LIEI", "LIEI_category"]
    top30_out = top30[top_cols].copy()
    safe_to_file(top30_out, f"{paths['output_dir']}/top_30_high_exposure_lakes.csv")

    print("\nDone — 04_exposure_index.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
