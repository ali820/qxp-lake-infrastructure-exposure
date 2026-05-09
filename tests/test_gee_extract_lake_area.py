import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import urllib.error


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))


def load_script(module_name, filename):
    spec = importlib.util.spec_from_file_location(module_name, SCRIPTS_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class GeeExtractLakeAreaTests(unittest.TestCase):
    def test_glad_primary_extraction_configuration_targets_1999_2023(self):
        mod = load_script("gee_extract_lake_area_script", "gee_extract_lake_area.py")

        self.assertEqual(mod.START_YEAR, 1999)
        self.assertEqual(mod.END_YEAR, 2023)
        self.assertEqual(mod.OUTPUT_FILENAME_PREFIX, "qxp_lake_area_glad_1999_2023")

    def test_glad_tile_url_uses_documented_public_waterc2_layout(self):
        mod = load_script("gee_extract_lake_area_script", "gee_extract_lake_area.py")

        url = mod.glad_tile_url(year=2023, lat_top=40, lon_left=70)

        self.assertEqual(
            url,
            "https://storage.googleapis.com/earthenginepartners-hansen/waterC2/40N_070E/2023_percent.tif",
        )

    def test_tile_preflight_fails_on_first_missing_tile_by_default(self):
        mod = load_script("gee_extract_lake_area_script", "gee_extract_lake_area.py")

        with patch.object(
            mod.urllib.request,
            "urlopen",
            side_effect=urllib.error.HTTPError("url", 404, "missing", None, None),
        ) as urlopen:
            with self.assertRaises(RuntimeError):
                mod.verify_glad_tile_availability(years=[2023])

        self.assertEqual(urlopen.call_count, 1)

    def test_default_tile_preflight_checks_end_year_first(self):
        mod = load_script("gee_extract_lake_area_script", "gee_extract_lake_area.py")

        with patch.object(
            mod.urllib.request,
            "urlopen",
            side_effect=urllib.error.HTTPError("url", 404, "missing", None, None),
        ) as urlopen:
            with self.assertRaises(RuntimeError):
                mod.verify_glad_tile_availability()

        request = urlopen.call_args.args[0]
        self.assertIn("2023_percent.tif", request.full_url)


if __name__ == "__main__":
    unittest.main()
