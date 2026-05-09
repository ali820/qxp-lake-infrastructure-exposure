import importlib.util
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.geometry import Point


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))


def load_script(module_name, filename):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FigureTests(unittest.TestCase):
    def test_metric_buffers_are_not_built_in_degrees(self):
        mod = load_script("figures_script", "05_figures.py")

        buffers = mod.make_metric_buffers_for_display(
            Point(0, 0), [10], source_crs="EPSG:6933", display_crs="EPSG:4326"
        )

        minx, miny, maxx, maxy = buffers.total_bounds
        self.assertLess(maxx - minx, 0.5)
        self.assertLess(maxy - miny, 0.5)

    def test_assessed_annual_totals_mask_low_coverage_years(self):
        mod = load_script("figures_script", "05_figures.py")
        area = pd.DataFrame(
            {
                "Hylak_id": [1, 2, 3, 1, 2, 3, 999],
                "year": [2000, 2000, 2000, 2001, 2001, 2001, 2000],
                "water_area_km2": [1.0, 2.0, 3.0, 0.0, 0.0, 3.0, 1000.0],
            }
        )

        annual = mod.build_assessed_annual_totals(
            area,
            assessed_ids=[1, 2, 3],
            start_year=2000,
            end_year=2001,
            min_nonzero_pct=80.0,
        )

        self.assertEqual(annual.loc[2000, "total_water_area_km2"], 6.0)
        self.assertTrue(annual.loc[2000, "valid"])
        self.assertTrue(np.isnan(annual.loc[2001, "total_water_area_km2"]))
        self.assertFalse(annual.loc[2001, "valid"])


if __name__ == "__main__":
    unittest.main()
