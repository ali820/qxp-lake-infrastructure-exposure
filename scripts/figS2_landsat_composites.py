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

# Planetary Computer STAC endpoint
STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1/search"

# Buffer in CRS units (metres, EPSG:6933)
IMAGE_HALF_SIZE_M = 12000  # 12 km each side → 24 × 24 km image

# Target CRS for raster display (web mercator for nice false-colour)
RASTER_CRS = "EPSG:3857"


def _requests_session():
    s = requests.Session()
    retries = Retry(total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=retries))
    return s


def find_landsat_scenes(lon, lat, year, max_cloud=30, max_results=10):
    """Search Planetary Computer STAC for least-cloudy Landsat scenes."""
    bbox = [lon - 0.8, lat - 0.8, lon + 0.8, lat + 0.8]
    dt = f"{year}-07-01/{year}-10-31"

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

    return results[:8]  # top 8 least-cloudy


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
            arrays, valid = _read_one_scene(band_urls, qa_url, bounds_merc, resolution, h, w)
        except Exception:
            continue
        if arrays is None or valid is None or valid.sum() < 0.05 * h * w:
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
    """Read one Landsat scene for the requested bounds.

    Returns arrays as full-frame (h_full, w_full) numpy arrays with zeros
    outside the scene extent, and a valid mask of the same shape.
    """
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with rasterio.open(qa_url) as src_qa:
            # Transform Web Mercator bounds to raster CRS
            bounds_raster = rasterio.warp.transform_bounds("EPSG:3857", src_qa.crs, *bounds_merc)
            # Get window in pixel coords (may extend beyond raster)
            win = rasterio.windows.from_bounds(*bounds_raster, transform=src_qa.transform)
            win = win.round_offsets().round_lengths()
            # Clip window to raster extent (may raise WindowError if no overlap)
            win_full = rasterio.windows.Window(0, 0, src_qa.width, src_qa.height)
            try:
                win_clipped = win.intersection(win_full)
            except rasterio.errors.WindowError:
                return None, None
            if win_clipped.width <= 0 or win_clipped.height <= 0:
                return None, None
            # Pixel offset of the clipped window within the full frame
            row_off = int(round(win_clipped.row_off - win.row_off))
            col_off = int(round(win_clipped.col_off - win.col_off))
            qa_clip = src_qa.read(1, window=win_clipped)

    # Landsat C2 L2 QA_PIXEL: 0=Fill, 1=Dilated Cloud, 3=Cloud, 4=Shadow, 5=Snow
    fill = (qa_clip & 0b1) != 0
    dilated = ((qa_clip >> 1) & 1) != 0
    cloud = ((qa_clip >> 3) & 1) != 0
    shadow = ((qa_clip >> 4) & 1) != 0
    snow = ((qa_clip >> 5) & 1) != 0
    valid_clip = ~(fill | dilated | cloud | shadow | snow)

    # Place clipped data into full-frame arrays
    arrays_full = []
    for url in band_urls:
        with rasterio.open(url) as src:
            data_clip = src.read(1, window=win_clipped).astype(np.float32)
        data_full = np.zeros((h_full, w_full), dtype=np.float32)
        data_full[row_off:row_off + data_clip.shape[0],
                  col_off:col_off + data_clip.shape[1]] = data_clip
        arrays_full.append(data_full)

    valid = np.zeros((h_full, w_full), dtype=bool)
    valid[row_off:row_off + valid_clip.shape[0],
          col_off:col_off + valid_clip.shape[1]] = valid_clip

    return arrays_full, valid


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

    # Find and composite Landsat scenes
    items = find_landsat_scenes(lon, lat, year)
    if not items:
        ax.text(0.5, 0.5, "No imagery", transform=ax.transAxes, ha="center", va="center")
        ax.set_title(f"{year}", fontsize=9)
        return

    composite = composite_from_items(items, BANDS, bounds_merc)
    if composite is None:
        ax.text(0.5, 0.5, "Cloud/no data", transform=ax.transAxes, ha="center", va="center")
        ax.set_title(f"{year}", fontsize=9)
        return

    rgb = make_false_color_rgb(composite)

    # Clip transport to image bounds (reproject transport to EPSG:3857 first)
    transport_merc = transport_gdf.to_crs("EPSG:3857")
    img_box = box(*bounds_merc)
    transport_clip = transport_merc[transport_merc.geometry.intersects(img_box)].copy()
    transport_clip = transport_clip.set_geometry(transport_clip.geometry.intersection(img_box))

    # Plot RGB
    xmin, ymin, xmax, ymax = bounds_merc
    ax.imshow(rgb, extent=[xmin, xmax, ymin, ymax], interpolation="bilinear")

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
    ax.set_title(f"{year}  ({SATELLITE_LABEL.get(year, '')})", fontsize=9)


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
