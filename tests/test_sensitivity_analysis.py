import importlib.util
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))


def load_script(module_name, filename):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SensitivityAnalysisTests(unittest.TestCase):
    def test_generate_weight_variants_uses_full_factorial_without_baseline(self):
        mod = load_script("sensitivity_script", "06_sensitivity_analysis.py")
        base = {
            "area_expansion": 0.35,
            "expansion_rate": 0.25,
            "distance_to_transport": 0.25,
            "transport_length": 0.15,
        }
        keys = [
            "area_expansion",
            "expansion_rate",
            "distance_to_transport",
            "transport_length",
        ]

        variants = mod.generate_weight_variants(base, keys)

        self.assertEqual(len(variants), 624)
        self.assertFalse(
            any(
                v["A_mult"] == 1.0
                and v["R_mult"] == 1.0
                and v["D_mult"] == 1.0
                and v["L_mult"] == 1.0
                for v in variants
            )
        )
        for variant in variants:
            self.assertAlmostEqual(sum(variant[key] for key in keys), 1.0)

        all_half = next(
            v
            for v in variants
            if v["A_mult"] == 0.5
            and v["R_mult"] == 0.5
            and v["D_mult"] == 0.5
            and v["L_mult"] == 0.5
        )
        for key in keys:
            self.assertAlmostEqual(all_half[key], base[key])


if __name__ == "__main__":
    unittest.main()
