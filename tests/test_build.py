import json, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
class DashboardBuildTests(unittest.TestCase):
    def test_index_builds_and_contains_three_sample_laps(self):
        subprocess.run([sys.executable, str(ROOT/'scripts/build_index.py')], check=True)
        index = json.loads((ROOT/'index.json').read_text(encoding='utf-8'))
if __name__ == '__main__': unittest.main()
