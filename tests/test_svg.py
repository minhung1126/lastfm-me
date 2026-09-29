from __future__ import annotations

import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from lastfm_me.svg import render_empty_chart, write_svg  # noqa: E402


class SvgRenderingTests(unittest.TestCase):
    def test_shared_svg_writer_emits_light_and_dark_theme_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "chart.svg"
            write_svg(path, 100, 50, ['<text x="1" y="1">ok</text>'])
            content = path.read_text(encoding="utf-8")
            ET.parse(path)

        self.assertIn("prefers-color-scheme: dark", content)
        self.assertIn("--bg: #f6f8fa", content)
        self.assertIn("--bg: #161b22", content)

    def test_empty_state_supports_chart_specific_corner_radius(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "empty.svg"
            render_empty_chart(path, "Title", "Subtitle", corner_radius=10)
            content = path.read_text(encoding="utf-8")
            ET.parse(path)

        self.assertIn('rx="10"', content)


if __name__ == "__main__":
    unittest.main()
