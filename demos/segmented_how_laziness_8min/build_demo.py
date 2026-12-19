"""Demo Project: How Laziness Affects Your Life (8 phút = 480s, 4 segments ~120s).

LƯU Ý DỮ LIỆU:
- Master Timeline 480s dưới đây là dữ liệu fixture mô phỏng phục vụ kiểm thử pipeline phân đoạn dài.
- Không phải file audio TTS thực tế; phần render frame dùng engine vector thật (v4.scene_graph.render_v4_scene_frame).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from pipeline.context_package import build_segment_context_package, format_context_prompt_markdown
from pipeline.continuity import default_character_registry, extract_continuity_state
from pipeline.merger import merge_project_segments
from pipeline.models import ContinuityState, GlobalStoryboard, SegmentStatus, SegmentedProject
from pipeline.planner import parse_master_timeline, plan_segments
from pipeline.validator import validate_master_project, validate_segment_json


def build_8min_fixture_timeline() -> dict:
    # 32 câu, mỗi câu 15s -> tổng đúng 480.0s (8 phút)
    sentences = [
        "Mỗi buổi sáng thức dậy, chiếc giường ấm áp luôn níu chân chúng ta thêm năm phút.",
        "Năm phút đó dần biến thành nửa tiếng lướt điện thoại không mục đích.",
        "Sự lười nhác không đến ầm ĩ mà len lỏi qua những trì hoãn rất nhỏ.",
        "Khi ta chọn việc dễ dàng trước mắt, não bộ nhận được phần thưởng tức thì.",
        "Dopamine nhanh khiến những công việc đòi hỏi nỗ lực trở nên nặng nề.",
        "Ngày thứ nhất trôi qua mà danh sách việc cần làm vẫn còn nguyên.",
        "Sang tuần thứ hai, sự trì hoãn bắt đầu tạo thành thói quen cố định.",
        "Áp lực dồn nén âm thầm tăng lên sau mỗi lần ta nói để ngày mai làm.",
        "Hãy nhìn vào cơ chế sinh học bên trong bộ não khi đối mặt nhiệm vụ khó.",
        "Vùng hạch hạnh nhân phản ứng với sự khó chịu bằng tín hiệu né tránh.",
        "Trong khi đó vỏ não trước trán cần năng lượng để duy trì sự tập trung.",
        "Nếu thiếu kỷ luật nhẹ, phần não cảm xúc sẽ thắng thế hoàn toàn.",
        "Khoảng cách giữa người hành động và người trì hoãn ban đầu rất nhỏ.",
        "Sau một tháng, sự khác biệt mới chỉ là vài trang sách hay vài giờ luyện tập.",
        "Nhưng sau một năm, đường cong tích lũy tạo ra khoảng cách khổng lồ.",
        "Mỗi phần trăm tiến bộ mỗi ngày nhân lên thành kết quả vượt bậc.",
        "Ngược lại, sự buông lỏng lặp lại khiến tự tin sụt giảm từng ngày.",
        "Ta bắt đầu nghi ngờ năng lực của bản thân dù chưa thực sự cố gắng.",
        "Vòng lặp lười nhác gồm bốn bước: chán nản, né tránh, lướt mạng và hối hận.",
        "Càng hối hận ta lại càng mệt mỏi và tìm đến giải trí thụ động.",
        "Để phá vỡ vòng lặp này, không cần thay đổi cả cuộc đời trong một đêm.",
        "Hãy bắt đầu bằng quy tắc hai phút cho bất kỳ việc quan trọng nào.",
        "Đặt điện thoại ra xa tầm tay khi nằm trên giường hoặc ngồi vào bàn.",
        "Chia nhiệm vụ lớn thành bước nhỏ nhất có thể hoàn thành ngay.",
        "Mỗi lần hoàn thành một bước nhỏ, não bộ học lại cảm giác làm chủ.",
        "Ánh sáng buổi sáng và một góc làm việc gọn gàng giảm ma sát khởi đầu.",
        "Bạn không cần chờ cảm hứng mới bắt tay vào hành động.",
        "Hành động nhỏ chính là thứ tạo ra động lực cho hành động tiếp theo.",
        "Sau ba mươi ngày kiên trì, thói quen mới trở thành phản xạ tự nhiên.",
        "Thời gian trôi qua với tất cả mọi người theo cùng một tốc độ.",
        "Điều tạo nên tương lai là những lựa chọn nhỏ bé trong hôm nay.",
        "Bắt đầu ngay từ một việc nhỏ nhất, và đừng để ngày hôm nay trôi qua vô nghĩa.",
    ]
    cues = [
        {"start": i * 15.0, "end": (i + 1) * 15.0, "text": txt}
        for i, txt in enumerate(sentences)
    ]
    return {"duration": 480.0, "is_fixture": True, "cues": cues}


def _make_segment_doc(seg, project_title: str) -> dict:
    # Chia mỗi segment 120s thành 2 scene 60s dùng bối cảnh + asset dùng chung + nhân vật HERO chuẩn
    mid = round(seg.start + seg.duration * 0.5, 6)
    p = f"p{seg.order:02d}_"
    return {
        "schema_version": "8.0",
        "title": f"{project_title} - {seg.segment_id}",
        "resolution": "1920x1080",
        "fps": 30,
        "scenes": [
            {
                "id": f"{p}s01_bedroom",
                "start": seg.start,
                "end": mid,
                "background": {"template": "bedroom", "time_of_day": "night" if seg.order == 1 else "day", "props": ["window_city", "rug"]},
                "objects": [
                    {"id": f"{p}bed_1", "type": "vector_prop", "prop_kind": "vector_bed", "x": 0.50, "y": 0.85, "z_index": 20, "blanket_coverage": "cover_waist"},
                    {"id": f"{p}clock_1", "type": "svg", "asset_id": "shared_clock_badge", "x": 0.82, "y": 0.25, "scale": 1.0, "z_index": 30},
                ],
                "characters": [
                    {"id": "main_character", "pose": "sleeping_on_back" if seg.order == 1 else "lying_with_phone", "facing": "right", "interact_with": f"{p}bed_1", "interaction": "lie_on_bed"},
                ],
                "camera_effects": {"mode": "slow_zoom_in", "zoom": 1.15},
            },
            {
                "id": f"{p}s02_living",
                "start": mid,
                "end": seg.end,
                "transition": "crossfade",
                "reset_continuity": True,
                "background": {"template": "living_room", "time_of_day": "day", "props": ["window_city", "rug"]},
                "objects": [
                    {"id": f"{p}sofa_1", "type": "vector_prop", "prop_kind": "vector_sofa", "x": 0.50, "y": 0.85, "z_index": 20},
                ],
                "characters": [
                    {"id": "main_character", "pose": "sofa_relax", "facing": "right", "interact_with": f"{p}sofa_1", "interaction": "sit_on_sofa"},
                ],
            },
        ],
    }


def main() -> None:
    raw_tl = build_8min_fixture_timeline()
    cues, total_dur = parse_master_timeline(raw_tl)
    proj = SegmentedProject(
        project_id="how_laziness_8min",
        title="How Laziness Affects Your Life",
        total_duration=total_dur,
        master_timeline=cues,
        character_registry=default_character_registry(),
        shared_assets={
            "shared_clock_badge": {
                "type": "svg",
                "svg": "<svg viewBox='0 0 80 80'><circle cx='40' cy='40' r='34' fill='#FFF8E7' stroke='#1E293B' stroke-width='4'/><line x1='40' y1='40' x2='40' y2='18' stroke='#1E293B' stroke-width='4'/><line x1='40' y1='40' x2='56' y2='44' stroke='#E11D48' stroke-width='3'/></svg>",
            }
        },
        storyboard=GlobalStoryboard(
            theme="How Laziness Affects Your Life",
            visual_narrative="Từ thói quen trì hoãn trên giường đến nhận thức khoa học và hành động nhỏ mỗi ngày.",
            key_environments=["bedroom", "living_room", "home_office"],
        ),
    )
    proj.segments = plan_segments(cues, total_duration=total_dur, mode="smart", target_duration=120.0, fps=30)
    proj.save()

    out_dir = Path(__file__).resolve().parent
    (out_dir / "master_timeline_fixture.json").write_text(json.dumps(raw_tl, indent=2, ensure_ascii=False), encoding="utf-8")

    for seg in proj.segments:
        sdoc = _make_segment_doc(seg, proj.title)
        rel = f"segments/{seg.segment_id}.json"
        (proj.project_dir / rel).write_text(json.dumps(sdoc, indent=2, ensure_ascii=False), encoding="utf-8")
        seg.json_path = rel
        seg.scene_count = len(sdoc["scenes"])
        rep = validate_segment_json(proj, seg.segment_id, sdoc)
        assert rep.ok, f"Validation failed for {seg.segment_id}: {rep.errors}"
        seg.status = SegmentStatus.APPROVED.value
        seg.continuity_out = ContinuityState.from_dict(extract_continuity_state(sdoc))
    proj.save()

    pkg = build_segment_context_package(proj, "part_002")
    (out_dir / "sample_context_part_002.json").write_text(json.dumps(pkg, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "sample_prompt_part_002.md").write_text(format_context_prompt_markdown(pkg), encoding="utf-8")

    master_doc = merge_project_segments(proj, strict=True)
    mrep = validate_master_project(proj, master_doc)
    assert mrep.ok, f"Master validation failed: {mrep.errors}"
    print(f"DEMO_OK: segments={len(proj.segments)}, scenes={len(master_doc['scenes'])}, total_duration={proj.total_duration}s")


if __name__ == "__main__":
    main()
