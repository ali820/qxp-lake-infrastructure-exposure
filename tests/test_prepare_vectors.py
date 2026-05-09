import importlib.util
import sys
import unittest
from pathlib import Path

import geopandas as gpd
from shapely.geometry import LineString


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))


def load_script(module_name, filename):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PrepareVectorsTests(unittest.TestCase):
    def test_standardize_roads_infers_source_and_class(self):
        mod = load_script("prepare_vectors_script", "01_prepare_vectors.py")
        roads = gpd.GeoDataFrame(
            {
                "highway": ["trunk", "major highway", "unknown", None],
                "geometry": [
                    LineString([(0, 0), (1, 0)]),
                    LineString([(0, 1), (1, 1)]),
                    LineString([(0, 2), (1, 2)]),
                    LineString([(0, 3), (1, 3)]),
                ],
            },
            crs="EPSG:4326",
        )

        out = mod.standardize_roads(roads)

        self.assertEqual(out["infra_type"].tolist(), ["road", "road", "road", "road"])
        self.assertEqual(out["transport_class"].tolist(), ["trunk", "major highway", "unknown", "unknown"])
        self.assertEqual(out["source"].tolist(), ["OpenStreetMap", "Natural Earth", "Natural Earth", "Natural Earth"])

    def test_standardize_railways_sets_source_and_class(self):
        mod = load_script("prepare_vectors_script", "01_prepare_vectors.py")
        railways = gpd.GeoDataFrame(
            {
                "railway": ["rail", None],
                "geometry": [LineString([(0, 0), (1, 0)]), LineString([(0, 1), (1, 1)])],
            },
            crs="EPSG:4326",
        )

        out = mod.standardize_railways(railways)

        self.assertEqual(out["infra_type"].tolist(), ["railway", "railway"])
        self.assertEqual(out["transport_class"].tolist(), ["rail", "unknown"])
        self.assertEqual(out["source"].tolist(), ["OpenStreetMap", "OpenStreetMap"])


if __name__ == "__main__":
    unittest.main()
