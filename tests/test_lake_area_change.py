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


class LakeAreaChangeTests(unittest.TestCase):
    def test_strict_reference_years_raise_when_configured_end_year_is_missing(self):
        mod = load_script("lake_area_change_script", "02_lake_area_change.py")
        area = pd.DataFrame(
            {
                "Hylak_id": [1, 1, 1],
                "year": [1999, 2000, 2021],
                "water_area_km2": [1.0, 1.2, 2.0],
            }
        )

        with self.assertRaisesRegex(ValueError, "end_year=2023"):
            mod.resolve_reference_years(
                area,
                start_year=1999,
                end_year=2023,
                require_exact_years=True,
            )

    def test_non_strict_reference_years_fall_back_to_available_range(self):
        mod = load_script("lake_area_change_script", "02_lake_area_change.py")
        area = pd.DataFrame(
            {
                "Hylak_id": [1, 1, 1],
                "year": [1999, 2000, 2021],
                "water_area_km2": [1.0, 1.2, 2.0],
            }
        )

        y1, y2 = mod.resolve_reference_years(
            area,
            start_year=1999,
            end_year=2023,
            require_exact_years=False,
        )

        self.assertEqual((y1, y2), (1999, 2021))


if __name__ == "__main__":
    unittest.main()
