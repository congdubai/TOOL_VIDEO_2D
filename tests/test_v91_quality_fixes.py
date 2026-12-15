"""Regression tests for V9.1 quality acceptance fixes."""
from __future__ import annotations

import json
import pathlib
import unittest

import numpy as np

from v4.runner import _build_v4_backgrounds, _infer_excluded_bg_props
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v6.interaction import resolve_character_interaction
from v6.vector_props import get_vector_prop_metadata
from v5.main_character_rig import draw_main_character


class TestV91QualityFixes(unittest.TestCase):
    def test_duplicate_furniture_is_excluded_when_vector_props_supplied(self) -> None:
        bed_scene = {"background": {"template": "bedroom"}, "objects": [{"id": "bed_1", "type": "vector_prop", "prop_kind": "vector_bed"}]}
        ex_bed = _infer_excluded_bg_props(bed_scene, "bedroom")
        self.assertIn("bed", ex_bed)
        self.assertIn("desk", ex_bed)

        sofa_scene = {"background": {"template": "living_room"}, "objects": [{"id": "sofa_1", "type": "vector_prop", "prop_kind": "vector_sofa"}]}
        ex_sofa = _infer_excluded_bg_props(sofa_scene, "living_room")
        self.assertIn("sofa", ex_sofa)

        kitchen_scene = {"background": {"template": "kitchen"}, "objects": [{"id": "table_1", "type": "vector_prop", "prop_kind": "vector_table"}]}
        ex_kit = _infer_excluded_bg_props(kitchen_scene, "kitchen")
        self.assertIn("cafe_table", ex_kit)

    def test_character_scale_remains_consistent_across_bed_chair_and_desk(self) -> None:
        m_bed = get_vector_prop_metadata("vector_bed")
        res_bed = resolve_character_interaction(
            {"id": "main_character", "interaction": "lie_on_bed"},
            {"x": 960.0, "y": 918.0, "width": m_bed["width"], "height": m_bed["height"]},
            m_bed,
        )
        self.assertNotIn("scale", res_bed)

        m_chair = get_vector_prop_metadata("vector_chair")
        res_chair = resolve_character_interaction(
            {"id": "main_character", "interaction": "sit_on_chair"},
            {"x": 960.0, "y": 918.0, "width": m_chair["width"], "height": m_chair["height"]},
            m_chair,
        )
        self.assertNotIn("scale", res_chair)

    def test_hold_dict_variants_actually_draw_pixels(self) -> None:
        bare, _ = draw_main_character(pose="reading", hold={}, t=0.5, scale=1.0, facing="right")
        with_book, _ = draw_main_character(pose="reading", hold={"right": "book"}, t=0.5, scale=1.0, facing="right")
        diff = np.abs(np.asarray(with_book, dtype=np.int16) - np.asarray(bare, dtype=np.int16)).sum()
        self.assertGreater(int(diff), 10000)

        bare_cup, _ = draw_main_character(pose="drinking", hold={}, t=0.5, scale=1.0, facing="right")
        with_cup, _ = draw_main_character(pose="drinking", hold={"right": "coffee_mug"}, t=0.5, scale=1.0, facing="right")
        diff_cup = np.abs(np.asarray(with_cup, dtype=np.int16) - np.asarray(bare_cup, dtype=np.int16)).sum()
        self.assertGreater(int(diff_cup), 5000)

    def test_all_12_standalone_v91_demos_validate_and_render(self) -> None:
        demos = sorted(pathlib.Path("demos").glob("v91_test_*.json"))
        self.assertEqual(len(demos), 12)
        for jp in demos:
            doc = json.loads(jp.read_text(encoding="utf-8"))
            rep = validate_v4_document(doc)
            self.assertFalse(rep.errors, f"{jp.name} errors: {rep.errors}")
            bg_map = _build_v4_backgrounds(doc, 640, 360)
            sc = doc["scenes"][0]
            fr = render_v4_scene_frame(doc, sc, bg_map[0], 640, 360, 0.5, 0.5, 0.25, np.random.default_rng(7))
            self.assertEqual(fr.shape, (360, 640, 3))


if __name__ == "__main__":
    unittest.main()

