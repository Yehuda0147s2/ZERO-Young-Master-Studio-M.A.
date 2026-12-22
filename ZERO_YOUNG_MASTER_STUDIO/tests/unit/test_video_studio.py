from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from factory.video_studio import STYLE_PROFILES, list_style_profiles, render_style_variant


class VideoStudioTests(unittest.TestCase):
    def test_style_catalog_is_complete_and_stable(self) -> None:
        styles = {item["style"] for item in list_style_profiles()}
        self.assertEqual(styles, set(STYLE_PROFILES))
        self.assertIn("anime-inspired", styles)

    def test_unknown_style_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.mp4"
            source.write_bytes(b"source")
            with self.assertRaises(ValueError):
                render_style_variant(source_path=source, output_path=Path("out.mp4"), style="unknown", cwd=root)

    def test_output_cannot_escape_output_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.mp4"
            source.write_bytes(b"source")
            with self.assertRaises(ValueError):
                render_style_variant(source_path=source, output_path=root / "outside.mp4", style="noir", cwd=root)

    def test_source_cannot_be_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.mp4"
            source.write_bytes(b"source")
            with self.assertRaises(ValueError):
                render_style_variant(source_path=source, output_path=source, style="noir", cwd=root)


if __name__ == "__main__":
    unittest.main()
