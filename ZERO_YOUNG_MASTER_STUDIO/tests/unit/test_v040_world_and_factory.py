"""Unit tests for ZERO v0.4.0 3D Virtual Studio glTF exporter and WAV/video factory."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from factory.media_pipeline import generate_studio_wav
from world.studio_scene import YOUNG_MASTER_CHARACTER_SPEC, build_studio_gltf, compute_room_layout


class TestWorldAndFactoryUnits(unittest.TestCase):
    def test_room_layout_has_all_ten_rooms(self) -> None:
        rooms = compute_room_layout()
        self.assertEqual(len(rooms), 10)
        ids = {r["agent_id"] for r in rooms}
        self.assertEqual(
            ids,
            {"ZERO", "ECHO", "NOVA", "PIXEL", "ATLAS", "MOTION", "VOX", "EDITOR", "SENTINEL", "PUBLISHER"},
        )
        for room in rooms:
            self.assertEqual(len(room["position"]), 3)
            self.assertTrue(room["color_hex"].startswith("#"))

    def test_build_studio_gltf_valid_2_0_schema(self) -> None:
        gltf_doc, stats = build_studio_gltf(
            title="Test Production",
            objective="Explain Neural Networks visually",
        )
        self.assertEqual(gltf_doc["asset"]["version"], "2.0")
        self.assertGreaterEqual(stats["nodes_count"], 24)
        self.assertGreaterEqual(stats["meshes_count"], 18)
        self.assertTrue(gltf_doc["buffers"][0]["uri"].startswith("data:application/octet-stream;base64,"))
        node_names = {n["name"] for n in gltf_doc["nodes"]}
        self.assertIn("YOUNG_MASTER", node_names)
        self.assertIn("ZERO_VIRTUAL_STUDIO_HQ", node_names)
        self.assertEqual(YOUNG_MASTER_CHARACTER_SPEC["continuity_locked"], True)

    def test_generate_studio_wav_produces_valid_pcm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "test_cue.wav"
            info = generate_studio_wav(wav_path, duration_seconds=2.0, sample_rate=22050, seed_text="AI")
            self.assertTrue(info["ok"])
            data = wav_path.read_bytes()
            self.assertEqual(data[:4], b"RIFF")
            self.assertEqual(data[8:12], b"WAVE")
            self.assertGreater(len(data), 44100)


if __name__ == "__main__":
    unittest.main()
