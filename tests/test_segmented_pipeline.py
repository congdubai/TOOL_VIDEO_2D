"""Unit & Integration Tests cho Segmented JSON Generation & Project Pipeline (20+ test cases)."""
from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path

import numpy as np

from pipeline.context_package import build_segment_context_package, format_context_prompt_markdown
from pipeline.continuity import default_character_registry, extract_continuity_state
from pipeline.merger import MergeError, merge_project_segments
from pipeline.models import ContinuityState, SegmentMetadata, SegmentStatus, SegmentedProject, TimelineCue, global_to_scene_local, global_to_segment_local, segment_local_to_global, segmented_projects_root, time_to_frame_range
from pipeline.planner import parse_master_timeline, plan_segments
from pipeline.validator import validate_segment_json
from v4.runner import _build_v4_backgrounds
from v4.scene_graph import render_v4_scene_frame
from v4.schema_v4 import validate_v4_document


def _mk_scene(sid: str, start: float, end: float, pose: str = "idle", bg: str = "living_room", obj_id: str | None = None, asset_id: str | None = None) -> dict:
    objs = []
    if obj_id:
        o = {"id": obj_id, "type": "svg" if asset_id else "vector_prop", "x": 0.5, "y": 0.85}
        if asset_id:
            o["asset_id"] = asset_id
        else:
            o["prop_kind"] = "vector_sofa"
        objs.append(o)
    return {
        "id": sid,
        "start": start,
        "end": end,
        "background": {"template": bg, "time_of_day": "day"},
        "objects": objs,
        "characters": [{"id": "main_character", "pose": pose, "facing": "right", "x": 0.5, "y": 0.85}],
    }


class TestSegmentedPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.test_pid = "_ut_seg_pipeline"
        pdir = segmented_projects_root() / self.test_pid
        if pdir.exists():
            shutil.rmtree(pdir)

    def tearDown(self) -> None:
        pdir = segmented_projects_root() / self.test_pid
        if pdir.exists():
            shutil.rmtree(pdir)

    def _new_project(self, cues: list[TimelineCue], total_dur: float) -> SegmentedProject:
        proj = SegmentedProject(
            project_id=self.test_pid,
            title="Test Segmented Video",
            total_duration=total_dur,
            master_timeline=cues,
            character_registry=default_character_registry(),
            shared_assets={
                "shared_icon": {"type": "svg", "svg": "<svg viewBox='0 0 40 40'><circle cx='20' cy='20' r='15' fill='#3B82F6'/></svg>"}
            },
        )
        proj.save()
        return proj

    def _save_seg(self, proj: SegmentedProject, seg: SegmentMetadata, doc: dict) -> None:
        rel = f"segments/{seg.segment_id}.json"
        (proj.project_dir / rel).write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        seg.json_path = rel
        seg.scene_count = len(doc.get("scenes") or [])
        seg.continuity_out = ContinuityState.from_dict(extract_continuity_state(doc))
        proj.save()

    # 1. Import & validate legacy non-segmented JSON
    def test_01_legacy_non_segmented_json_compatibility(self) -> None:
        legacy_path = Path(__file__).resolve().parents[1] / "demos" / "v9_13_quality_test.json"
        doc = json.loads(legacy_path.read_text(encoding="utf-8"))
        rep = validate_v4_document(doc)
        self.assertTrue(rep.ok, rep.summary_text())

    # 2. Split video into two segments
    def test_02_split_two_segments(self) -> None:
        cues = [TimelineCue(i, i * 10.0, (i + 1) * 10.0, f"Cau {i+1}.") for i in range(6)]
        segs = plan_segments(cues, total_duration=60.0, mode="fixed", target_duration=30.0, fps=30)
        self.assertEqual(len(segs), 2)
        self.assertEqual((segs[0].start, segs[0].end), (0.0, 30.0))
        self.assertEqual((segs[1].start, segs[1].end), (30.0, 60.0))

    # 3. Split video into multiple segments of varying durations (smart & manual)
    def test_03_split_multiple_varying_durations(self) -> None:
        cues = [TimelineCue(i, i * 15.0, (i + 1) * 15.0, f"Cau {i+1}.") for i in range(10)]
        segs = plan_segments(cues, total_duration=150.0, mode="manual", cut_points=[35.0, 105.0], fps=30)
        self.assertEqual([s.duration for s in segs], [35.0, 70.0, 45.0])

    # 4. Merge segments imported out of order
    def test_04_merge_out_of_order_segments(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A."), TimelineCue(1, 10.0, 20.0, "B.")]
        proj = self._new_project(cues, 20.0)
        proj.segments = plan_segments(cues, total_duration=20.0, mode="fixed", target_duration=10.0)
        # Nhập part_002 trước, part_001 sau và đảo thứ tự list
        self._save_seg(proj, proj.segments[1], {"schema_version": "8.0", "scenes": [_mk_scene("p02_s1", 10.0, 20.0)]})
        self._save_seg(proj, proj.segments[0], {"schema_version": "8.0", "scenes": [_mk_scene("p01_s1", 0.0, 10.0)]})
        proj.segments = [proj.segments[1], proj.segments[0]]
        proj.save()
        master = merge_project_segments(proj, strict=True)
        self.assertEqual([s["id"] for s in master["scenes"]], ["p01_s1", "p02_s1"])

    # 5. Detect missing segment
    def test_05_detect_missing_segment(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A."), TimelineCue(1, 10.0, 20.0, "B.")]
        proj = self._new_project(cues, 20.0)
        proj.segments = plan_segments(cues, total_duration=20.0, mode="fixed", target_duration=10.0)
        self._save_seg(proj, proj.segments[0], {"schema_version": "8.0", "scenes": [_mk_scene("p01_s1", 0.0, 10.0)]})
        with self.assertRaises(MergeError):
            merge_project_segments(proj, strict=True)

    # 6. Detect overlapping timeline
    def test_06_detect_overlapping_timeline(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A.")]
        proj = self._new_project(cues, 10.0)
        proj.segments = [SegmentMetadata("part_001", 1, 0.0, 10.0, 0, 300, cues=cues)]
        bad_doc = {"schema_version": "8.0", "scenes": [_mk_scene("s1", 0.0, 6.0), _mk_scene("s2", 5.0, 10.0)]}
        rep = validate_segment_json(proj, "part_001", bad_doc)
        self.assertFalse(rep.ok)

    # 7. Detect gapped/discontinuous timeline
    def test_07_detect_timeline_gap(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A.")]
        proj = self._new_project(cues, 10.0)
        proj.segments = [SegmentMetadata("part_001", 1, 0.0, 10.0, 0, 300, cues=cues)]
        gap_doc = {"schema_version": "8.0", "scenes": [_mk_scene("s1", 0.0, 4.0), _mk_scene("s2", 6.0, 10.0)]}
        rep = validate_segment_json(proj, "part_001", gap_doc)
        self.assertFalse(rep.ok)
        self.assertTrue(any(e["field"] == "timeline.gap" for e in rep.errors))

    # 8. Detect duplicate IDs across segments
    def test_08_detect_duplicate_ids_across_segments(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A."), TimelineCue(1, 10.0, 20.0, "B.")]
        proj = self._new_project(cues, 20.0)
        proj.segments = plan_segments(cues, total_duration=20.0, mode="fixed", target_duration=10.0)
        self._save_seg(proj, proj.segments[0], {"schema_version": "8.0", "scenes": [_mk_scene("dup_scene", 0.0, 10.0)]})
        rep2 = validate_segment_json(proj, "part_002", {"schema_version": "8.0", "scenes": [_mk_scene("dup_scene", 10.0, 20.0)]})
        self.assertFalse(rep2.ok)
        self.assertTrue(any(e["field"] == "duplicate_scene_id" for e in rep2.errors))

    # 9. Detect missing asset_id
    def test_09_detect_missing_asset(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A.")]
        proj = self._new_project(cues, 10.0)
        proj.segments = [SegmentMetadata("part_001", 1, 0.0, 10.0, 0, 300, cues=cues)]
        doc = {"schema_version": "8.0", "scenes": [_mk_scene("s1", 0.0, 10.0, obj_id="o1", asset_id="nonexistent_asset")]}
        rep = validate_segment_json(proj, "part_001", doc)
        self.assertFalse(rep.ok)
        self.assertTrue(any(e["field"] == "asset_id" for e in rep.errors))

    # 10. Shared assets reuse & conflict detection
    def test_10_shared_assets_reuse_and_conflict(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A.")]
        proj = self._new_project(cues, 10.0)
        proj.segments = [SegmentMetadata("part_001", 1, 0.0, 10.0, 0, 300, cues=cues)]
        ok_doc = {"schema_version": "8.0", "scenes": [_mk_scene("s1", 0.0, 10.0, obj_id="o1", asset_id="shared_icon")]}
        self.assertTrue(validate_segment_json(proj, "part_001", ok_doc).ok)
        conflict_doc = {
            "schema_version": "8.0",
            "assets": {"shared_icon": {"type": "svg", "svg": "<svg viewBox='0 0 10 10'/>"}},
            "scenes": [_mk_scene("s1", 0.0, 10.0, obj_id="o1", asset_id="shared_icon")],
        }
        rep_c = validate_segment_json(proj, "part_001", conflict_doc)
        self.assertFalse(rep_c.ok)
        self.assertTrue(any(e["field"] == "shared_assets.conflict" for e in rep_c.errors))

    # 11. Global Time <-> Local Time conversion
    def test_11_time_conversions(self) -> None:
        self.assertEqual(global_to_segment_local(125.5, 120.0), 5.5)
        self.assertEqual(segment_local_to_global(5.5, 120.0), 125.5)
        self.assertEqual(global_to_scene_local(128.25, 125.0), 3.25)

    # 12. No double offset when merging segment_local vs global
    def test_12_no_double_offset(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A."), TimelineCue(1, 10.0, 20.0, "B.")]
        proj = self._new_project(cues, 20.0)
        proj.segments = plan_segments(cues, total_duration=20.0, mode="fixed", target_duration=10.0)
        self._save_seg(proj, proj.segments[0], {"schema_version": "8.0", "scenes": [_mk_scene("p01_s1", 0.0, 10.0)]})
        self._save_seg(proj, proj.segments[1], {"schema_version": "8.0", "time_mode": "segment_local", "scenes": [_mk_scene("p02_s1", 0.0, 10.0)]})
        master = merge_project_segments(proj, strict=True)
        self.assertEqual((master["scenes"][1]["start"], master["scenes"][1]["end"]), (10.0, 20.0))

    # 13 & 14. Replace existing segment without altering other segments
    def test_13_14_replace_segment_preserves_others(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A."), TimelineCue(1, 10.0, 20.0, "B.")]
        proj = self._new_project(cues, 20.0)
        proj.segments = plan_segments(cues, total_duration=20.0, mode="fixed", target_duration=10.0)
        self._save_seg(proj, proj.segments[0], {"schema_version": "8.0", "scenes": [_mk_scene("p01_s1", 0.0, 10.0, pose="idle")]})
        self._save_seg(proj, proj.segments[1], {"schema_version": "8.0", "scenes": [_mk_scene("p02_s1", 10.0, 20.0, pose="waving")]})
        # Replace part_001
        self._save_seg(proj, proj.segments[0], {"schema_version": "8.0", "scenes": [_mk_scene("p01_s1", 0.0, 10.0, pose="thinking")]})
        master = merge_project_segments(proj, strict=True)
        self.assertEqual(master["scenes"][0]["characters"][0]["pose"], "thinking")
        self.assertEqual(master["scenes"][1]["characters"][0]["pose"], "waving")

    # 15. Merged Master JSON is engine-compatible & renders frame
    def test_15_merged_master_renders_frame(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A."), TimelineCue(1, 10.0, 20.0, "B.")]
        proj = self._new_project(cues, 20.0)
        proj.segments = plan_segments(cues, total_duration=20.0, mode="fixed", target_duration=10.0)
        self._save_seg(proj, proj.segments[0], {"schema_version": "8.0", "scenes": [_mk_scene("p01_s1", 0.0, 10.0, obj_id="p01_o1", asset_id="shared_icon")]})
        self._save_seg(proj, proj.segments[1], {"schema_version": "8.0", "scenes": [_mk_scene("p02_s1", 10.0, 20.0)]})
        master = merge_project_segments(proj, strict=True)
        bg_map = _build_v4_backgrounds(master, 640, 360, regen=False)
        fr = render_v4_scene_frame(master, master["scenes"][0], bg_map.get(0), 640, 360, 1.0, 1.0, 0.2, np.random.default_rng(1))
        self.assertEqual(fr.shape, (360, 640, 3))

    # 16. Decimal timestamps & non-overlapping frame ranges
    def test_16_decimal_timestamps_and_frames(self) -> None:
        raw = {"cues": [
            {"start": 0.0, "end": 12.345, "text": "Cau 1."},
            {"start": 12.405, "end": 25.678, "text": "Cau 2."},
        ]}
        cues, td = parse_master_timeline(raw)
        segs = plan_segments(cues, total_duration=td, mode="smart", target_duration=13.0, min_duration=10.0, fps=30)
        self.assertEqual(len(segs), 2)
        self.assertEqual(segs[0].end, segs[1].start)
        self.assertEqual(segs[0].end_frame, segs[1].start_frame)
        sf, ef = time_to_frame_range(0.0, td, 30)
        self.assertEqual(segs[0].start_frame, sf)
        self.assertEqual(segs[-1].end_frame, ef)

    # 17. Continuity detection across segment boundary
    def test_17_continuity_detection(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A."), TimelineCue(1, 10.0, 20.0, "B.")]
        proj = self._new_project(cues, 20.0)
        proj.segments = plan_segments(cues, total_duration=20.0, mode="fixed", target_duration=10.0)
        self._save_seg(proj, proj.segments[0], {"schema_version": "8.0", "scenes": [_mk_scene("p01_s1", 0.0, 10.0, pose="idle", bg="bedroom")]})
        rep = validate_segment_json(proj, "part_002", {"schema_version": "8.0", "scenes": [_mk_scene("p02_s1", 10.0, 20.0, pose="running", bg="bedroom")]})
        self.assertTrue(any(w["field"] == "continuity.pose_jump" for w in rep.warnings))

    # 18. Schema & engine version error detection
    def test_18_schema_version_error(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A.")]
        proj = self._new_project(cues, 10.0)
        proj.segments = [SegmentMetadata("part_001", 1, 0.0, 10.0, 0, 300, cues=cues)]
        rep = validate_segment_json(proj, "part_001", {"schema_version": "99.0", "scenes": [_mk_scene("s1", 0.0, 10.0)]})
        self.assertFalse(rep.ok)
        self.assertTrue(any(e["field"] == "schema_version" for e in rep.errors))

    # 19. Context Package contains all required data
    def test_19_context_package_completeness(self) -> None:
        cues = [TimelineCue(0, 0.0, 10.0, "A."), TimelineCue(1, 10.0, 20.0, "B.")]
        proj = self._new_project(cues, 20.0)
        proj.segments = plan_segments(cues, total_duration=20.0, mode="fixed", target_duration=10.0)
        self._save_seg(proj, proj.segments[0], {"schema_version": "8.0", "scenes": [_mk_scene("p01_s1", 0.0, 10.0, pose="thinking")]})
        pkg = build_segment_context_package(proj, "part_002")
        for key in ("project", "global_storyboard", "character_registry", "shared_assets", "segment", "continuity", "namespace", "engine_capabilities", "technical_constraints", "ai_quality_gate"):
            self.assertIn(key, pkg)
        self.assertEqual(pkg["continuity"]["previous_end_state"]["character_poses"].get("main_character"), "thinking")
        md = format_context_prompt_markdown(pkg)
        self.assertIn("part_002", md)
        self.assertIn("p02_", md)


if __name__ == "__main__":
    unittest.main()
