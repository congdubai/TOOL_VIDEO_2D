"""V8 Cinematic Vector FX Engine: TEST 01 - TEST 13 + API & Validator Tests."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import export_v4_json_schema, validate_v4_document
from v8.camera_parallax import CAMERA_MODES_V8, compute_parallax_offset, compute_v8_camera_box
from v8.cues import compile_scene_cues, resolve_cue_time
from v8.environment_fx import ENVIRONMENT_EFFECT_TYPES, render_environment_effect
from v8.lighting_shadow import LIGHT_TYPES, SHADOW_TYPES, apply_dynamic_lighting, render_dynamic_shadows_layer
from v8.motion_graphics import MOTION_GRAPHIC_TYPES, render_motion_graphics_layer
from v8.object_fx import OBJECT_EFFECT_TYPES, apply_patch_object_fx, evaluate_object_fx
from v8.post_processing import COLOR_PRESETS, apply_cinematic_post_processing
from v8.quality import QUALITY_PROFILES, resolve_quality_profile
from v8.sfx_engine import SFX_TYPES, render_scene_sfx_track, synthesize_sfx_mono
from v8.transitions import TRANSITION_TYPES, apply_v8_transition


class _DummyAnimator:
    def _apply_post_processing(self, arr, rng):
        return arr


def _make_base_doc(scenes: list[dict], quality: str = "preview") -> dict:
    return {
        "title": "V8 Cinematic FX Test",
        "schema_version": "8.0",
        "quality_settings": {"preset": quality},
        "style": {"theme": "studio_clean", "outline_width": 2.0},
        "characters": [
            {
                "id": "hero",
                "name": "Hero",
                "role": "hero",
                "appearance": {"hair_style": "short", "shirt_color": "#3b82f6", "pants_color": "#1e293b"},
            }
        ],
        "scenes": scenes,
    }


def _render_single_frame(doc: dict, t_local: float = 0.5, w: int = 320, h: int = 180) -> np.ndarray:
    sc = doc["scenes"][0]
    dur = max(0.01, float(sc.get("end", 3.0)) - float(sc.get("start", 0.0)))
    u = max(0.0, min(1.0, t_local / dur))
    rng = np.random.default_rng(42)
    return render_v4_scene_frame(doc, sc, None, w, h, t_local, t_local, u, rng)


class TestV8CinematicFX(unittest.TestCase):
    def test_01_bedroom_night_phone_light(self) -> None:
        doc = _make_base_doc([
            {
                "id": "s01_bedroom",
                "start": 0.0,
                "end": 3.0,
                "template": "bedroom_night",
                "characters": [{"id": "hero", "x": 0.5, "y": 0.78, "pose": "idle"}],
                "objects": [
                    {"id": "phone", "type": "rounded_rect", "x": 0.54, "y": 0.62, "w": 0.04, "h": 0.07, "fill": "#1e293b"},
                ],
                "lighting": [
                    {"type": "ambient_light", "color": "#0f172a", "intensity": 0.45},
                    {"type": "screen_light", "target_id": "phone", "color": "#38bdf8", "intensity": 0.9, "radius": 0.35},
                ],
                "shadows": [{"type": "soft_shadow", "intensity": 0.5}],
                "post_processing": {"preset": "dark_moody", "vignette": 0.35},
            }
        ])
        rep = validate_v4_document(doc)
        self.assertEqual(len(rep.errors), 0, rep.errors)
        frame = _render_single_frame(doc, 0.8)
        self.assertEqual(frame.shape, (180, 320, 3))
        self.assertGreater(float(frame.std()), 5.0)

    def test_02_office_window_sunlight_and_dust(self) -> None:
        doc = _make_base_doc([
            {
                "id": "s02_office",
                "start": 0.0,
                "end": 4.0,
                "template": "office_desk",
                "characters": [{"id": "hero", "x": 0.45, "y": 0.82, "pose": "idle"}],
                "lighting": [
                    {"type": "window_light", "x": 0.82, "y": 0.25, "color": "#fef08a", "intensity": 0.85, "radius": 0.6},
                    {"type": "god_rays", "x": 0.82, "y": 0.15, "color": "#fde68a", "intensity": 0.55, "radius": 0.7},
                ],
                "effects": [
                    {"type": "dust", "intensity": 0.8, "density": 1.0, "region": [0.45, 0.1, 0.95, 0.85], "seed": 7}
                ],
            }
        ])
        rep = validate_v4_document(doc)
        self.assertEqual(len(rep.errors), 0, rep.errors)
        f1 = _render_single_frame(doc, 0.5)
        f2 = _render_single_frame(doc, 0.5)
        self.assertTrue(np.array_equal(f1, f2), "Deterministic seed must produce identical preview/render frames")

    def test_03_outdoor_rain_masked_outside_indoor_warm_lamp(self) -> None:
        doc = _make_base_doc([
            {
                "id": "s03_window_rain",
                "start": 0.0,
                "end": 4.0,
                "template": "room_living",
                "characters": [{"id": "hero", "x": 0.35, "y": 0.82, "pose": "idle"}],
                "effects": [
                    {
                        "type": "rain",
                        "intensity": 0.9,
                        "density": 1.2,
                        "z_index": 20,
                        "region": [0.65, 0.10, 0.92, 0.55],
                        "seed": 99,
                    }
                ],
                "lighting": [
                    {"type": "point_light", "x": 0.30, "y": 0.45, "color": "#f59e0b", "intensity": 0.85, "radius": 0.45}
                ],
            }
        ])
        ef_layer = render_environment_effect(doc["scenes"][0]["effects"][0], 320, 180, 1.0, 4.0)
        self.assertIsNotNone(ef_layer)
        arr = np.asarray(ef_layer)
        # Left indoor region (x < 100) must have zero rain alpha
        self.assertEqual(int(arr[:, :100, 3].max()), 0)
        frame = _render_single_frame(doc, 1.0)
        self.assertEqual(frame.shape, (180, 320, 3))

    def test_04_walking_dynamic_shadow_and_parallax(self) -> None:
        doc = _make_base_doc([
            {
                "id": "s04_walk",
                "start": 0.0,
                "end": 4.0,
                "template": "park_day",
                "characters": [
                    {
                        "id": "hero",
                        "position": [0.2, 0.84],
                        "move_to": [0.8, 0.84],
                        "pose": "walking",
                    }
                ],
                "objects": [
                    {"id": "bg_cloud", "type": "cloud", "x": 0.5, "y": 0.2, "parallax_factor": 0.35},
                ],
                "shadows": [
                    {"type": "dynamic_character_shadow", "intensity": 0.55},
                    {"type": "contact_shadow", "intensity": 0.5},
                ],
                "camera_effects": {"mode": "follow_target", "target_id": "hero", "zoom": 1.25},
            }
        ])
        f_a = _render_single_frame(doc, 0.5)
        f_b = _render_single_frame(doc, 2.5)
        self.assertFalse(np.array_equal(f_a, f_b))
        dx, dy = compute_parallax_offset((20, 10, 260, 150), 0.35, 320, 180)
        self.assertNotEqual((dx, dy), (0.0, 0.0))

    def test_05_glowing_brain_dopamine_kinetic_typography(self) -> None:
        doc = _make_base_doc([
            {
                "id": "s05_brain",
                "start": 0.0,
                "end": 4.0,
                "template": "studio_clean",
                "objects": [
                    {
                        "id": "brain",
                        "type": "circle",
                        "x": 0.5,
                        "y": 0.45,
                        "fill": "#f472b6",
                        "object_effects": [{"type": "glowing"}, {"type": "pulsing", "intensity": 1.2}],
                    }
                ],
                "effects": [
                    {"type": "sparkle", "target_id": "brain", "intensity": 0.9, "seed": 5},
                    {"type": "floating_particles", "target_id": "brain", "intensity": 0.7, "seed": 8},
                ],
                "lighting": [
                    {"type": "point_light", "target_id": "brain", "color": "#ec4899", "intensity": 0.8, "radius": 0.4}
                ],
                "motion_graphics": [
                    {"type": "kinetic_typography", "text": "DOPAMINE LOOP", "start_t": 0.2, "duration": 2.5}
                ],
            }
        ])
        rep = validate_v4_document(doc)
        self.assertEqual(len(rep.errors), 0, rep.errors)
        frame = _render_single_frame(doc, 1.2)
        self.assertEqual(frame.shape, (180, 320, 3))

    def test_06_split_screen_before_after(self) -> None:
        mg = [{"type": "before_after", "left_label": "BEFORE", "right_label": "AFTER", "start_t": 0.0, "duration": 3.0}]
        layer = render_motion_graphics_layer(mg, 320, 180, 1.0, 3.0)
        self.assertIsNotNone(layer)
        self.assertGreater(int(np.asarray(layer)[:, :, 3].max()), 0)

    def test_07_all_24_transitions(self) -> None:
        self.assertEqual(len(TRANSITION_TYPES), 24)
        a = np.full((180, 320, 3), 30, dtype=np.uint8)
        b = np.full((180, 320, 3), 220, dtype=np.uint8)
        for tr_name in TRANSITION_TYPES:
            mid = apply_v8_transition(a, b, {"type": tr_name}, 0.5)
            self.assertEqual(mid.shape, (180, 320, 3))
            self.assertEqual(mid.dtype, np.uint8)

    def test_08_all_15_camera_modes(self) -> None:
        self.assertEqual(len(CAMERA_MODES_V8), 15)
        for mode in CAMERA_MODES_V8:
            box = compute_v8_camera_box(
                {"mode": mode, "target_id": "hero", "zoom": 1.25},
                {"hero": (640.0, 360.0)},
                {},
                0.5,
                1.0,
                1280,
                720,
            )
            self.assertIsNotNone(box, f"Camera mode {mode} returned None")
            x0, y0, x1, y1 = box
            self.assertLess(x0, x1)
            self.assertLess(y0, y1)

    def test_09_all_38_motion_graphics(self) -> None:
        self.assertEqual(len(MOTION_GRAPHIC_TYPES), 38)
        for mg_type in MOTION_GRAPHIC_TYPES:
            layer = render_motion_graphics_layer(
                [{"type": mg_type, "text": "TEST", "title": "Title", "values": [10, 30, 60, 45], "start_t": 0.0, "duration": 2.0}],
                320,
                180,
                0.8,
                2.0,
            )
            self.assertIsNotNone(layer, f"Motion graphic {mg_type} returned None")
            self.assertGreater(int(np.asarray(layer)[:, :, 3].max()), 0, f"Motion graphic {mg_type} drew empty layer")

    def test_10_audio_sfx_sync_and_narration_cues(self) -> None:
        self.assertEqual(len(SFX_TYPES), 26)
        for sfx_t in SFX_TYPES:
            wave = synthesize_sfx_mono(sfx_t, duration=0.15, sample_rate=16000)
            self.assertGreater(len(wave), 0)
            self.assertLessEqual(float(np.max(np.abs(wave))), 1.0)

        tl = {
            "segments": [
                {
                    "id": "seg_1",
                    "start": 1.0,
                    "end": 3.5,
                    "text": "Your brain releases dopamine fast.",
                    "words": [{"word": "dopamine", "start": 2.2, "end": 2.6}],
                }
            ]
        }
        scene = {
            "id": "s10_sync",
            "start": 0.0,
            "end": 4.0,
            "animation_cues": [
                {"at": {"word": "dopamine"}, "effect": {"type": "pop_label", "text": "DOPAMINE"}, "sfx": {"type": "pop", "volume": 0.7}},
                {"at": {"sentence_id": "seg_1"}, "effect": {"type": "highlight_box", "x": 0.5, "y": 0.5}},
            ],
            "audio_effects": [{"type": "whoosh", "start_t": 0.2, "volume": 0.6}],
        }
        mg_cues, warns = compile_scene_cues(scene, tl)
        self.assertEqual(len(warns), 0)
        self.assertAlmostEqual(mg_cues[0]["start_t"], 2.2, places=2)
        self.assertAlmostEqual(mg_cues[1]["start_t"], 1.0, places=2)

        with tempfile.TemporaryDirectory() as tmp:
            import wave
            narr_wav = Path(tmp) / "narr.wav"
            mixed_wav = Path(tmp) / "mixed.wav"
            narr = np.zeros(4 * 24000, dtype=np.int16)
            narr[24000:48000] = 6000
            with wave.open(str(narr_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(24000)
                wf.writeframes(narr.tobytes())
            sfx_wav = Path(tmp) / "sfx.wav"
            out = render_scene_sfx_track(
                [{"type": "chime", "start_t": 1.2, "volume": 0.8}],
                total_duration=4.0,
                out_wav=sfx_wav,
                sample_rate=24000,
                narration_wav=narr_wav,
                mixed_out_wav=mixed_wav,
            )
            self.assertTrue(sfx_wav.exists())
            self.assertTrue(mixed_wav.exists())
            self.assertEqual(out, sfx_wav)

    def test_11_object_fx_33_types_dissolve_reveal_squash(self) -> None:
        self.assertEqual(len(OBJECT_EFFECT_TYPES), 33)
        for oet in OBJECT_EFFECT_TYPES:
            st = evaluate_object_fx([{"type": oet, "start_t": 0.0, "duration": 1.0}], local_t=0.45, scene_dur=2.0)
            self.assertIn("opacity", st)

        patch = Image.new("RGBA", (64, 64), (255, 80, 80, 255))
        rev_st = evaluate_object_fx([{"type": "mask_reveal", "start_t": 0.0, "duration": 1.0}], local_t=0.5, scene_dur=2.0)
        rev_img = apply_patch_object_fx(patch, rev_st)
        self.assertEqual(int(np.asarray(rev_img)[:, 58, 3].max()), 0)

        dis_st = evaluate_object_fx([{"type": "particle_dissolve", "start_t": 0.0, "duration": 1.0}], local_t=0.5, scene_dur=2.0)
        dis_img = apply_patch_object_fx(patch, dis_st, seed=12)
        alpha_sum = int(np.asarray(dis_img)[:, :, 3].sum())
        self.assertGreater(alpha_sum, 0)
        self.assertLess(alpha_sum, 64 * 64 * 255)

    def test_12_science_explainer_60s_and_quality_presets(self) -> None:
        scenes = []
        presets = ["clean_explainer", "cinematic_warm", "dark_moody", "documentary"]
        for i in range(6):
            scenes.append({
                "id": f"sci_{i+1:02d}",
                "start": float(i * 10),
                "end": float((i + 1) * 10),
                "template": "studio_clean",
                "characters": [{"id": "hero", "x": 0.35, "y": 0.82, "pose": "idle"}],
                "effects": [{"type": "floating_particles", "intensity": 0.5, "seed": i + 1}],
                "lighting": [{"type": "point_light", "x": 0.5, "y": 0.4, "color": "#60a5fa", "intensity": 0.7, "radius": 0.5}],
                "shadows": [{"type": "contact_shadow", "intensity": 0.45}],
                "post_processing": {"preset": presets[i % len(presets)]},
                "motion_graphics": [{"type": "chapter_title", "title": f"Part {i+1}", "start_t": 0.5, "duration": 3.0}],
                "transition": {"type": "crossfade", "duration": 0.5},
            })
        doc = _make_base_doc(scenes, quality="standard")
        rep = validate_v4_document(doc)
        self.assertEqual(len(rep.errors), 0, rep.errors)
        self.assertEqual(len(COLOR_PRESETS), 12)
        for qname in QUALITY_PROFILES:
            qp = resolve_quality_profile({"quality_settings": {"preset": qname}}, scenes[0])
            self.assertEqual(qp.name, qname)

    def test_13_v7_backward_compatibility_regression(self) -> None:
        v7_doc = {
            "title": "V7 Regression Test",
            "schema_version": "7.0",
            "style": {"theme": "studio_clean"},
            "characters": [{"id": "hero", "name": "Hero", "role": "hero"}],
            "scenes": [
                {
                    "id": "v7_s01",
                    "start": 0.0,
                    "end": 3.0,
                    "template": "room_living",
                    "characters": [{"id": "hero", "x": 0.5, "y": 0.82, "pose": "idle"}],
                }
            ],
        }
        rep = validate_v4_document(v7_doc)
        self.assertEqual(len(rep.errors), 0, rep.errors)
        frame = _render_single_frame(v7_doc, 0.5)
        self.assertEqual(frame.shape, (180, 320, 3))

    def test_all_22_env_fx_15_lights_7_shadows_and_validator(self) -> None:
        self.assertGreaterEqual(len(ENVIRONMENT_EFFECT_TYPES), 22)
        self.assertEqual(len(LIGHT_TYPES), 15)
        self.assertEqual(len(SHADOW_TYPES), 7)
        for ef in ENVIRONMENT_EFFECT_TYPES:
            im = render_environment_effect({"type": ef, "intensity": 0.8, "seed": 3}, 160, 90, 0.5, 2.0)
            self.assertIsNotNone(im)
        base = Image.new("RGBA", (160, 90), (40, 50, 60, 255))
        for lt in LIGHT_TYPES:
            lit = apply_dynamic_lighting(base, [{"type": lt, "x": 0.5, "y": 0.5, "intensity": 0.8, "radius": 0.5}], 160, 90, 0.5, 2.0)
            self.assertEqual(lit.size, (160, 90))
        sh = render_dynamic_shadows_layer(
            [{"type": s, "x": 0.5, "y": 0.8} for s in SHADOW_TYPES],
            [{"id": "hero", "foot_xy": (80.0, 72.0), "scale": 1.0}],
            160,
            90,
        )
        self.assertIsNotNone(sh)

        # Validator catches invalid V8 type
        bad_doc = _make_base_doc([
            {
                "id": "bad",
                "start": 0.0,
                "end": 2.0,
                "effects": [{"type": "nonexistent_fx_999", "target_id": "missing_char"}],
            }
        ])
        bad_rep = validate_v4_document(bad_doc)
        self.assertTrue(any(e.field == "effects.type" for e in bad_rep.errors))
        self.assertTrue(any(w.field == "effects.target_id" for w in bad_rep.warnings))

        schema_path = export_v4_json_schema()
        schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
        self.assertEqual(schema.get("version"), "8.0")

    def test_api_v8_catalog_and_preview_endpoints(self) -> None:
        from fastapi.testclient import TestClient
        import api_server

        client = TestClient(api_server.app)
        cat = client.get("/api/v8/fx/catalog")
        self.assertEqual(cat.status_code, 200)
        data = cat.json()
        self.assertGreaterEqual(len(data["groups"]["Environment"]), 22)
        self.assertEqual(len(data["groups"]["Transition"]), 24)
        self.assertEqual(len(data["groups"]["Motion Graphics"]), 38)

        prev = client.post(
            "/api/v8/fx/preview",
            json={
                "group": "Environment",
                "type": "rain",
                "intensity": 0.8,
                "time_sec": 0.8,
                "quality": "preview",
            },
        )
        self.assertEqual(prev.status_code, 200)
        pj = prev.json()
        self.assertTrue(pj["ok"])
        self.assertEqual(pj["kind"], "image")
        self.assertGreater(len(pj["image_base64"]), 100)

        prev_sfx = client.post(
            "/api/v8/fx/preview",
            json={"group": "Audio SFX", "type": "whoosh", "intensity": 0.8},
        )
        self.assertEqual(prev_sfx.status_code, 200)
        self.assertEqual(prev_sfx.json()["kind"], "audio")

    def test_api_upload_audio_and_render_has_audio_stream(self) -> None:
        import io
        import subprocess
        import time
        import wave
        from fastapi.testclient import TestClient
        import api_server

        buf = io.BytesIO()
        samples = (np.sin(2.0 * np.pi * 440.0 * np.arange(24000) / 24000.0) * 12000).astype(np.int16)
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(samples.tobytes())

        client = TestClient(api_server.app)
        up = client.post("/api/upload-audio?filename=test_unit_voice.wav", content=buf.getvalue())
        self.assertEqual(up.status_code, 200)
        audio_rel = up.json()["audio_path"]

        doc = _make_base_doc([
            {
                "id": "s_aud",
                "start": 0.0,
                "end": 1.0,
                "template": "studio_clean",
                "characters": [{"id": "hero", "position": [0.5, 0.82], "pose": "idle"}],
            }
        ], quality="preview")
        doc["title"] = "Unit Audio Mux Check"
        doc["resolution"] = "640x360"
        doc["fps"] = 12
        doc["audio"] = audio_rel

        r = client.post("/api/render", json={"timeline": doc})
        self.assertEqual(r.status_code, 200, r.text)
        job_id = r.json()["job_id"]
        for _ in range(60):
            st = client.get(f"/api/render/{job_id}").json()
            if st["status"] in ("done", "error"):
                break
            time.sleep(0.2)
        self.assertEqual(st["status"], "done", st)
        mp4_path = ROOT / "output" / "Unit Audio Mux Check.mp4"
        self.assertTrue(mp4_path.exists())
        probe = subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type,codec_name", "-of", "default=noprint_wrappers=1", str(mp4_path)],
            text=True,
        )
        self.assertIn("codec_type=audio", probe)
        mp4_path.unlink(missing_ok=True)
        (ROOT / audio_rel).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
