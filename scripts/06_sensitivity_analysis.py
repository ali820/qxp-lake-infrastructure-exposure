"""
06_sensitivity_analysis.py
Test the sensitivity of LIEI rankings to weight variations.

Approach: vary each LIEI component weight by multipliers of 0.5, 0.75,
1.0, 1.25, and 1.5, renormalise weights to maintain sum = 1.0, and
exclude the all-baseline configuration.
For each weight configuration, re-compute LIEI and record:
  - Spearman rank correlation with baseline rankings
  - Percentage of lakes changing exposure category
  - Top-30 overlap with baseline

Output:
  data/outputs/sensitivity/sensitivity_weights.csv
  data/outputs/sensitivity/figures/sensitivity_correlation_heatmap.png
"""

import sys
import os
import itertools
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from utils import read_config, ensure_dir, minmax_normalize


def classify_quartiles(series):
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


def compute_liei(gdf, w):
    """Compute LIEI with given weights dict w."""
    return (
        w["area_expansion"] * gdf["A_norm"]
        + w["expansion_rate"] * gdf["R_norm"]
        + w["distance_to_transport"] * gdf["D_norm"]
        + w["transport_length"] * gdf["L_norm"]
    )


def spearman_stability(baseline_ranks, new_ranks):
    """Spearman correlation between two rank series."""
    return baseline_ranks.corr(new_ranks, method="spearman")


def category_change_rate(baseline_cats, new_cats):
    """Fraction of lakes that changed categories."""
    return (baseline_cats != new_cats).sum() / len(baseline_cats)


def top_n_overlap(baseline_ids, new_ids, n=30):
    """Jaccard-like overlap: fraction of top-N lakes shared."""
    return len(set(baseline_ids).intersection(set(new_ids))) / n


def generate_weight_variants(base_weights, keys, n_steps=21):
    """
    Generate full-factorial multiplier variants and renormalised weights.

    Each component is multiplied by one of five factors (0.5, 0.75, 1.0,
    1.25, 1.5), then all weights are divided by their sum. The all-1.0
    baseline multiplier combination is omitted, yielding 5^4 - 1 = 624
    variants for the four-component LIEI.
    """
    del n_steps
    multipliers = [0.5, 0.75, 1.0, 1.25, 1.5]
    mult_cols = {
        "area_expansion": "A_mult",
        "expansion_rate": "R_mult",
        "distance_to_transport": "D_mult",
        "transport_length": "L_mult",
    }
    variants = []
    for combo in itertools.product(multipliers, repeat=len(keys)):
        if all(mult == 1.0 for mult in combo):
            continue
        scaled = {key: base_weights[key] * mult for key, mult in zip(keys, combo)}
        total = sum(scaled.values())
        w = {key: scaled[key] / total for key in keys}
        for key, mult in zip(keys, combo):
            w[mult_cols[key]] = mult
        variants.append(w)
    return variants


def main():
    config = read_config("config.yaml")
    paths = config["paths"]
    w_base = config["exposure_index"]["weights_without_contraction"]

    out_dir = os.path.join(paths["output_dir"], "sensitivity")
    fig_dir = os.path.join(out_dir, "figures")
    ensure_dir(out_dir)
    ensure_dir(fig_dir)

    component_keys = ["area_expansion", "expansion_rate",
                      "distance_to_transport", "transport_length"]

    # ----------------------------------------------------------
    # 1. Load exposure data
    # ----------------------------------------------------------
    print("[1/3] Loading LIEI data...")
    gdf = gpd.read_file(
        f"{paths['output_dir']}/qxp_lake_infrastructure_exposure.gpkg",
        layer="lake_exposure"
    )
    print(f"  Lakes: {len(gdf)}")

    # Component columns should already be in the GeoDataFrame
    for col in ["A_norm", "R_norm", "D_norm", "L_norm"]:
        if col not in gdf.columns:
            print(f"  ERROR: column {col} not found; re-run 04_exposure_index.py first")
            return 1

    # Ensure baseline LIEI is per the base weights (recompute to be safe)
    gdf["baseline_LIEI"] = compute_liei(gdf, w_base)
    gdf["baseline_category"] = classify_quartiles(gdf["baseline_LIEI"])
    baseline_ranks = gdf["baseline_LIEI"].rank(ascending=False)
    baseline_cats = gdf["baseline_category"]
    baseline_top30 = set(gdf.nlargest(30, "baseline_LIEI")["Hylak_id"])

    # ----------------------------------------------------------
    # 2. Generate weight variants and compute LIEI
    # ----------------------------------------------------------
    print("[2/3] Testing weight variants...")
    variants = generate_weight_variants(w_base, component_keys)
    print(f"  Weight variants to test: {len(variants)}")

    results = []
    for variant in variants:
        w = {key: variant[key] for key in component_keys}
        liei = compute_liei(gdf, w)
        ranks = liei.rank(ascending=False)
        cats = classify_quartiles(liei)
        top30 = set(gdf.loc[liei.nlargest(30).index, "Hylak_id"])

        rho = spearman_stability(baseline_ranks, ranks)
        cat_change = category_change_rate(baseline_cats, cats)
        top30_overlap = top_n_overlap(baseline_top30, top30, n=30)

        results.append({
            "A_mult": variant["A_mult"],
            "R_mult": variant["R_mult"],
            "D_mult": variant["D_mult"],
            "L_mult": variant["L_mult"],
            "rho": rho,
            "top30_overlap": top30_overlap,
            "cat_change_pct": cat_change * 100.0,
        })

    sens_df = pd.DataFrame(results)
    sens_df.to_csv(os.path.join(out_dir, "sensitivity_weights.csv"), index=False)
    print(f"\n  Summary:")
    print(f"    Spearman rho range: [{sens_df['rho'].min():.4f}, "
          f"{sens_df['rho'].max():.4f}]")
    print(f"    Category change percentage range: [{sens_df['cat_change_pct'].min():.2f}, "
          f"{sens_df['cat_change_pct'].max():.2f}]")
    print(f"    Top-30 overlap range: [{sens_df['top30_overlap'].min():.2f}, "
          f"{sens_df['top30_overlap'].max():.2f}]")

    # ----------------------------------------------------------
    # 3. Generate sensitivity figure
    # ----------------------------------------------------------
    print("[3/3] Generating sensitivity figure...")

    fig, axes = plt.subplots(1, 3, figsize=(16, 5))

    # Panel A: Spearman rho by weight deviation
    ax = axes[0]
    mult_cols = {
        "area_expansion": "A_mult",
        "expansion_rate": "R_mult",
        "distance_to_transport": "D_mult",
        "transport_length": "L_mult",
    }
    for key in component_keys:
        mult_col = mult_cols[key]
        subset = sens_df[[mult_col, "rho"]].copy()
        subset["deviation"] = (subset[mult_col] - 1.0) * 100
        subset = subset.sort_values("deviation")
        ax.plot(subset["deviation"], subset["rho"],
                marker=".", label=key.replace("_", " "), alpha=0.7, linewidth=1.5)
    ax.axvline(0, color="grey", linestyle="--", linewidth=0.8)
    ax.set_xlabel("Weight deviation from baseline (%)")
    ax.set_ylabel("Spearman ρ with baseline ranks")
    ax.set_title("A — Rank stability")
    ax.legend(fontsize=7)
    ax.set_ylim(0.8, 1.01)
    ax.grid(True, alpha=0.3)

    # Panel B: Category change rate by weight deviation
    ax = axes[1]
    for key in component_keys:
        mult_col = mult_cols[key]
        subset = sens_df[[mult_col, "cat_change_pct"]].copy()
        subset["deviation"] = (subset[mult_col] - 1.0) * 100
        subset = subset.sort_values("deviation")
        ax.plot(subset["deviation"], subset["cat_change_pct"],
                marker=".", label=key.replace("_", " "), alpha=0.7, linewidth=1.5)
    ax.axvline(0, color="grey", linestyle="--", linewidth=0.8)
    ax.set_xlabel("Weight deviation from baseline (%)")
    ax.set_ylabel("Category change (%)")
    ax.set_title("B — Category stability")
    ax.legend(fontsize=7)
    ax.grid(True, alpha=0.3)

    # Panel C: Top-30 overlap
    ax = axes[2]
    for key in component_keys:
        mult_col = mult_cols[key]
        subset = sens_df[[mult_col, "top30_overlap"]].copy()
        subset["deviation"] = (subset[mult_col] - 1.0) * 100
        subset = subset.sort_values("deviation")
        ax.plot(subset["deviation"], subset["top30_overlap"],
                marker=".", label=key.replace("_", " "), alpha=0.7, linewidth=1.5)
    ax.axvline(0, color="grey", linestyle="--", linewidth=0.8)
    ax.set_xlabel("Weight deviation from baseline (%)")
    ax.set_ylabel("Top-30 overlap fraction")
    ax.set_title("C — Top-30 stability")
    ax.legend(fontsize=7)
    ax.set_ylim(0.0, 1.01)
    ax.grid(True, alpha=0.3)

    fig.suptitle("LIEI sensitivity to full-factorial weight multipliers", fontsize=13)
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "sensitivity_correlation_heatmap.png"))
    plt.close(fig)

    print(f"\nSensitivity results saved to: {out_dir}")
    print("Done — 06_sensitivity_analysis.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
