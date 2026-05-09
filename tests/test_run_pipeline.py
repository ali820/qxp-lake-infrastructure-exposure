import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class RunPipelineTests(unittest.TestCase):
    def test_pipeline_uses_local_conda_gee_python_by_default(self):
        script = (PROJECT_ROOT / "run_pipeline.sh").read_text()

        self.assertIn('PYTHON="${PYTHON:-/opt/miniconda3/envs/gee/bin/python}"', script)


if __name__ == "__main__":
    unittest.main()
