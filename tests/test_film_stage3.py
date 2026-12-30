"""Unit & integration tests for Film Stage 3 (deterministic acting, gaze, gestures, reactions, smooth transitions)."""

from __future__ import annotations

import unittest

import numpy as np

from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document
from v_film.acting import resolve_character_acting


class TestFilmStage3(unittest.TestCase):
    def test_acting_deterministic_by_seed(self) -> None:
        doc = {
            "title": "Film_Act_Det",
            "style": "film",
            "seed": 777,
            "resolution": "640x360",
            "fps": 30,
            "scenes": [
                {
                    "id": "s1",
                    "start": 0.0,
                    "end": 4.0,
                    "background": {"template": "cafe"},
                    "characters": [
                        {
                            "id": "main_character",
                            "position": [0.32, 0.86],
                            "facing": "right",
                            "look_at": "npc_girlfriend",
                            "actions": [{"t": 1.0, "gesture": "nod", "duration": 0.8}],
                        },
                        {
                            "id": "npc_girlfriend",
                            "position": [0.68, 0.86],
                            "facing": "left",
                            "look_at": "main_character",
                            "actions": [{"t": 1.5, "gesture": "look_down", "duration": 0.8}],
                        },
                    ],
                    "dialogue": [
                        {"speaker": "main_character", "t": 0.2, "text": "Are you okay?", "emotion": "worried"},
                    ],
                }
            ],
        }
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())

        f1 = render_v4_scene_frame(doc, doc["scenes"][0], None, 640, 360, 1.35, 1.35, 0.34, np.random.default_rng(777))
        f2 = render_v4_scene_frame(doc, doc["scenes"][0], None, 640, 360, 1.35, 1.35, 0.34, np.random.default_rng(777))
        self.assertTrue(np.array_equal(f1, f2), "Same seed must produce bit-for-bit identical acting frames")

    def test_speaking_gestures_listener_reaction_and_smooth_turn_pose(self) -> None:
        doc = {"seed": 42}
        sc = {"id": "s_act", "start": 0.0, "end": 5.0}
        cpos = {"main_character": (0.3, 0.85), "npc_girlfriend": (0.7, 0.85)}

        # Speaking character gets dynamic hand gestures + looks at partner
        ch_sp = {"id": "main_character", "look_at": "npc_girlfriend"}
        r_sp = resolve_character_acting(
            v4_doc=doc, scene=sc, ch=ch_sp, char_id="main_character", local_t=0.8,
            base_pose="idle", base_facing="right", base_expression="neutral",
            is_speaking=True, mouth_open=0.75, active_speaker="main_character",
            speaker_emotion="sad", char_positions=cpos,
        )
        self.assertIsNotNone(r_sp.gaze_vector)
        self.assertGreater(r_sp.gaze_vector[0], 0.8)
        self.assertIn("r_arm", r_sp.joint_overrides)
        self.assertEqual(r_sp.r_hand_gesture, "open")
        self.assertTrue(r_sp.idle_config.get("blink_enabled"))

        # Smooth pose transition + turn_around passes through 'front' mid-turn
        ch_mv = {
            "id": "npc_girlfriend",
            "actions": [
                {"t": 0.5, "pose": "sitting_relaxed", "duration": 0.8},
                {"t": 2.0, "gesture": "turn_around", "to_facing": "right", "duration": 0.9},
            ],
        }
        r_mid_pose = resolve_character_acting(
            v4_doc=doc, scene=sc, ch=ch_mv, char_id="npc_girlfriend", local_t=0.9,
            base_pose="idle", base_facing="left", base_expression="neutral",
        )
        self.assertEqual(r_mid_pose.prev_pose, "idle")
        self.assertEqual(r_mid_pose.pose, "sitting_relaxed")
        self.assertGreater(r_mid_pose.pose_blend, 0.05)
        self.assertLess(r_mid_pose.pose_blend, 0.95)

        r_mid_turn = resolve_character_acting(
            v4_doc=doc, scene=sc, ch=ch_mv, char_id="npc_girlfriend", local_t=2.42,
            base_pose="idle", base_facing="left", base_expression="neutral",
        )
        self.assertEqual(r_mid_turn.facing, "front")

        r_end_turn = resolve_character_acting(
            v4_doc=doc, scene=sc, ch=ch_mv, char_id="npc_girlfriend", local_t=3.1,
            base_pose="idle", base_facing="left", base_expression="neutral",
        )
        self.assertEqual(r_end_turn.facing, "right")

    def test_validator_rejects_bad_action_gesture(self) -> None:
        bad = {
            "title": "BadAct",
            "style": "film",
            "resolution": "1280x720",
            "fps": 30,
            "scenes": [
                {
                    "id": "s1",
                    "start": 0.0,
                    "end": 3.0,
                    "background": {"template": "cafe"},
                    "characters": [
                        {"id": "main_character", "actions": [{"t": 1.0, "gesture": "backflip_999"}]},
                    ],
                }
            ],
        }
        rep = validate_v4_document(bad)
        self.assertFalse(rep.ok)
        self.assertTrue(any(e.field == "actions.gesture" for e in rep.errors))

    def test_frame_to_frame_hand_and_head_continuity_and_listener_rules(self) -> None:
        """Measure actual hand coordinates & head angle across consecutive frames (including t=2.3s & 4.3s).
        Must fail if any 1-frame jump exceeds threshold, head exceeds 8 deg, or listener moves arms/torso."""
        import math
        import character
        from v_film.dialogue import resolve_scene_dialogue_state

        doc = {
            "title": "Film_Continuity",
            "style": "film",
            "seed": 2026,
            "resolution": "1280x720",
            "fps": 30,
            "scenes": [
                {
                    "id": "s_cont",
                    "start": 0.0,
                    "end": 6.0,
                    "background": {"template": "cafe"},
                    "characters": [
                        {
                            "id": "main_character",
                            "position": [0.32, 0.88],
                            "facing": "right",
                            "pose": "idle",
                            "look_at": "npc_girlfriend",
                            "actions": [{"t": 2.6, "gesture": "shrug", "duration": 1.1}],
                        },
                        {
                            "id": "npc_girlfriend",
                            "position": [0.68, 0.88],
                            "facing": "left",
                            "pose": "idle",
                            "look_at": "main_character",
                            "actions": [{"t": 3.0, "gesture": "look_down", "duration": 1.1}],
                        },
                    ],
                    "dialogue": [
                        {"speaker": "npc_girlfriend", "t": 0.3, "text": "I think we need space.", "duration": 2.0},
                        {"speaker": "main_character", "t": 2.5, "text": "Wait, why?", "duration": 1.8},
                        {"speaker": "npc_girlfriend", "t": 4.5, "text": "I have to go.", "duration": 1.2},
                    ],
                }
            ],
        }
        sc = doc["scenes"][0]
        cpos = {"main_character": (0.32, 0.88), "npc_girlfriend": (0.68, 0.88)}

        # Check listener rule at t=1.0 (girlfriend speaking, hero listening -> zero torso/arm override beyond relaxed idle!)
        dl_1 = resolve_scene_dialogue_state(doc, sc, local_t=1.0, fps=30)
        act_listen = resolve_character_acting(
            v4_doc=doc, scene=sc, ch=sc["characters"][0], char_id="main_character", local_t=1.0,
            base_pose="idle", base_facing="right", base_expression="neutral",
            is_speaking=False, mouth_open=0.0, active_speaker=dl_1.active_speaker, char_positions=cpos,
        )
        self.assertAlmostEqual(act_listen.joint_overrides.get("torso", 0.0), 0.0, places=3)
        # Relaxed idle arms absolute angles (+6/-8) -> arms hang naturally down at sides, NOT hands-on-hips or crossed!
        self.assertAlmostEqual(act_listen.joint_overrides.get("r_arm", 0.0), 6.0, places=2)
        self.assertAlmostEqual(act_listen.joint_overrides.get("r_elbow", 0.0), -8.0, places=2)

        # Measure real rendered hand positions & head angle every frame from 0.0s to 5.9s at 30 FPS
        prev_state: dict[str, tuple[float, tuple[float, float], tuple[float, float]]] = {}
        for fi in range(0, 178, 1):
            lt = fi / 30.0
            dl = resolve_scene_dialogue_state(doc, sc, local_t=lt, fps=30)
            for ch in sc["characters"]:
                cid = ch["id"]
                m_ov = dl.mouth_open_by_char.get(cid, 0.0)
                act = resolve_character_acting(
                    v4_doc=doc, scene=sc, ch=ch, char_id=cid, local_t=lt,
                    base_pose="idle", base_facing=ch["facing"], base_expression="neutral",
                    is_speaking=(m_ov > 0.08), mouth_open=m_ov,
                    active_speaker=dl.active_speaker, char_positions=cpos,
                )
                # Head override strictly <= 8 deg
                head_ov = float(act.joint_overrides.get("head", 0.0))
                self.assertLessEqual(abs(head_ov), 8.05, f"{cid} head={head_ov:.2f} > 8 deg at t={lt:.2f}s")

                # Check rendered anchors at key windows around t=2.3s (1.8..2.9s) and t=4.3s (3.9..4.9s)
                if (1.8 <= lt <= 2.95) or (3.85 <= lt <= 4.95):
                    im = character.draw_character(
                        char_id=cid, pose=act.pose, t=lt, position=(400.0, 620.0), scale=1.0,
                        facing=act.facing, expression=act.expression,
                        prev_pose=act.prev_pose, pose_blend=act.pose_blend,
                        mouth_open_override=m_ov, joint_overrides=act.joint_overrides,
                        idle_config=act.idle_config,
                    )
                    anc = character.get_character_world_anchors(im, (400.0, 620.0))
                    rh = anc.get("r_hand", (400.0, 500.0))
                    lh = anc.get("l_hand", (400.0, 500.0))
                    if cid in prev_state and abs(lt - prev_state[cid][3]) < 0.05:
                        p_head, p_rh, p_lh, _ = prev_state[cid]
                        d_head = abs(head_ov - p_head)
                        d_rh = math.hypot(rh[0] - p_rh[0], rh[1] - p_rh[1])
                        d_lh = math.hypot(lh[0] - p_lh[0], lh[1] - p_lh[1])
                        self.assertLessEqual(d_head, 2.5, f"{cid} head jumped {d_head:.2f} deg at t={lt:.2f}s")
                        self.assertLessEqual(d_rh, 16.0, f"{cid} r_hand jumped {d_rh:.1f} px at t={lt:.2f}s")
                        self.assertLessEqual(d_lh, 16.0, f"{cid} l_hand jumped {d_lh:.1f} px at t={lt:.2f}s")
                    prev_state[cid] = (head_ov, rh, lh, lt)


if __name__ == "__main__":
    unittest.main()

