"""
05_figures.py
Generate comprehensive publication-quality figures for the QXP
lake-infrastructure exposure analysis.

Output: 12 main-text figures + 1 supplementary saved to data/outputs/figures/
"""

import sys
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import matplotlib.patches as mpatches
from matplotlib.lines import Line2D
import geopandas as gpd
import pandas as pd
import numpy as np
from scipy import stats
from utils import read_config, ensure_dir

CAT_COLORS = {
    "Low": "#2c7bb6",
    "Moderate": "#abd9e9",
    "High": "#fdae61",
    "Very high": "#d7191c",
}
CAT_ORDER = ["Low", "Moderate", "High", "Very high"]
COLOR_EXPANDING = "#d7191c"
COLOR_DECREASING = "#2c7bb6"
COLOR_BELOW = "#fdae61"

TARGET_DPI = 300
MIN_ANNUAL_NONZERO_PCT = 95.0


def lake_label(row):
    """Return 'Name (Hylak XXXX)' if named, else 'Lake XXXX'."""
    name = row.get("Lake_name", None)
    hid = int(row["Hylak_id"])
    if pd.notna(name) and str(name).strip() not in ("", " "):
        return f"{name} (Hylak {hid})"
    return f"Lake {hid}"


def set_style():
    plt.rcParams.update({
        "font.size": 9,
        "axes.titlesize": 11,
        "axes.labelsize": 10,
        "figure.dpi": 150,
        "savefig.dpi": TARGET_DPI,
        "savefig.bbox": "tight",
        "legend.fontsize": 8,
    })


def make_metric_buffers_for_display(lake_geom, buffer_distances_km, source_crs, display_crs="EPSG:4326"):
    """Create distance buffers in a metric CRS, then reproject for display."""
    buffers = [lake_geom.buffer(distance_km * 1000) for distance_km in buffer_distances_km]
    return gpd.GeoSeries(buffers, crs=source_crs).to_crs(display_crs)


def build_assessed_annual_totals(
    area_csv,
    assessed_ids,
    start_year=1999,
    end_year=2023,
    min_nonzero_pct=MIN_ANNUAL_NONZERO_PCT,
):
    """Aggregate annual area for assessed lakes and mask low-coverage years."""
    assessed_ids = set(assessed_ids)
    df = area_csv[
        area_csv["Hylak_id"].isin(assessed_ids)
        & area_csv["year"].between(start_year, end_year)
    ].copy()

    annual = df.groupby("year").agg(
        total_water_area_km2=("water_area_km2", "sum"),
        n_lakes=("water_area_km2", "size"),
        nonzero_lakes=("water_area_km2", lambda s: int((s > 0).sum())),
    )
    annual["nonzero_pct"] = annual["nonzero_lakes"] / annual["n_lakes"] * 100.0
    annual["valid"] = annual["nonzero_pct"] >= min_nonzero_pct
    annual.loc[~annual["valid"], "total_water_area_km2"] = np.nan
    return annual


def mask_low_coverage_years(
    area_csv,
    assessed_ids,
    start_year=1999,
    end_year=2023,
    min_nonzero_pct=MIN_ANNUAL_NONZERO_PCT,
):
    """Return area records with water area masked for low-coverage years."""
    annual = build_assessed_annual_totals(
        area_csv, assessed_ids, start_year, end_year, min_nonzero_pct
    )
    valid_years = annual.index[annual["valid"]]
    assessed_ids = set(assessed_ids)
    df = area_csv[
        area_csv["Hylak_id"].isin(assessed_ids)
        & area_csv["year"].between(start_year, end_year)
    ].copy()
    df.loc[~df["year"].isin(valid_years), "water_area_km2"] = np.nan
    return df, annual


def fig01_study_area(lakes_all, transport_qxp, qxp_boundary, out_dir):
    """Study area overview: QXP boundary, all lakes, transport network."""
    lakes_vis = lakes_all.to_crs("EPSG:4326")
    transport_vis = transport_qxp.to_crs("EPSG:4326")
    qxp_vis = qxp_boundary.to_crs("EPSG:4326")

    fig, ax = plt.subplots(figsize=(10, 12))
    ax.set_facecolor("#f0f0f0")

    # QXP boundary
    qxp_vis.boundary.plot(ax=ax, color="black", linewidth=0.8)

    # All lakes (small, light)
    lakes_vis.plot(ax=ax, color="#a6cee3", edgecolor="none", alpha=0.5, markersize=0.1)

    # Transport
    transport_vis.plot(ax=ax, color="#555555", linewidth=0.3, alpha=0.7)

    ax.set_xlim(qxp_vis.total_bounds[0] - 1, qxp_vis.total_bounds[2] + 1)
    ax.set_ylim(qxp_vis.total_bounds[1] - 1, qxp_vis.total_bounds[3] + 1)
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title("Study area: Qinghai–Xizang Plateau")

    # Legend
    handles = [
        mpatches.Patch(color="#a6cee3", alpha=0.5, label=f"HydroLAKES lakes (n = {len(lakes_all):,})"),
        Line2D([0], [0], color="#555555", linewidth=0.5, label="Roads & railways"),
        Line2D([0], [0], color="black", linewidth=0.8, label="QXP boundary"),
    ]
    ax.legend(handles=handles, loc="lower left", fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig01_study_area.png"))
    plt.close(fig)
    print("  fig01: study area overview")


def fig02_total_area_timeseries(
    area_csv,
    stats_df,
    out_dir,
    start_year=1999,
    end_year=2023,
    min_nonzero_pct=MIN_ANNUAL_NONZERO_PCT,
):
    """Total QXP lake water area for all assessed lakes."""
    annual_total = build_assessed_annual_totals(
        area_csv, stats_df["Hylak_id"], start_year, end_year, min_nonzero_pct
    )
    valid = annual_total[annual_total["valid"]]
    invalid_years = annual_total.index[~annual_total["valid"]].tolist()

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(annual_total.index, annual_total["total_water_area_km2"], color=COLOR_EXPANDING,
            marker="o", markersize=3, linewidth=1.2)
    ax.set_xlabel("Year")
    ax.set_ylabel("Total water area (km²)")
    ax.set_title(f"Total lake water area across assessed lakes ({start_year}–{end_year})")

    # Trend line with 95% confidence band, excluding low-coverage years
    x = valid.index.values.astype(float)
    y = valid["total_water_area_km2"].values
    slope, intercept, r, _, _ = stats.linregress(x, y)
    y_pred = slope * x + intercept
    n = len(x)
    x_mean = x.mean()
    s_err = np.sqrt(np.sum((y - y_pred) ** 2) / (n - 2))
    x_smooth = np.linspace(x.min(), x.max(), 200)
    ci = s_err * stats.t.ppf(0.975, n - 2) * np.sqrt(1 / n + (x_smooth - x_mean) ** 2 / np.sum((x - x_mean) ** 2))
    y_smooth = slope * x_smooth + intercept
    ax.fill_between(x_smooth, y_smooth - ci, y_smooth + ci, color="grey", alpha=0.15, label="95% CI")
    ax.plot(x_smooth, y_smooth, "--", color="grey", linewidth=1,
            label=f"Trend = {slope:.0f} km² yr⁻¹ (r = {r:.3f})")
    if invalid_years:
        ax.text(
            0.02, 0.05,
            f"Masked low-coverage years (<{min_nonzero_pct:.0f}% non-zero lakes): "
            + ", ".join(str(y) for y in invalid_years),
            transform=ax.transAxes,
            fontsize=7,
            color="#555555",
            va="bottom",
            ha="left",
            bbox=dict(boxstyle="round,pad=0.25", facecolor="white", alpha=0.85, edgecolor="none"),
        )
    ax.legend(fontsize=8)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:,.0f}"))
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig02_total_area_timeseries.png"))
    plt.close(fig)
    print("  fig02: total area time series")


def fig03_top_lake_trajectories(
    area_csv,
    top_ids,
    liei_df,
    stats_df,
    out_dir,
    start_year=1999,
    end_year=2023,
    min_nonzero_pct=MIN_ANNUAL_NONZERO_PCT,
):
    """Annual area trajectories for top 8 expanding lakes."""
    df, annual = mask_low_coverage_years(
        area_csv, stats_df["Hylak_id"], start_year, end_year, min_nonzero_pct
    )
    invalid_years = annual.index[~annual["valid"]].tolist()
    name_map = {r["Hylak_id"]: lake_label(r) for _, r in liei_df.iterrows()}

    fig, axes = plt.subplots(2, 4, figsize=(14, 7))
    axes = axes.flatten()

    for i, hid in enumerate(top_ids[:8]):
        ax = axes[i]
        lake_data = df[df["Hylak_id"] == hid]
        label = name_map.get(hid, f"Lake {int(hid)}")
        if len(lake_data) > 0:
            ax.plot(lake_data["year"], lake_data["water_area_km2"],
                    color=COLOR_EXPANDING, linewidth=1, marker="o", markersize=2.2)
        ax.set_title(label, fontsize=9)
        ax.tick_params(labelsize=7)
        if i >= 4:
            ax.set_xlabel("Year", fontsize=8)
        if i % 4 == 0:
            ax.set_ylabel("Area (km²)", fontsize=8)

    subtitle = "Annual water area trajectories — top 8 expanding lakes"
    if invalid_years:
        fig.text(
            0.5,
            0.94,
            f"Low-coverage years masked: {', '.join(str(y) for y in invalid_years)}",
            ha="center",
            va="center",
            fontsize=8,
            color="#555555",
        )
    fig.suptitle(subtitle, fontsize=12, y=0.985)
    fig.tight_layout(rect=[0, 0, 1, 0.92])
    fig.savefig(os.path.join(out_dir, "fig03_top_lake_trajectories.png"))
    plt.close(fig)
    print("  fig03: top 8 lake trajectories")


def fig04_start_vs_end_scatter(stats_df, liei_df, out_dir, start_year=1999, end_year=2023):
    """A_start vs A_end scatter for all assessed lakes."""
    merged = stats_df.merge(
        liei_df[["Hylak_id", "LIEI_category"]], on="Hylak_id", how="left"
    )
    merged["category_plot"] = "Below threshold"
    merged.loc[merged["is_expanding"], "category_plot"] = "Expanding"
    merged.loc[merged["delta_A_km2"] < 0, "category_plot"] = "Decreasing"

    fig, ax = plt.subplots(figsize=(7, 7))
    colors = {"Expanding": COLOR_EXPANDING, "Decreasing": COLOR_DECREASING,
              "Below threshold": COLOR_BELOW}

    for cat, col in colors.items():
        subset = merged[merged["category_plot"] == cat]
        ax.scatter(subset["A_start_km2"], subset["A_end_km2"],
                   c=col, label=f"{cat} ({len(subset)})", alpha=0.6, s=8, edgecolors="none")

    # 1:1 line
    max_val = max(merged["A_start_km2"].max(), merged["A_end_km2"].max())
    ax.plot([1, max_val], [1, max_val], "--", color="grey", linewidth=0.8, label="1:1 line")
    ax.set_xscale("log")
    ax.set_yscale("symlog", linthresh=1)
    ax.set_xlim(0.8, max_val * 1.2)
    ax.set_ylim(-0.1, max_val * 1.2)
    ax.set_xlabel("Start-period area A_start (km²)")
    ax.set_ylabel("End-period area A_end (km²)")
    ax.set_title(f"Lake area change: start vs. end of period ({start_year}–{end_year})\nlog-scaled axes")
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(True, which="both", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig04_start_vs_end.png"))
    plt.close(fig)
    print("  fig04: A_start vs A_end scatter")


def fig05_delta_vs_rate(liei_df, out_dir):
    """Scatter: ΔA vs expansion rate for expanding lakes, colored by LIEI."""
    fig, ax = plt.subplots(figsize=(8, 5))
    top5 = liei_df.nlargest(5, "LIEI")

    for cat in CAT_ORDER:
        subset = liei_df[liei_df["LIEI_category"] == cat]
        ax.scatter(subset["delta_A_km2"], subset["expansion_rate_percent"],
                   c=CAT_COLORS[cat], label=f"{cat} ({len(subset)})",
                   alpha=0.7, s=15, edgecolors="white", linewidth=0.3)

    # Label top 5
    for _, r in top5.iterrows():
        ax.annotate(lake_label(r),
                    (r["delta_A_km2"], r["expansion_rate_percent"]),
                    fontsize=7, xytext=(5, 5), textcoords="offset points",
                    arrowprops=dict(arrowstyle="->", color="grey", lw=0.5), color="black")

    ax.set_xlabel("Absolute area expansion ΔA (km²)")
    ax.set_ylabel("Expansion rate (%)")
    ax.set_title("Expanding lakes: absolute vs. relative expansion")
    ax.legend(fontsize=8, loc="upper right")
    ax.set_xscale("log")
    ax.set_yscale("log")
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig05_delta_vs_rate.png"))
    plt.close(fig)
    print("  fig05: ΔA vs expansion rate scatter")


def fig06_lake_change_breakdown(stats_df, out_dir):
    """Breakdown of assessed lakes into change categories."""
    n_expanding = stats_df["is_expanding"].sum()
    n_decreasing = (stats_df["delta_A_km2"] < 0).sum()
    n_zero = (stats_df["delta_A_km2"] == 0).sum()
    n_below = len(stats_df) - n_expanding - n_decreasing - n_zero

    categories = ["Expanding", "Below threshold\n(positive growth)", "Decreasing", "No change"]
    counts = [n_expanding, n_below, n_decreasing, n_zero]
    pcts = [c / len(stats_df) * 100 for c in counts]
    cols = [COLOR_EXPANDING, COLOR_BELOW, COLOR_DECREASING, "#aaaaaa"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    # Bar
    bars = ax1.bar(categories, counts, color=cols, edgecolor="white")
    ax1.set_ylabel("Number of lakes")
    ax1.set_title(f"Lake area change classification (n = {len(stats_df):,})")
    for bar, val, pct in zip(bars, counts, pcts):
        ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 5,
                 f"{val}\n({pct:.1f}%)", ha="center", va="bottom", fontsize=8)

    # Pie
    wedges, texts, autotexts = ax2.pie(
        counts, labels=categories, colors=cols, autopct="%1.1f%%",
        startangle=90, explode=(0.05, 0, 0, 0)
    )
    for at in autotexts:
        at.set_fontsize(8)
    ax2.set_title("Proportion of assessed lakes")

    fig.suptitle(f"Classification of {len(stats_df):,} assessed lakes (≥ 1.0 km²)", fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig06_lake_change_breakdown.png"))
    plt.close(fig)
    print("  fig06: lake change breakdown")


def fig07_histogram_delta_area(liei_df, out_dir):
    """Histogram of ΔA for expanding lakes."""
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(liei_df["delta_A_km2"], bins=35, color=COLOR_EXPANDING,
            edgecolor="white", alpha=0.85)
    ax.set_xlabel("Lake area expansion ΔA (km²)")
    ax.set_ylabel("Number of lakes")
    ax.set_title(f"Distribution of long-term lake area expansion (n = {len(liei_df):,})")
    # Stats text
    da = liei_df["delta_A_km2"]
    ax.text(0.95, 0.95, f"mean = {da.mean():.1f}\nmedian = {da.median():.1f}\nmax = {da.max():.0f}",
            transform=ax.transAxes, va="top", ha="right", fontsize=8,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8))
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig07_hist_delta_area.png"))
    plt.close(fig)
    print("  fig07: histogram of ΔA")


def fig08_histogram_distance(liei_df, out_dir):
    """Histogram of nearest distance to transport."""
    buffer_km = [1, 3, 5, 10]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(liei_df["dist_to_transport_km"], bins=35, color="#377eb8",
            edgecolor="white", alpha=0.85)
    label_y = [0.95, 0.85, 0.75, 0.65]
    for d, y_pos in zip(buffer_km, label_y):
        ax.axvline(d, color="grey", linestyle="--", linewidth=0.7)
        ax.text(d + 0.7, ax.get_ylim()[1] * y_pos, f"{d} km", fontsize=7,
                rotation=90, va="top", ha="left", color="grey")
    ax.set_xlabel("Nearest distance to transport (km)")
    ax.set_ylabel("Number of lakes")
    ax.set_title(f"Distance from expanding lakes to present-day transport (n = {len(liei_df):,})")
    d = liei_df["dist_to_transport_km"]
    ax.text(0.95, 0.95, f"mean = {d.mean():.1f}\nmedian = {d.median():.1f}\nmin = {d.min():.1f}",
            transform=ax.transAxes, va="top", ha="right", fontsize=8,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.8))
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig08_hist_distance.png"))
    plt.close(fig)
    print("  fig08: histogram of distance to transport")


def fig09_proximity_curves(liei_df, out_dir):
    """Cumulative distribution of distance + buffer transport lengths."""
    d = liei_df["dist_to_transport_km"].sort_values()
    cum_frac = np.arange(1, len(d) + 1) / len(d)

    buffer_cols = ["transport_len_1km", "transport_len_3km",
                   "transport_len_5km", "transport_len_10km"]
    buffer_labels = ["1 km", "3 km", "5 km", "10 km"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    # Cumulative distance curve
    ax1.plot(d.values, cum_frac, color="#377eb8", linewidth=1.5)
    ax1.set_xlabel("Nearest distance to transport (km)")
    ax1.set_ylabel("Cumulative fraction of expanding lakes")
    ax1.set_title("Cumulative distribution of lake-to-transport distance")
    for b in [1, 3, 5, 10, 20]:
        frac = (d <= b).sum() / len(d)
        ax1.axvline(b, color="grey", linestyle="--", linewidth=0.5, alpha=0.5)
        ax1.text(b, frac, f"  {frac:.0%}", fontsize=7, color="grey")
    ax1.grid(True, alpha=0.3)

    # Buffer transport lengths
    data_for_box = [liei_df[col].values for col in buffer_cols]
    bp = ax2.boxplot(data_for_box, tick_labels=buffer_labels, patch_artist=True,
                     showfliers=True, flierprops=dict(marker=".", markersize=2))
    for patch, col in zip(bp["boxes"], ["#a6cee3", "#1f78b4", "#b2df8a", "#33a02c"]):
        patch.set_facecolor(col)
        patch.set_alpha(0.6)
    ax2.set_xlabel("Buffer distance")
    ax2.set_ylabel("Transport length within buffer (km)")
    ax2.set_title("Transport length within concentric buffer zones")

    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig09_proximity_curves.png"))
    plt.close(fig)
    print("  fig09: proximity curves (cumulative distance + buffer boxplots)")


def fig10_liei_bar(liei_df, out_dir):
    """Bar chart of LIEI categories."""
    counts = liei_df["LIEI_category"].value_counts().reindex(CAT_ORDER, fill_value=0)
    colors = [CAT_COLORS[c] for c in CAT_ORDER]

    fig, ax = plt.subplots(figsize=(6, 4))
    bars = ax.bar(CAT_ORDER, counts.values, color=colors, edgecolor="white")
    ax.set_xlabel("LIEI category")
    ax.set_ylabel("Number of lakes")
    ax.set_title("Lake–Infrastructure Exposure Index (LIEI) categories")
    for bar, val in zip(bars, counts.values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                str(val), ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig10_liei_bar.png"))
    plt.close(fig)
    print("  fig10: LIEI bar chart")


def fig11_spatial_map(liei_df, transport_qxp, qxp_boundary, out_dir, start_year=1999, end_year=2023):
    """Spatial map: expanding lakes coloured by LIEI category."""
    lakes_vis = liei_df.to_crs("EPSG:4326")
    transport_vis = transport_qxp.to_crs("EPSG:4326")
    qxp_vis = qxp_boundary.to_crs("EPSG:4326")

    fig, ax = plt.subplots(figsize=(14, 10))
    ax.set_facecolor("#f5f5f5")

    transport_vis.plot(ax=ax, color="#888888", linewidth=0.25, alpha=0.5)
    qxp_vis.boundary.plot(ax=ax, color="#333333", linewidth=0.8)

    legend_handles = []
    for cat in CAT_ORDER:
        subset = lakes_vis[lakes_vis["LIEI_category"] == cat]
        if len(subset) > 0:
            subset.plot(ax=ax, color=CAT_COLORS[cat], alpha=0.55, edgecolor="none")
            points = liei_df[liei_df["LIEI_category"] == cat].copy()
            points["geometry"] = points.geometry.centroid
            points = points.to_crs("EPSG:4326")
            points.plot(
                ax=ax,
                color=CAT_COLORS[cat],
                markersize=np.where(points["LIEI_category"] == "Very high", 32, 22),
                alpha=0.9,
                edgecolors="white",
                linewidth=0.4,
            )
            legend_handles.append(
                Line2D([0], [0], marker="o", color="none",
                       markerfacecolor=CAT_COLORS[cat], markeredgecolor="white",
                       markeredgewidth=0.2, markersize=8,
                       label=f"{cat} ({len(subset)})")
            )

    ax.set_title(
        f"Present-day transport exposure to {start_year}–{end_year} lake expansion\n"
        "Qinghai–Xizang Plateau"
    )
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_xlim(qxp_vis.total_bounds[0] - 1, qxp_vis.total_bounds[2] + 1)
    ax.set_ylim(qxp_vis.total_bounds[1] - 1, qxp_vis.total_bounds[3] + 1)
    ax.legend(handles=legend_handles, loc="lower right", fontsize=9, title="LIEI Category",
              title_fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig11_liei_spatial_map.png"))
    plt.close(fig)
    print("  fig11: LIEI spatial map")


def fig12_top5_buffer_maps(liei_df, transport_qxp, out_dir, target_crs="EPSG:6933"):
    """Zoomed-in buffer maps for top 5 high-exposure lakes."""
    top5 = liei_df.nlargest(5, "LIEI")
    buffer_distances = [1, 3, 5, 10]
    buffer_colors = ["#fed976", "#feb24c", "#fd8d3c", "#e31a1c"]
    buffer_alphas = [0.3, 0.25, 0.2, 0.15]

    transport_epsg = transport_qxp.to_crs(target_crs)

    fig, axes = plt.subplots(2, 3, figsize=(16, 10))
    axes = axes.flatten()

    for i, (_, lake) in enumerate(top5.iterrows()):
        ax = axes[i]
        lake_geom = lake.geometry
        lake_centroid = lake_geom.centroid
        buffer_radius = 15_000  # 15 km view

        # Clip transport to view
        view_box = lake_centroid.buffer(buffer_radius)
        transport_local = transport_epsg[transport_epsg.intersects(view_box)].copy()

        # Reproject to WGS84 for display
        transport_local = transport_local.to_crs("EPSG:4326")
        lake_geom_wgs = gpd.GeoSeries([lake_geom], crs=target_crs).to_crs("EPSG:4326").iloc[0]
        centroid_wgs = gpd.GeoSeries([lake_centroid], crs=target_crs).to_crs("EPSG:4326").iloc[0]

        # Plot metric buffers, drawing larger buffers first so inner rings remain visible.
        buffers_wgs = make_metric_buffers_for_display(
            lake_geom, buffer_distances, source_crs=target_crs, display_crs="EPSG:4326"
        )
        for bd, bc, ba, buf_geom in reversed(
            list(zip(buffer_distances, buffer_colors, buffer_alphas, buffers_wgs))
        ):
            gpd.GeoSeries([buf_geom], crs="EPSG:4326").plot(
                ax=ax, color=bc, alpha=ba, edgecolor="none"
            )

        # Lake polygon
        gpd.GeoSeries([lake_geom_wgs], crs="EPSG:4326").plot(
            ax=ax, color="#1f78b4", alpha=0.6, edgecolor="#1f78b4", linewidth=0.8)

        # Transport
        if len(transport_local) > 0:
            transport_local.plot(ax=ax, color="#333333", linewidth=0.6)

        # Center view
        ax.set_xlim(centroid_wgs.x - 0.15, centroid_wgs.x + 0.15)
        ax.set_ylim(centroid_wgs.y - 0.12, centroid_wgs.y + 0.12)

        dist = lake["dist_to_transport_km"]
        buf_len = lake["transport_len_5km"]
        delta = lake["delta_A_km2"]
        rate = lake["expansion_rate_percent"]
        ax.set_title(
            f"{lake_label(lake)}  |  LIEI = {lake['LIEI']:.3f}\n"
            f"ΔA = {delta:.0f} km²  |  rate = {rate:.0f}%  |  "
            f"dist = {dist:.1f} km  |  len_5km = {buf_len:.1f} km",
            fontsize=8
        )
        ax.set_xticks([])
        ax.set_yticks([])

    # Legend in last (empty) subplot
    axes[5].axis("off")
    legend_elements = [
        mpatches.Patch(color=bc, alpha=ba, label=f"{bd} km buffer")
        for bd, bc, ba in zip(buffer_distances, buffer_colors, buffer_alphas)
    ]
    legend_elements += [
        mpatches.Patch(color="#1f78b4", alpha=0.6, label="Lake polygon"),
        Line2D([0], [0], color="#333333", linewidth=0.8, label="Transport"),
    ]
    axes[5].legend(handles=legend_elements, loc="center", fontsize=9,
                   title="Top-5 high-exposure lakes\nbuffer detail")

    fig.suptitle("Top-5 high-exposure lakes — proximity detail", fontsize=13, y=1.01)
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, "fig12_top5_buffer_maps.png"))
    plt.close(fig)
    print("  fig12: top-5 buffer maps")


def main():
    config = read_config("config.yaml")
    paths = config["paths"]
    target_crs = config["crs"]["target"]
    analysis = config["analysis"]
    start_year = analysis["start_year"]
    end_year = analysis["end_year"]
    min_nonzero_pct = analysis.get("min_annual_nonzero_pct", MIN_ANNUAL_NONZERO_PCT)

    out_dir = os.path.join(paths["output_dir"], "figures")
    ensure_dir(out_dir)
    set_style()

    # ----------------------------------------------------------
    # Load data
    # ----------------------------------------------------------
    print("Loading data...")

    lake_change_csv = pd.read_csv(f"{paths['processed_dir']}/lake_change_stats.csv")
    liei_csv = pd.read_csv(f"{paths['output_dir']}/qxp_lake_infrastructure_exposure.csv")
    area_csv = pd.read_csv(paths["lake_area_csv"])
    liei_gdf = gpd.read_file(
        f"{paths['output_dir']}/qxp_lake_infrastructure_exposure.gpkg", layer="lake_exposure"
    )

    transport_path = f"{paths['processed_dir']}/transport_qxp.gpkg"
    transport_gdf = gpd.read_file(transport_path, layer="transport")

    lakes_all = gpd.read_file(paths["hydrolakes"])
    qxp_boundary = gpd.read_file(paths["qxp_boundary"])

    top_ids = lake_change_csv.nlargest(8, "delta_A_km2")["Hylak_id"].tolist()

    print(f"  Assessed lakes: {len(lake_change_csv)}")
    print(f"  Expanding (LIEI): {len(liei_gdf)}")
    print(f"  Area records: {len(area_csv)}")
    print(f"  Transport segments: {len(transport_gdf)}")
    print()

    # ----------------------------------------------------------
    # Generate all figures
    # ----------------------------------------------------------
    print("Generating figures...")

    fig01_study_area(lakes_all, transport_gdf, qxp_boundary, out_dir)
    fig02_total_area_timeseries(area_csv, lake_change_csv, out_dir, start_year, end_year, min_nonzero_pct)
    fig03_top_lake_trajectories(
        area_csv, top_ids, liei_gdf, lake_change_csv, out_dir, start_year, end_year, min_nonzero_pct
    )
    fig04_start_vs_end_scatter(lake_change_csv, liei_csv, out_dir, start_year, end_year)
    fig05_delta_vs_rate(liei_gdf, out_dir)
    fig06_lake_change_breakdown(lake_change_csv, out_dir)
    fig07_histogram_delta_area(liei_gdf, out_dir)
    fig08_histogram_distance(liei_gdf, out_dir)
    fig09_proximity_curves(liei_gdf, out_dir)
    fig10_liei_bar(liei_gdf, out_dir)
    fig11_spatial_map(liei_gdf, transport_gdf, qxp_boundary, out_dir, start_year, end_year)
    fig12_top5_buffer_maps(liei_gdf, transport_gdf, out_dir, target_crs)

    print(f"\nAll 12 figures saved to: {out_dir}")
    print("Done — 05_figures.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
