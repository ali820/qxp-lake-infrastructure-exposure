"""
07_water_product_consistency.py
Compare the primary GLAD lake-area series with the JRC reference series during
their overlapping years.

Outputs:
  data/processed/water_product_consistency.csv
  data/outputs/water_product_consistency_summary.csv
"""

import sys

import numpy as np
import pandas as pd

from utils import ensure_dir, read_config, safe_to_file


def _pivot_area(area_df):
    required = {"Hylak_id", "year", "water_area_km2"}
    missing = required - set(area_df.columns)
    if missing:
        raise ValueError(f"Lake area table is missing required columns: {sorted(missing)}")
    df = area_df.copy()
    df["year"] = df["year"].astype(int)
    return df.pivot_table(
        index="Hylak_id",
        columns="year",
        values="water_area_km2",
        aggfunc="mean",
    )


def _change_flags(series, min_lake_area_km2, delta_threshold_km2, rate_threshold_percent):
    valid = series.dropna()
    if len(valid) < 2:
        return np.nan, np.nan, np.nan, False

    a_start = float(valid.iloc[0])
    a_end = float(valid.iloc[-1])
    delta = a_end - a_start
    rate = delta / a_start * 100.0 if a_start > 0 else np.nan
    is_expanding = (
        a_start >= min_lake_area_km2
        and delta > delta_threshold_km2
        and pd.notna(rate)
        and rate > rate_threshold_percent
    )
    return delta, rate, a_start, bool(is_expanding)


def _pearson_or_nan(primary_values, reference_values):
    if len(primary_values) < 2:
        return np.nan
    if np.nanstd(primary_values) == 0 or np.nanstd(reference_values) == 0:
        return np.nan
    return float(np.corrcoef(primary_values, reference_values)[0, 1])


def compute_product_consistency(
    primary_df,
    reference_df,
    start_year,
    end_year,
    min_lake_area_km2,
    delta_threshold_km2,
    rate_threshold_percent,
):
    """Return lake-level GLAD-vs-JRC consistency diagnostics for overlap years."""
    primary = _pivot_area(primary_df)
    reference = _pivot_area(reference_df)

    overlap_years = sorted(
        set(primary.columns.astype(int))
        .intersection(set(reference.columns.astype(int)))
        .intersection(range(int(start_year), int(end_year) + 1))
    )
    if len(overlap_years) < 2:
        raise ValueError("Primary and reference lake-area tables have fewer than two overlapping years.")

    overlap_ids = sorted(set(primary.index).intersection(set(reference.index)))
    rows = []
    for hylak_id in overlap_ids:
        paired = pd.DataFrame(
            {
                "primary": primary.loc[hylak_id, overlap_years],
                "reference": reference.loc[hylak_id, overlap_years],
            }
        ).dropna()
        if len(paired) < 2:
            continue

        diff = paired["primary"].to_numpy(dtype=float) - paired["reference"].to_numpy(dtype=float)
        primary_delta, primary_rate, primary_start, primary_expanding = _change_flags(
            paired["primary"],
            min_lake_area_km2,
            delta_threshold_km2,
            rate_threshold_percent,
        )
        reference_delta, reference_rate, reference_start, reference_expanding = _change_flags(
            paired["reference"],
            min_lake_area_km2,
            delta_threshold_km2,
            rate_threshold_percent,
        )

        rows.append(
            {
                "Hylak_id": hylak_id,
                "overlap_start": int(paired.index.min()),
                "overlap_end": int(paired.index.max()),
                "n_overlap_years": int(len(paired)),
                "pearson_r": _pearson_or_nan(
                    paired["primary"].to_numpy(dtype=float),
                    paired["reference"].to_numpy(dtype=float),
                ),
                "mean_diff_km2": float(np.mean(diff)),
                "rmse_km2": float(np.sqrt(np.mean(diff ** 2))),
                "primary_start_area_km2": primary_start,
                "reference_start_area_km2": reference_start,
                "primary_delta_A_km2": primary_delta,
                "reference_delta_A_km2": reference_delta,
                "primary_expansion_rate_percent": primary_rate,
                "reference_expansion_rate_percent": reference_rate,
                "primary_is_expanding": primary_expanding,
                "reference_is_expanding": reference_expanding,
                "classification_agreement": bool(primary_expanding == reference_expanding),
            }
        )

    return pd.DataFrame(rows)


def summarize_consistency(consistency_df):
    """Return one-row summary diagnostics."""
    if consistency_df.empty:
        return pd.DataFrame(
            [{"n_lakes_compared": 0, "median_pearson_r": np.nan, "median_rmse_km2": np.nan,
              "classification_agreement_percent": np.nan}]
        )

    return pd.DataFrame(
        [
            {
                "n_lakes_compared": int(len(consistency_df)),
                "overlap_start": int(consistency_df["overlap_start"].min()),
                "overlap_end": int(consistency_df["overlap_end"].max()),
                "median_pearson_r": float(consistency_df["pearson_r"].median(skipna=True)),
                "median_rmse_km2": float(consistency_df["rmse_km2"].median(skipna=True)),
                "classification_agreement_percent": float(
                    consistency_df["classification_agreement"].mean() * 100.0
                ),
            }
        ]
    )


def main():
    config = read_config("config.yaml")
    paths = config["paths"]
    analysis = config["analysis"]

    ensure_dir(paths["processed_dir"])
    ensure_dir(paths["output_dir"])

    print("[1/3] Loading primary and reference lake-area tables...")
    primary = pd.read_csv(paths["lake_area_csv"])
    reference_path = paths.get("glad_lake_area_csv")
    if not reference_path:
        print("  No GLAD reference CSV configured; skipping consistency diagnostics.")
        return 0
    reference = pd.read_csv(reference_path)

    print("[2/3] Computing lake-level overlap diagnostics...")
    consistency = compute_product_consistency(
        primary,
        reference,
        start_year=analysis["start_year"],
        end_year=analysis["end_year"],
        min_lake_area_km2=analysis["min_lake_area_km2"],
        delta_threshold_km2=analysis["delta_area_threshold_km2"],
        rate_threshold_percent=analysis["expansion_rate_threshold_percent"],
    )
    summary = summarize_consistency(consistency)

    print("[3/3] Saving consistency diagnostics...")
    safe_to_file(consistency, f"{paths['processed_dir']}/water_product_consistency.csv")
    safe_to_file(summary, f"{paths['output_dir']}/water_product_consistency_summary.csv")

    print("\nDone — 07_water_product_consistency.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
