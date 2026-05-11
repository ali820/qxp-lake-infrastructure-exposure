"""
Generate Landsat false-color composites for top-5 LIEI lakes
at 1992, 2005, and 2021, with road overlays.

Output: data/outputs/figures/figS2_landsat_detail.png
"""

import os
import sys
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.warp import transform_bounds
from rasterio.features import rasterize
from shapely.geometry import box
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
import planetary_computer

from utils import read_config, ensure_dir

# ---------------------------------------------------------------------------
# Band mapping: Landsat Collection 2 Level-2
# ---------------------------------------------------------------------------
# We read green, nir08, swir22 from Landsat Collection 2 Level-2
# RGB false-colour: R=SWIR2(swir22), G=NIR(nir08), B=Green(green) → water = dark blue/black

BANDS = {"green": "green", "nir": "nir08", "swir2": "swir22"}

SATELLITE_LABEL = {1992: "Landsat 5", 2005: "Landsat 5/7", 2021: "Landsat 8"}

def _satellite_label(year):
    """Return human-readable satellite label for a given year."""
    if year in SATELLITE_LABEL:
        return SATELLITE_LABEL[year]
    if year <= 2012:
        return f"Landsat 5 ({year})"
    else:
        return f"Landsat 8 ({year})"

# Planetary Computer STAC endpoint
STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1/search"

# Half-size of the square image window in EPSG:3857 metres
# 25 km each side → 50 × 50 km image; large enough to frame the biggest lake
# (Gozha ~34 km max extent) with ~30% margin
IMAGE_HALF_SIZE_M = 25000

# Target CRS for raster display (web mercator for nice false-colour)
RASTER_CRS = "EPSG:3857"


def _requests_session():
    s = requests.Session()
    retries = Retry(total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=retries))
    return s


def find_landsat_scenes(lon, lat, year, max_cloud=30, max_results=20):
    """Search Planetary Computer STAC for least-cloudy Landsat scenes.

    Uses adaptive bbox expansion: starts with a tight window (0.3 deg) to find
    scenes that actually cover the lake, then expands if needed.
    """
    dt = f"{year}-07-01/{year}-10-31"

    # Relax cloud threshold for early years when coverage was sparser
    if year <= 1995:
        max_cloud = 50

    for half_deg in (0.3, 0.6, 0.9):
        bbox = [lon - half_deg, lat - half_deg, lon + half_deg, lat + half_deg]
        payload = {
            "collections": ["landsat-c2-l2"],
            "datetime": dt,
            "bbox": bbox,
            "query": {"eo:cloud_cover": {"lt": max_cloud}},
            "limit": max_results,
            "sortby": [{"field": "eo:cloud_cover", "direction": "asc"}],
        }

        session = _requests_session()
        resp = session.post(STAC_URL, json=payload, timeout=30)
        resp.raise_for_status()
        items = resp.json().get("features", [])

        results = []
        for item in items:
            if item.get("assets", {}).get("swir22") is None:
                continue
            sat = item["properties"].get("platform", "")
            if year <= 2011 and sat not in ("landsat-5", "landsat-7"):
                continue
            if year >= 2013 and sat not in ("landsat-8", "landsat-9"):
                continue
            results.append(planetary_computer.sign(item))

        if len(results) >= 4:
            return results[:8]

    return results[:8]


def composite_from_items(items, bands, bounds_merc, resolution=30):
    """Read cloud-free Landsat pixels from STAC items, return median-composited bands."""
    h, w = _raster_shape(bounds_merc, resolution)
    stack = {b: np.zeros((len(items), h, w), dtype=np.float32) for b in bands.values()}
    mask_count = np.zeros((h, w), dtype=np.int16)
    band_keys = list(bands.values())
    read_items = 0

    for item in items:
        qa_url = item["assets"].get("qa_pixel", {}).get("href")
        band_urls = [item["assets"][bk]["href"] for bk in band_keys]
        try:
            arrays, valid, overlap_px = _read_one_scene(band_urls, qa_url, bounds_merc, resolution, h, w)
        except Exception:
            continue
        if arrays is None or valid is None:
            continue
        # Require at least 5% overlap and 5% valid pixels within the overlap area
        if overlap_px < 0.05 * h * w or valid.sum() < max(1000, 0.03 * overlap_px):
            continue
        for i, bk in enumerate(band_keys):
            stack[bk][read_items] = arrays[i]
        mask_count[valid] += 1
        read_items += 1

    if read_items == 0:
        return None

    result = {}
    for bk in band_keys:
        data = stack[bk][:read_items]
        median = np.ma.median(np.ma.array(data, mask=(data <= 0)), axis=0).filled(0)
        # Scale from 0-65535 (L2 uint16 with 0.0000275 scale) to 0-1
        median = median * 0.0000275 - 0.2  # reflectance
        median = np.clip(median, 0, 1)
        result[bk] = median

    return result


def _raster_shape(bounds_merc, resolution):
    """Return (height, width) for given bounds and resolution."""
    xmin, ymin, xmax, ymax = bounds_merc
    w = int(round((xmax - xmin) / resolution))
    h = int(round((ymax - ymin) / resolution))
    return h, w


def _read_one_scene(band_urls, qa_url, bounds_merc, resolution, h_full, w_full):
    """Read one Landsat scene for the requested bounds and warp to target grid.

    Returns (arrays, valid, overlap_pixels) where arrays and valid are
    full-frame (h_full, w_full) numpy arrays in the target CRS (EPSG:3857).
    """
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with rasterio.open(qa_url) as src_qa:
            # Transform EPSG:3857 target bounds to raster CRS
            bounds_raster = rasterio.warp.transform_bounds("EPSG:3857", src_qa.crs, *bounds_merc)
            # Get window in pixel coords
            win = rasterio.windows.from_bounds(*bounds_raster, transform=src_qa.transform)
            win = win.round_offsets().round_lengths()
            win_full = rasterio.windows.Window(0, 0, src_qa.width, src_qa.height)
            try:
                win_clipped = win.intersection(win_full)
            except rasterio.errors.WindowError:
                return None, None, 0
            if win_clipped.width <= 0 or win_clipped.height <= 0:
                return None, None, 0
            overlap_pixels = int(win_clipped.width * win_clipped.height)

            # Read QA band in native CRS
            qa_clip = src_qa.read(1, window=win_clipped)

    # Landsat C2 L2 QA_PIXEL: 0=Fill, 1=Dilated Cloud, 3=Cloud, 4=Shadow, 5=Snow
    # Snow/ice omitted — on the Tibetan Plateau bright bare ground is often
    # misclassified as snow, and snow/ice is a valid land-cover type for viz.
    fill = (qa_clip & 0b1) != 0
    dilated = ((qa_clip >> 1) & 1) != 0
    cloud = ((qa_clip >> 3) & 1) != 0
    shadow = ((qa_clip >> 4) & 1) != 0
    valid_clip = ~(fill | dilated | cloud | shadow)

    # Warp each band from native CRS to EPSG:3857 target grid
    from rasterio.warp import reproject
    target_transform = rasterio.transform.from_bounds(*bounds_merc, width=w_full, height=h_full)

    arrays_full = []
    for url in band_urls:
        with rasterio.open(url) as src:
            src_data = src.read(1, window=win_clipped).astype(np.float32)
        # Build source transform for the clipped window
        src_transform = rasterio.windows.transform(win_clipped, src.transform)
        dest = np.zeros((h_full, w_full), dtype=np.float32)
        reproject(
            source=src_data,
            destination=dest,
            src_transform=src_transform,
            src_crs=src.crs,
            dst_transform=target_transform,
            dst_crs="EPSG:3857",
            resampling=rasterio.enums.Resampling.bilinear,
        )
        arrays_full.append(dest)

    # Warp valid mask (nearest-neighbour to keep binary)
    valid_full = np.zeros((h_full, w_full), dtype=np.uint8)
    src_transform = rasterio.windows.transform(win_clipped, src_qa.transform)
    reproject(
        source=valid_clip.astype(np.uint8),
        destination=valid_full,
        src_transform=src_transform,
        src_crs=src_qa.crs,
        dst_transform=target_transform,
        dst_crs="EPSG:3857",
        resampling=rasterio.enums.Resampling.nearest,
    )

    return arrays_full, valid_full.astype(bool), overlap_pixels


def make_false_color_rgb(composite):
    """Create 3-band RGB from composite dict: R=SWIR2, G=NIR, B=Green."""
    r = composite["swir22"]
    g = composite["nir08"]
    b = composite["green"]
    # Percentile stretch (2-98%)
    def stretch(band):
        lo, hi = np.percentile(band[band > 0], [2, 98]) if (band > 0).any() else (0, 1)
        return np.clip((band - lo) / (hi - lo + 1e-8), 0, 1)

    rgb = np.stack([stretch(r), stretch(g), stretch(b)], axis=-1)
    return rgb


def get_lake_image_bounds(lake_geom_6933):
    """Compute Web Mercator bounds for a fixed-size window around lake centroid."""
    centroid = lake_geom_6933.centroid
    cx, cy = centroid.x, centroid.y
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:6933", "EPSG:3857", always_xy=True)
    cx_m, cy_m = t.transform(cx, cy)
    return (cx_m - IMAGE_HALF_SIZE_M, cy_m - IMAGE_HALF_SIZE_M,
            cx_m + IMAGE_HALF_SIZE_M, cy_m + IMAGE_HALF_SIZE_M)


def get_lake_lonlat(lake_geom_6933):
    """Get lon/lat of lake centroid."""
    centroid = lake_geom_6933.centroid
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:6933", "EPSG:4326", always_xy=True)
    return t.transform(centroid.x, centroid.y)


def rasterize_vector(gdf, bounds_merc, resolution=30):
    """Rasterize a GeoDataFrame to match raster grid."""
    h, w = _raster_shape(bounds_merc, resolution)
    transform = rasterio.transform.from_bounds(*bounds_merc, width=w, height=h)
    mask = rasterize(
        [(geom, 1) for geom in gdf.geometry],
        out_shape=(h, w),
        transform=transform,
        fill=0,
        dtype="uint8",
    )
    return mask


def render_one_lake(lake_row, transport_gdf, year, ax):
    """Render one Landsat false-colour panel for a lake-year combination."""
    lake_geom = lake_row.geometry
    lon, lat = get_lake_lonlat(lake_geom)
    bounds_merc = get_lake_image_bounds(lake_geom)

    # Find and composite Landsat scenes, with fallback to adjacent years
    composite = None
    actual_year = year
    fallback_years = [year] + [y for d in (1, -1, 2, -2) if (y := year + d) != year]
    for try_year in fallback_years:
        items = find_landsat_scenes(lon, lat, try_year)
        if not items:
            continue
        composite = composite_from_items(items, BANDS, bounds_merc)
        if composite is not None:
            actual_year = try_year
            break

    if composite is None:
        ax.text(0.5, 0.5, "No imagery", transform=ax.transAxes, ha="center", va="center")
        ax.set_title(f"{year}", fontsize=9)
        return

    rgb = make_false_color_rgb(composite)

    # Clip transport to image bounds (reproject transport to EPSG:3857 first)
    transport_merc = transport_gdf.to_crs("EPSG:3857")
    img_box = box(*bounds_merc)
    transport_clip = transport_merc[transport_merc.geometry.intersects(img_box)].copy()
    transport_clip = transport_clip.set_geometry(transport_clip.geometry.intersection(img_box))

    # Plot RGB — use aspect='auto' so the composite fills the subplot panel
    xmin, ymin, xmax, ymax = bounds_merc
    ax.imshow(rgb, extent=[xmin, xmax, ymin, ymax], interpolation="bilinear", aspect="auto")

    # Lake outline
    lake_merc = gpd.GeoSeries([lake_geom], crs="EPSG:6933").to_crs("EPSG:3857").iloc[0]
    if lake_merc.geom_type == "Polygon":
        ax.plot(*lake_merc.exterior.xy, color="#00ffff", linewidth=0.6, alpha=0.8)

    # Roads (already in EPSG:3857 after clipping)
    for geom in transport_clip.geometry:
        if geom is None or geom.is_empty:
            continue
        if geom.geom_type == "LineString":
            ax.plot(*geom.xy, color="yellow", linewidth=0.5, alpha=0.9)
        elif geom.geom_type == "MultiLineString":
            for line in geom.geoms:
                ax.plot(*line.xy, color="yellow", linewidth=0.5, alpha=0.9)

    # 5 km buffer (in lake panel only)
    lake_merc_series = gpd.GeoSeries([lake_geom], crs="EPSG:6933")
    buf_5km = lake_merc_series.to_crs("EPSG:6933").buffer(5000).to_crs("EPSG:3857").iloc[0]
    if buf_5km.geom_type == "Polygon":
        ax.plot(*buf_5km.exterior.xy, color="white", linewidth=1.2, linestyle="--", alpha=0.6)

    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_xticks([])
    ax.set_yticks([])
    if actual_year != year:
        title_str = f"{year} → {actual_year}  ({_satellite_label(actual_year)})"
    else:
        title_str = f"{year}  ({_satellite_label(year)})"
    ax.set_title(title_str, fontsize=9)


def main():
    config = read_config("config.yaml")
    paths = config["paths"]
    out_dir = os.path.join(paths["output_dir"], "figures")
    ensure_dir(out_dir)

    print("Loading data...")
    liei = pd.read_csv(os.path.join(paths["output_dir"], "qxp_lake_infrastructure_exposure.csv"))
    expanding = gpd.read_file(os.path.join(paths["processed_dir"], "expanding_lakes_qxp.gpkg"), layer="expanding_lakes")
    transport = gpd.read_file(os.path.join(paths["processed_dir"], "transport_qxp.gpkg"), layer="transport")

    # Get top 5 LIEI lakes
    top5_ids = liei.nlargest(5, "LIEI")["Hylak_id"].values
    top5_lakes = expanding[expanding["Hylak_id"].isin(top5_ids)].copy()
    # Ensure correct order
    top5_lakes["_rank"] = top5_lakes["Hylak_id"].map({int(hid): i for i, hid in enumerate(top5_ids)})
    top5_lakes = top5_lakes.sort_values("_rank")

    # Merge LIEI values from liei table
    top5_lakes = top5_lakes.merge(
        liei[["Hylak_id", "LIEI", "LIEI_category"]],
        on="Hylak_id", how="left",
    )

    # Ensure CRS
    if top5_lakes.crs is None:
        top5_lakes = top5_lakes.set_crs("EPSG:6933")
    if transport.crs is None:
        transport = transport.set_crs("EPSG:6933")

    years = [1992, 2005, 2021]
    fig, axes = plt.subplots(5, 3, figsize=(18, 28))

    for row_idx, (_, lake) in enumerate(top5_lakes.iterrows()):
        lake_name = lake.get("Lake_name", "") or f"Hylak_id {int(lake['Hylak_id'])}"
        label = f"{lake_name} (LIEI={lake['LIEI']:.3f})"
        for col_idx, year in enumerate(years):
            ax = axes[row_idx, col_idx]
            print(f"  Processing {lake_name} — {year}...")
            render_one_lake(lake, transport, year, ax)
            if col_idx == 0:
                ax.set_ylabel(label, fontsize=11, fontweight="bold")

    # Legend
    legend_elements = [
        Patch(facecolor="none", edgecolor="#00ffff", linewidth=1.5, label="Lake outline"),
        Line2D([0], [0], color="yellow", linewidth=1.5, label="Roads & railways"),
        Line2D([0], [0], color="white", linestyle="--", linewidth=1.5, label="5 km buffer"),
    ]
    fig.legend(handles=legend_elements, loc="lower center", ncol=3, fontsize=10, frameon=True)

    fig.suptitle(
        "Landsat false-colour composites (R=SWIR2, G=NIR, B=Green) for top-5 LIEI lakes\n"
        "Water appears dark blue/black; vegetation appears green; bare ground appears pink/brown",
        fontsize=14, y=0.995,
    )

    fig.tight_layout(rect=[0, 0.03, 1, 0.96])
    out_path = os.path.join(out_dir, "figS2_landsat_detail.png")
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved: {out_path}")


if __name__ == "__main__":
    main()
