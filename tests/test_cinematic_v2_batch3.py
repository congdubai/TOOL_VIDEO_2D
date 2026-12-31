"""Tests for Cinematic Story Engine V2 — Batch 3 (Items 3, 4, 11, 12, 13):
- All 7 new body acting gestures (bow_head, sigh, clasp_hands, chin_rest, hesitate, startle, react_listen)
- Look-at prop tracking (object_positions) + NPC eye-tracking parity (gaze_vector)
- Cohesive expression + body posture bias
- Smooth frame-to-frame continuity for both HERO and NPC across gestures
"""

from __future__ import annotations

import unittest

import numpy as np

import character
from v_film.acting import SUPPORTED_FILM_GESTURES, resolve_character_acting
from v_film.action_preview import measure_motion_continuity


class TestCinematicV2Batch3(unittest.TestCase):
    def test_all_new_body_acting_gestures_supported_and_smooth_for_hero_and_npc(self) -> None:
        new_gests = ("bow_head", "sigh", "clasp_hands", "chin_rest", "hesitate", "startle", "react_listen")
        for g in new_gests:
            self.assertIn(g, SUPPORTED_FILM_GESTURES)

        doc = {"seed": 77, "fps": 30}
        for cid in ("main_character", "npc_girlfriend"):
            for g in new_gests:
                ch = {"id": cid, "actions": [{"t": 0.2, "duration": 1.4, "gesture": g}]}
                scene = {"id": f"s_{g}", "characters": [ch]}
                samples = []
                for fi in range(54):
                    lt = fi / 30.0
                    act = resolve_character_acting(
                        v4_doc=doc, scene=scene, ch=ch, char_id=cid, local_t=lt,
                        base_pose="sitting_talk", base_facing="right" if cid == "main_character" else "left",
                        base_expression="neutral", is_sitting=True,
                    )
                    im = character.draw_character(
                        char_id=cid, pose=act.pose, t=lt, position=(640.0, 580.0), scale=1.05,
                        facing=act.facing, expression=act.expression, is_sitting=True,
                        joint_overrides=act.joint_overrides or None, gaze_vector=act.gaze_vector,
                        npc_config={"gender": "female", "hair_style": "long_wavy", "shirt_color": "#D96B6B"} if cid.startswith("npc_") else None,
                    )
                    anc = character.get_character_world_anchors(im, (640.0, 580.0))
                    ja = dict(im.info.get("joint_angles") or {})
                    samples.append({
                        "l_hand": anc.get("l_hand"),
                        "r_hand": anc.get("r_hand"),
                        "head_deg": float(ja.get("head", 0.0)),
                    })
                m = measure_motion_continuity(samples, hand_limit_px=28.0, head_limit_deg=4.5)
                self.assertTrue(m.ok, f"{cid}/{g}: {m.summary()}")

    def test_look_at_prop_tracks_object_and_npc_gaze_vector_moves_pupils(self) -> None:
        doc = {"seed": 11, "fps": 30}
        ch = {"id": "npc_girlfriend", "look_at": "letter_note"}
        scene = {"id": "s_gaze", "characters": [ch]}
        act = resolve_character_acting(
            v4_doc=doc, scene=scene, ch=ch, char_id="npc_girlfriend", local_t=0.5,
            base_pose="sitting_talk", base_facing="left", base_expression="sad", is_sitting=True,
            char_positions={"npc_girlfriend": (0.68, 0.85)},
            object_positions={"letter_note": (0.49, 0.72)},
        )
        self.assertIsNotNone(act.gaze_vector)
        assert act.gaze_vector is not None
        self.assertLess(act.gaze_vector[0], -0.2)  # looking left toward letter_note
        self.assertGreater(act.gaze_vector[1], 0.1)  # looking downward toward tabletop

        # Verify NPC rig visually shifts pupils when gaze_vector changes
        npc_cfg = {"gender": "female", "hair_style": "long_wavy", "shirt_color": "#D96B6B"}
        im_left = character.draw_character(char_id="npc_girlfriend", pose="sitting_talk", t=0.5, scale=1.2, facing="left", gaze_vector=(-0.9, 0.6), npc_config=npc_cfg)
        im_up = character.draw_character(char_id="npc_girlfriend", pose="sitting_talk", t=0.5, scale=1.2, facing="left", gaze_vector=(0.8, -0.7), npc_config=npc_cfg)
        diff = float(np.mean(np.abs(np.asarray(im_left, dtype=np.float32) - np.asarray(im_up, dtype=np.float32))))
        self.assertGreater(diff, 0.25, f"NPC pupils did not respond to gaze_vector (diff={diff:.4f})")

    def test_expression_posture_bias_and_listener_empathy(self) -> None:
        doc = {"seed": 19, "fps": 30}
        scene = {"id": "s_expr", "characters": [{"id": "main_character"}]}
        sad_act = resolve_character_acting(
            v4_doc=doc, scene=scene, ch={"id": "main_character"}, char_id="main_character", local_t=0.5,
            base_pose="sitting_talk", base_facing="right", base_expression="sad", is_sitting=True,
        )
        conf_act = resolve_character_acting(
            v4_doc=doc, scene=scene, ch={"id": "main_character"}, char_id="main_character", local_t=0.5,
            base_pose="sitting_talk", base_facing="right", base_expression="confident", is_sitting=True,
        )
        self.assertGreater(sad_act.joint_overrides.get("torso", 0.0), conf_act.joint_overrides.get("torso", 0.0))

        # Empathetic listener cue when neutral listener hears a sad speaker
        listen_act = resolve_character_acting(
            v4_doc=doc, scene=scene, ch={"id": "main_character"}, char_id="main_character", local_t=0.5,
            base_pose="sitting_talk", base_facing="right", base_expression="neutral", is_sitting=True,
            active_speaker="npc_girlfriend", speaker_emotion="sad",
            char_positions={"main_character": (0.30, 0.85), "npc_girlfriend": (0.68, 0.85)},
        )
        self.assertEqual(listen_act.expression, "worried")


if __name__ == "__main__":
    unittest.main()

