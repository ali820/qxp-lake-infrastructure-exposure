"""
00_check_inputs.py
Check that all required input files exist and print project configuration.
"""

import sys
from utils import read_config, check_file_exists


def main():
    config = read_config("config.yaml")
    paths = config["paths"]
    analysis = config["analysis"]
    data_sources = config.get("data_sources", {})

    print("=" * 60)
    print("  qxp-lake-infrastructure-exposure — Input Check")
    print("=" * 60)

    # ----------------------------------------------------------
    # 1. Check required input files
    # ----------------------------------------------------------
    all_ok = True
    checks = [
        (paths["qxp_boundary"], "QXP boundary shapefile"),
        (paths["hydrolakes"], "HydroLAKES shapefile"),
        (paths["roads"], "Roads shapefile"),
        (paths["railways"], "Railways shapefile"),
        (paths["lake_area_csv"], "Primary GLAD lake area CSV"),
    ]
    for fpath, desc in checks:
        ok = check_file_exists(fpath, desc)
        all_ok = all_ok and ok

    if "jrc_lake_area_csv" in paths:
        check_file_exists(paths["jrc_lake_area_csv"], "JRC consistency-reference CSV")

    # ----------------------------------------------------------
    # 2. Print configuration
    # ----------------------------------------------------------
    print("\n--- Analysis configuration ---")
    if data_sources:
        print(f"  Primary lake data:       {data_sources.get('primary_lake_area', 'not specified')}")
        print(f"  Reference lake data:     {data_sources.get('consistency_reference', 'not specified')}")
    print(f"  Start year:               {analysis['start_year']}")
    print(f"  End year:                 {analysis['end_year']}")
    print(f"  Require exact years:      {analysis.get('require_exact_years', True)}")
    print(f"  Min lake area (km²):      {analysis['min_lake_area_km2']}")
    print(f"  ΔA threshold (km²):       {analysis['delta_area_threshold_km2']}")
    print(f"  Expansion rate threshold: {analysis['expansion_rate_threshold_percent']}%")
    print(f"  Buffer distances (km):    {analysis['buffer_distances_km']}")
    print(f"  DEBUG mode:               {analysis['debug']}")
    if analysis["debug"]:
        print(f"  Debug lake count:         {analysis['debug_lake_count']}")
    print(f"  Target CRS:               {config['crs']['target']}")
    print("=" * 60)

    if not all_ok:
        print("\n[ERROR] Required input files are missing. "
              "Prepare the primary GLAD lake-area CSV before running the pipeline.")
        return 1
    else:
        print("\n[OK] All input files found.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
