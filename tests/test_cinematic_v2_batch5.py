"""Tests for Cinematic Story Engine V2 — Batch 5 (Items 10, 15, 18):
- Upgraded 2.5D backdrops (cafe, bedroom, street) render cleanly
- MASTER_PROMPT_CINEMATIC.md exists and documents real V2 features
- Full 75s V2 Demo JSON validates with 0 errors and 0 pacing/continuity warnings (all shots <=5s, wide <=2.5s)
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from v4.schema_v4 import validate_v4_document
from v_film.backdrops_25d import render_cinematic_backdrop_25d
from v_film.continuity import check_film_continuity


class TestCinematicV2Batch5(unittest.TestCase):
    def test_upgraded_25d_backdrops_render_all_3_sets(self) -> None:
        for sid, tod in (("cafe", "evening"), ("bedroom", "night"), ("street", "evening")):
            im = render_cinematic_backdrop_25d(sid, 640, 360, time_of_day=tod)
            self.assertIsNotNone(im)
            assert im is not None
            self.assertEqual(im.size, (640, 360))

    def test_master_prompt_cinematic_documents_v2_features(self) -> None:
        mp = Path("MASTER_PROMPT_CINEMATIC.md")
        self.assertTrue(mp.exists(), "MASTER_PROMPT_CINEMATIC.md must exist")
        txt = mp.read_text(encoding="utf-8")
        for token in (
            "over_shoulder", "pov", "reaction", "prop_closeup",
            "action_chains", "vector_contract_open", "--preview-action",
            "bow_head", "chin_rest", "startle", "< 10 px", "5.0", "2.5",
        ):
            self.assertIn(token, txt, f"Missing V2 token '{token}' in MASTER_PROMPT_CINEMATIC.md")

    def test_demo_75s_v2_validates_cleanly_and_obeys_all_pacing_rules(self) -> None:
        p = Path("examples/cinematic_story_demo_75s_v2.json")
        self.assertTrue(p.exists())
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["_base_dir"] = str(p.parent.resolve())
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())

        cr = check_film_continuity(doc["scenes"])
        self.assertTrue(cr.ok, "\n".join(cr.warnings))
        self.assertLessEqual(cr.max_shot_dur, 5.0)
        self.assertLessEqual(cr.max_wide_dur, 2.5)


if __name__ == "__main__":
    unittest.main()
