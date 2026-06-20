from __future__ import annotations

import re
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
CHART_BLOB_BASE = "https://github.com/minhung1126/lastfm-me/blob/generated/charts"


class MainReadmeTests(unittest.TestCase):
    def test_remote_chart_images_link_to_generated_file_pages(self) -> None:
        readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
        linked_images = re.compile(
            rf"\[!\[[^]]+\]\({re.escape(CHART_BLOB_BASE)}/"
            rf"(?P<filename>[^)?]+)\?raw=1\)\]"
            rf"\({re.escape(CHART_BLOB_BASE)}/(?P=filename)\)"
        )
        remote_images = re.findall(
            rf"!\[[^]]+\]\({re.escape(CHART_BLOB_BASE)}/([^)?]+)\?raw=1\)",
            readme,
        )
        clickable_images = linked_images.findall(readme)

        self.assertGreater(len(remote_images), 0)
        self.assertEqual(clickable_images, remote_images)


if __name__ == "__main__":
    unittest.main()
