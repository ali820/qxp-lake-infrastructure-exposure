"""
02_lake_area_change.py
Compute per-lake area change metrics from the configured annual lake-area CSV
and identify expanding lakes.

Output:
  data/processed/lake_change_stats.csv
  data/processed/lake_change_qxp.gpkg
  data/processed/expanding_lakes_qxp.gpkg
"""

import sys
import pandas as pd
import geopandas as gpd
import numpy as np
from scipy import stats
from utils import read_config, ensure_dir, safe_to_file


def compute_slope(years, areas):
    """
    Compute linear slope (km²/yr) from arrays of years and areas.
    Returns NaN if fewer than 2 data points.
    """
    if len(areas) < 2:
        return np.nan
    slope, _, _, _, _ = stats.linregress(years, areas)
    return slope


def resolve_reference_years(area_df, start_year, end_year, require_exact_years=True):
    """Resolve the configured start/end years against an annual lake-area table."""
    if "year" not in area_df.columns:
        raise ValueError("Lake area CSV must contain a 'year' column.")

    available_years = sorted(pd.Series(area_df["year"]).dropna().astype(int).unique())
    if not available_years:
        raise ValueError("Lake area CSV does not contain any valid years.")

    missing = []
    if start_year not in available_years:
        missing.append(f"start_year={start_year}")
    if end_year not in available_years:
        missing.append(f"end_year={end_year}")

    if missing and require_exact_years:
        available_range = f"{available_years[0]}-{available_years[-1]}"
        raise ValueError(
            "Configured analysis reference year(s) missing from lake area CSV: "
            + ", ".join(missing)
            + f". Available year range is {available_range}. "
            + "Export the configured primary lake-area dataset before running the pipeline, "
            + "or set analysis.require_exact_years: false for an explicit fallback run."
        )

    if missing:
        print(
            f"  WARNING: {', '.join(missing)} not found in CSV. "
            "Using first and last available years because require_exact_years=false."
        )
        return available_years[0], available_years[-1]

    return start_year, end_year


def main():
    config = read_config("config.yaml")
    paths = config["paths"]
    analysis = config["analysis"]

    ensure_dir(paths["processed_dir"])

    start_year = analysis["start_year"]
    end_year = analysis["end_year"]
    start_win = analysis.get("start_window_years", 1)
    end_win = analysis.get("end_window_years", 1)
    min_area = analysis["min_lake_area_km2"]
    delta_thresh = analysis["delta_area_threshold_km2"]
    rate_thresh = analysis["expansion_rate_threshold_percent"]
    require_exact_years = analysis.get("require_exact_years", True)

    # ----------------------------------------------------------
    # 1. Load lake area CSV and lake geometries
    # ----------------------------------------------------------
    print("[1/4] Loading lake area CSV...")
    area_df = pd.read_csv(paths["lake_area_csv"])
    # Expected columns: Hylak_id, year, water_area_km2
    print(f"  CSV rows: {len(area_df)}")
    y1, y2 = resolve_reference_years(
        area_df,
        start_year=start_year,
        end_year=end_year,
        require_exact_years=require_exact_years,
    )

    print("[2/4] Loading processed lakes GeoPackage...")
    lakes_gdf = gpd.read_file(f"{paths['processed_dir']}/lakes_qxp.gpkg", layer="lakes")
    print(f"  Lake geometries: {len(lakes_gdf)}")

    # ----------------------------------------------------------
    # 2. Compute per-lake area change metrics
    # ----------------------------------------------------------
    print("[3/4] Computing lake area change metrics...")

    # Pivot to wide: rows = Hylak_id, columns = year
    area_pivot = area_df.pivot_table(
        index="Hylak_id",
        columns="year",
        values="water_area_km2",
        aggfunc="mean"
    )

    print(f"  Reference period: {y1}–{y2}")

    # Build stats table
    stats_rows = []
    for hylak_id, row in area_pivot.iterrows():
        # Drop NaN values to get actual data points
        valid = row.dropna()
        if len(valid) < 2:
            continue

        years_arr = valid.index.values.astype(float)
        areas_arr = valid.values.astype(float)

        # Multi-year window averages for start and end
        start_years = [y for y in range(y1, y1 + start_win)]
        end_years = [y for y in range(y2 - end_win + 1, y2 + 1)]
        start_values = valid[valid.index.isin(start_years)]
        end_values = valid[valid.index.isin(end_years)]
        a_start = start_values.mean() if len(start_values) > 0 else np.nan
        a_end = end_values.mean() if len(end_values) > 0 else np.nan

        delta = a_end - a_start if (pd.notna(a_start) and pd.notna(a_end)) else np.nan
        rate = (delta / a_start * 100.0) if (pd.notna(a_start) and a_start > 0) else np.nan
        slope = compute_slope(years_arr, areas_arr)

        stats_rows.append({
            "Hylak_id": hylak_id,
            "A_start_km2": a_start,
            "A_end_km2": a_end,
            "delta_A_km2": delta,
            "expansion_rate_percent": rate,
            "slope_km2_yr": slope,
            "n_years": len(valid),
        })

    stats_df = pd.DataFrame(stats_rows)
    print(f"  Lakes with area data: {len(stats_df)}")

    # ----------------------------------------------------------
    # 3. Filter and identify expanding lakes
    # ----------------------------------------------------------
    print("[4/4] Identifying expanding lakes...")

    # Filter by minimum start area
    stats_df = stats_df[stats_df["A_start_km2"] >= min_area].copy()
    print(f"  After min_area filter (>= {min_area} km²): {len(stats_df)}")

    # Identify expanding lakes
    stats_df["is_expanding"] = (
        (stats_df["delta_A_km2"] > delta_thresh) &
        (stats_df["expansion_rate_percent"] > rate_thresh)
    )
    n_expanding = stats_df["is_expanding"].sum()
    print(f"  Expanding lakes: {n_expanding}")

    # ----------------------------------------------------------
    # 4. Merge with lake geometries and save
    # ----------------------------------------------------------
    print("\nSaving outputs...")

    # Save stats table
    safe_to_file(stats_df, f"{paths['processed_dir']}/lake_change_stats.csv")

    if len(stats_df) == 0:
        print("  WARNING: No lakes passed the min_area filter. Creating empty output files.")
        # Create empty GeoPackage with correct CRS
        empty_gdf = gpd.GeoDataFrame(columns=lakes_gdf.columns, crs=lakes_gdf.crs)
        safe_to_file(empty_gdf, f"{paths['processed_dir']}/lake_change_qxp.gpkg",
                     layer="lake_change")
        safe_to_file(empty_gdf, f"{paths['processed_dir']}/expanding_lakes_qxp.gpkg",
                     layer="expanding_lakes")
        return 0

    # Merge stats with geometries
    lakes_change = lakes_gdf.merge(stats_df, on="Hylak_id", how="inner")
    print(f"  Merged geometries: {len(lakes_change)}")

    safe_to_file(lakes_change, f"{paths['processed_dir']}/lake_change_qxp.gpkg",
                 layer="lake_change")

    # Expanding lakes subset
    expanding = lakes_change[lakes_change["is_expanding"]].copy()
    if len(expanding) == 0:
        print("  WARNING: No expanding lakes found. Check thresholds or input data.")
        empty_exp = gpd.GeoDataFrame(columns=lakes_change.columns, crs=lakes_change.crs)
        safe_to_file(empty_exp, f"{paths['processed_dir']}/expanding_lakes_qxp.gpkg",
                     layer="expanding_lakes")
        return 0

    safe_to_file(expanding, f"{paths['processed_dir']}/expanding_lakes_qxp.gpkg",
                 layer="expanding_lakes")

    print("\nDone — 02_lake_area_change.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
