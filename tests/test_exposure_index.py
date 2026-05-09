import importlib.util
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))


def load_script(module_name, filename):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ExposureIndexTests(unittest.TestCase):
    def test_add_liei_components_log_normalises_area_and_rate(self):
        mod = load_script("exposure_index_script", "04_exposure_index.py")
        df = pd.DataFrame(
            {
                "delta_A_km2": [1.0, 10.0, 100.0],
                "expansion_rate_percent": [10.0, 100.0, 1000.0],
                "dist_to_transport_km": [0.0, 50.0, 100.0],
                "transport_len_5km": [0.0, 5.0, 10.0],
            }
        )

        out = mod.add_liei_components(df)

        expected_a = (np.log(df["delta_A_km2"]) - np.log(df["delta_A_km2"]).min()) / (
            np.log(df["delta_A_km2"]).max() - np.log(df["delta_A_km2"]).min()
        )
        expected_r = (
            np.log(df["expansion_rate_percent"])
            - np.log(df["expansion_rate_percent"]).min()
        ) / (
            np.log(df["expansion_rate_percent"]).max()
            - np.log(df["expansion_rate_percent"]).min()
        )
        raw_a = (df["delta_A_km2"] - df["delta_A_km2"].min()) / (
            df["delta_A_km2"].max() - df["delta_A_km2"].min()
        )

        np.testing.assert_allclose(out["A_norm"], expected_a)
        np.testing.assert_allclose(out["R_norm"], expected_r)
        self.assertFalse(np.allclose(out["A_norm"], raw_a))

    def test_compute_liei_uses_weighted_component_sum(self):
        mod = load_script("exposure_index_script", "04_exposure_index.py")
        df = pd.DataFrame(
            {
                "A_norm": [0.2],
                "R_norm": [0.4],
                "D_norm": [0.6],
                "L_norm": [0.8],
            }
        )
        weights = {
            "area_expansion": 0.35,
            "expansion_rate": 0.25,
            "distance_to_transport": 0.25,
            "transport_length": 0.15,
        }

        liei = mod.compute_liei(df, weights)

        self.assertAlmostEqual(liei.iloc[0], 0.44)


if __name__ == "__main__":
    unittest.main()
