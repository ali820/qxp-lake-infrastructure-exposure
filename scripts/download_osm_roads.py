"""
Optional helper to download OSM roads and railways for QXP using Overpass API in tiles.
Uses subprocess + curl (which works with Overpass) + JSON output.

The current manuscript analysis uses a prepared road layer consisting of OSM
trunk highways plus Natural Earth 1:10m major roads. This helper can request
broader OSM road classes for exploratory replacement or extension of that layer.

Usage:
    conda activate gee
    python scripts/download_osm_roads.py
"""

import subprocess
import geopandas as gpd
import json
import time
import os
import sys
from shapely.geometry import LineString, box
from collections import Counter


QXP_BOUNDARY = "data/raw/qxp_boundary/qxp_boundary.shp"
OUT_ROADS = "data/raw/roads/roads_qxp.shp"
OUT_RAILS = "data/raw/railways/railways_qxp.shp"

TILE_DX = 3.0
TILE_DY = 2.0
OVERLAP = 0.5  # overlap between tiles to avoid edge gaps
DELAY = 3.0     # seconds between requests (rate limiting)

HIGHWAY_TAGS = "motorway|trunk|primary|secondary|tertiary|unclassified|residential"
RAILWAY_TAGS = "rail|narrow_gauge|light_rail|subway|tram"

# Overpass instances to try
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]


def query_overpass(query, timeout=90):
    """Query Overpass API with retries across multiple instances."""
    for url in OVERPASS_URLS:
        try:
            result = subprocess.run(
                ["curl", "-s", "-X", "POST", url, "--data-urlencode", f"data={query}",
                 "--max-time", str(timeout), "-H", "Accept: application/json"],
                capture_output=True, text=True, timeout=timeout + 10
            )
            if result.returncode == 0 and len(result.stdout) > 100:
                # Check for error messages
                if "Error" in result.stdout[:200] or "<html" in result.stdout[:200].lower():
                    continue
                try:
                    data = json.loads(result.stdout)
                    if "elements" in data:
                        return data
                except json.JSONDecodeError:
                    continue
        except Exception:
            continue
    return None


def parse_ways(data):
    """Parse Overpass JSON response into list of dicts."""
    features = []
    nodes = {}

    # First pass: collect all nodes
    for elem in data.get("elements", []):
        if elem["type"] == "node":
            nodes[elem["id"]] = (elem["lon"], elem["lat"])

    # Second pass: build ways
    for elem in data.get("elements", []):
        if elem["type"] != "way":
            continue

        tags = elem.get("tags", {})
        highway = tags.get("highway", "")
        railway = tags.get("railway", "")

        if not highway and not railway:
            continue

        # Build geometry from node references
        coords = []
        for node_id in elem.get("nodes", []):
            if node_id in nodes:
                coords.append(nodes[node_id])

        if len(coords) >= 2:
            features.append({
                "highway": highway,
                "railway": railway,
                "geometry": LineString(coords)
            })

    return features


def main():
    # Load QXP boundary
    qxp = gpd.read_file(QXP_BOUNDARY)
    qxp_wgs84 = qxp.to_crs("EPSG:4326")
    qxp_geom = qxp_wgs84.geometry.iloc[0]
    minx, miny, maxx, maxy = qxp_wgs84.total_bounds

    print(f"QXP extent: [{minx:.1f}, {miny:.1f}] to [{maxx:.1f}, {maxy:.1f}]")

    # Collect tiles that intersect QXP
    tiles = []
    for iy in range(int((maxy - miny) / TILE_DY) + 2):
        for ix in range(int((maxx - minx) / TILE_DX) + 2):
            tx0 = minx + ix * TILE_DX - OVERLAP
            tx1 = tx0 + TILE_DX + 2 * OVERLAP
            ty0 = miny + iy * TILE_DY - OVERLAP
            ty1 = ty0 + TILE_DY + 2 * OVERLAP

            tile_box = box(tx0, ty0, tx1, ty1)
            if tile_box.intersects(qxp_geom):
                tiles.append((tx0, ty0, tx1, ty1))

    print(f"Tiles to process: {len(tiles)}")

    all_roads = []
    all_rails = []

    for i, (tx0, ty0, tx1, ty1) in enumerate(tiles):
        bbox = f"{ty0:.3f},{tx0:.3f},{ty1:.3f},{tx1:.3f}"

        # Download roads
        road_query = f'[out:json][timeout:60];(way["highway"~"{HIGHWAY_TAGS}"]({bbox}););out geom;'
        print(f"Tile {i+1}/{len(tiles)} roads {bbox}...", end=" ", flush=True)

        data = query_overpass(road_query)
        if data:
            features = parse_ways(data)
            road_features = [f for f in features if f["highway"]]
            all_roads.extend(road_features)
            print(f"{len(road_features)} roads", flush=True)
        else:
            print("FAILED", flush=True)

        time.sleep(DELAY * 0.5)  # shorter delay between roads and rails

        # Download railways
        rail_query = f'[out:json][timeout:60];(way["railway"~"{RAILWAY_TAGS}"]({bbox}););out geom;'
        print(f"Tile {i+1}/{len(tiles)} rails {bbox}...", end=" ", flush=True)

        data = query_overpass(rail_query)
        if data:
            features = parse_ways(data)
            rail_features = [f for f in features if f["railway"]]
            all_rails.extend(rail_features)
            print(f"{len(rail_features)} rails", flush=True)
        else:
            print("FAILED", flush=True)

        time.sleep(DELAY)

    # Save roads
    if all_roads:
        roads_gdf = gpd.GeoDataFrame(all_roads, crs="EPSG:4326")
        roads_gdf = roads_gdf.drop_duplicates(subset=["geometry"])
        roads_qxp = gpd.clip(roads_gdf, qxp_wgs84)
        roads_qxp.to_file(OUT_ROADS)
        print(f"\nRoads saved: {len(roads_qxp):,} segments")
        for ht, cnt in Counter(roads_qxp["highway"]).most_common():
            print(f"  {ht}: {cnt}")
    else:
        print("\nNo roads collected!")

    # Save railways
    if all_rails:
        rails_gdf = gpd.GeoDataFrame(all_rails, crs="EPSG:4326")
        rails_gdf = rails_gdf.drop_duplicates(subset=["geometry"])
        rails_qxp = gpd.clip(rails_gdf, qxp_wgs84)
        rails_qxp.to_file(OUT_RAILS)
        print(f"\nRailways saved: {len(rails_qxp):,} segments")
        for rt, cnt in Counter(rails_qxp["railway"]).most_common():
            print(f"  {rt}: {cnt}")
    else:
        print("\nNo railways collected!")

    print("\nDone!")


if __name__ == "__main__":
    main()
