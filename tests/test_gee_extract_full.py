import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import geopandas as gpd
from shapely.geometry import Polygon


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))


def load_script(module_name, filename):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class GeeExtractFullTests(unittest.TestCase):
    def test_initialize_gee_uses_optional_environment_project(self):
        mod = load_script("gee_extract_full_script", "gee_extract_full.py")

        with patch.dict("os.environ", {}, clear=True), patch.object(mod.ee, "Initialize") as initialize:
            mod.initialize_gee()
            initialize.assert_called_once_with()

        with patch.dict("os.environ", {"EE_PROJECT": "ee-example-project"}, clear=True), patch.object(
            mod.ee, "Initialize"
        ) as initialize:
            mod.initialize_gee()
            initialize.assert_called_once_with(project="ee-example-project")

    def test_prepare_hydrolakes_gdf_does_not_simplify_by_default(self):
        mod = load_script("gee_extract_full_script", "gee_extract_full.py")
        geometry = Polygon([(0, 0), (0.001, 0.0004), (0.002, 0), (0.002, 0.002), (0, 0.002), (0, 0)])
        hydro = gpd.GeoDataFrame({"Hylak_id": [1], "geometry": [geometry]}, crs="EPSG:4326")

        prepared = mod.prepare_hydrolakes_gdf(hydro)

        self.assertEqual(prepared.crs.to_string(), "EPSG:4326")
        self.assertTrue(prepared.geometry.iloc[0].equals_exact(geometry, tolerance=0))


if __name__ == "__main__":
    unittest.main()
