"""Unit & Integration tests cho TOOL_VIDEO_2D V4 Engine."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

import config
from timeline import load_timeline
from v4.animation import apply_easing, evaluate_track
from v4.runner import generate_v4_frames, render_v4_storyboard
from v4.scene_graph import compute_world_transforms, flatten_scene_objects
from v4.schema_v4 import is_v4_document, validate_v4_document
from v4.svg_renderer import SvgSecurityError, render_svg_to_pil


class TestV4Engine(unittest.TestCase):
    def test_v3_backward_compatibility(self) -> None:
        tl = load_timeline(config.BASE_DIR / "timeline.example.json")
        self.assertGreaterEqual(len(tl.scenes), 1)
        self.assertFalse(is_v4_document(json.loads((config.BASE_DIR / "timeline.example.json").read_text(encoding="utf-8"))))

    def test_svg_security_blocks_script_and_xxe(self) -> None:
        with self.assertRaises(SvgSecurityError):
            render_svg_to_pil("<svg><script>alert(1)</script></svg>", 64, 64)
        with self.assertRaises(SvgSecurityError):
            render_svg_to_pil("<!DOCTYPE foo [<!ENTITY xxe SYSTEM 'file:///etc/passwd'>]><svg></svg>", 64, 64)

    def test_svg_renders_clean_rgba(self) -> None:
        svg = "<svg viewBox='0 0 100 100'><circle cx='50' cy='50' r='40' fill='#ff0000' stroke='#000000' stroke-width='4'/></svg>"
        img = render_svg_to_pil(svg, 128, 128)
        self.assertEqual(img.mode, "RGBA")
        self.assertEqual(img.size, (128, 128))
        arr = np.asarray(img)
        self.assertGreater(int(arr[:, :, 3].max()), 200)

    def test_keyframe_animation_interpolation_and_easings(self) -> None:
        for ename in ("linear", "ease_in", "ease_out", "ease_in_out", "smoothstep", "cubic", "bounce", "elastic"):
            self.assertAlmostEqual(apply_easing(0.0, ename), 0.0, places=2)
            self.assertAlmostEqual(apply_easing(1.0, ename), 1.0, places=2)

        track = {
            "target_id": "box",
            "property": "x",
            "easing": "linear",
            "keyframes": [{"t": 0.0, "value": 0.2}, {"t": 2.0, "value": 0.8}],
        }
        self.assertAlmostEqual(evaluate_track(track, 1.0, 1.0), 0.5, places=4)

    def test_parent_child_transform_and_cycle_detection(self) -> None:
        assets = {}
        objs = [
            {"id": "p", "type": "group", "x": 0.5, "y": 0.5, "scale": 1.0, "rotation": 0.0},
            {"id": "c", "type": "circle", "parent": "p", "x": 0.1, "y": 0.0},
        ]
        flat = flatten_scene_objects(objs, assets)
        ordered, wmap = compute_world_transforms(flat, {}, {}, 1000, 1000, 0.0)
        self.assertEqual(len(ordered), 2)
        self.assertAlmostEqual(wmap["c"]["x"], 0.6, places=4)

        bad_doc = {
            "schema_version": "4.0",
            "title": "bad",
            "scenes": [{
                "start": 0.0, "end": 2.0,
                "objects": [
                    {"id": "a", "type": "circle", "parent": "b"},
                    {"id": "b", "type": "circle", "parent": "a"},
                ],
            }],
        }
        rep = validate_v4_document(bad_doc)
        self.assertFalse(rep.ok)

    def test_all_demo_jsons_validate_and_render_frame(self) -> None:
        demos_dir = config.BASE_DIR / "demos"
        demo_files = sorted(demos_dir.glob("demo*.json"))
        self.assertGreaterEqual(len(demo_files), 8)
        for df in demo_files:
            doc = json.loads(df.read_text(encoding="utf-8"))
            rep = validate_v4_document(doc)
            self.assertTrue(rep.ok, msg=f"{df.name} failed validation:\n{rep.summary_text()}")

        # Render 1 frame của demo8 để chắc chắn không lỗi
        demo8 = json.loads((demos_dir / "demo8_coffee_explainer.json").read_text(encoding="utf-8"))
        _, it, total = generate_v4_frames(demo8, preview_seconds=0.1)
        self.assertGreaterEqual(total, 1)
        _, frame = next(it)
        self.assertEqual(frame.shape, (1080, 1920, 3))
        self.assertEqual(frame.dtype, np.uint8)


if __name__ == "__main__":
    unittest.main()

