import importlib.util
import sys
import unittest
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))


def load_script(module_name, filename):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class WaterProductConsistencyTests(unittest.TestCase):
    def test_compute_product_consistency_aligns_overlap_years_and_flags_agreement(self):
        mod = load_script("water_product_consistency_script", "07_water_product_consistency.py")
        primary = pd.DataFrame(
            {
                "Hylak_id": [1, 1, 1, 2, 2, 2],
                "year": [1999, 2000, 2001, 1999, 2000, 2001],
                "water_area_km2": [1.0, 2.0, 3.0, 4.0, 4.0, 4.0],
            }
        )
        reference = pd.DataFrame(
            {
                "Hylak_id": [1, 1, 1, 2, 2, 2],
                "year": [1999, 2000, 2001, 1999, 2000, 2001],
                "water_area_km2": [1.1, 2.1, 3.1, 4.0, 4.0, 4.0],
            }
        )

        result = mod.compute_product_consistency(
            primary,
            reference,
            start_year=1999,
            end_year=2023,
            min_lake_area_km2=1.0,
            delta_threshold_km2=1.0,
            rate_threshold_percent=10.0,
        )

        self.assertEqual(len(result), 2)
        lake1 = result[result["Hylak_id"] == 1].iloc[0]
        self.assertEqual(lake1["overlap_start"], 1999)
        self.assertEqual(lake1["overlap_end"], 2001)
        self.assertTrue(lake1["primary_is_expanding"])
        self.assertTrue(lake1["reference_is_expanding"])
        self.assertTrue(lake1["classification_agreement"])


if __name__ == "__main__":
    unittest.main()
