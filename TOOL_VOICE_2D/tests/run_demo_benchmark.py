"""Script kiểm thử tích hợp & benchmark thực tế với VieNeu-TTS v3 Turbo trên examples/caffeine_explainer.txt."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import soundfile as sf

from core.cache_manager import CacheManager
from core.generation_queue import GenerationQueue
from core.gpu_manager import get_system_status
from core.project_manager import ProjectManager
from core.validator import validate_timeline_file
from core.voice_registry import VoiceRegistry
from engines.engine_manager import EngineManager


def main() -> int:
    script_path = ROOT / "examples" / "caffeine_explainer.txt"
    script_text = script_path.read_text(encoding="utf-8")

    em = EngineManager()
    pm = ProjectManager()
    vr = VoiceRegistry()
    cm = CacheManager()
    q = GenerationQueue(
        engine_manager=em,
        project_manager=pm,
        voice_registry=vr,
        cache_manager=cm,
    )

    t_load0 = time.perf_counter()
    em.ensure_loaded("vieneu_v3turbo", device="cuda")
    t_load = round(time.perf_counter() - t_load0, 2)
    sys_after_load = get_system_status()

    proj = pm.create_project(
        project_name="Caffeine Explainer",
        project_id="caffeine_explainer",
        voice_id="Xuân Vĩnh",
        engine="vieneu_v3turbo",
        sample_rate=48000,
        script_with_emotions=script_text,
    )
    print(f"[PROJECT] Đã tạo {proj['project_id']} với {len(proj['sentences'])} câu.")

    t_gen0 = time.perf_counter()
    q.start_job(project_id="caffeine_explainer", force_regenerate=True, device="cuda")
    while q.state.running:
        time.sleep(0.5)
    t_gen = round(time.perf_counter() - t_gen0, 2)
    sys_after_infer = get_system_status()

    print(f"[QUEUE] Hoàn tất: {q.state.completed}/{q.state.total}, lỗi: {q.state.failed}, elapsed={t_gen}s")
    if q.state.failed > 0:
        print("[LỖI]", q.state.last_error)
        return 1

    export_info = pm.build_and_export_all("caffeine_explainer", export_mp3=True)
    tl_errors = validate_timeline_file(Path(export_info["timeline_json"]))
    assert not tl_errors, f"Timeline không hợp lệ: {tl_errors}"

    wav_info = sf.info(export_info["narration_wav"])
    assert wav_info.frames == export_info["total_samples"], "Số samples WAV không khớp timeline!"

    # Kiểm thử tạo lại riêng 1 câu (sentence_002) và tính lại timeline
    q.start_job(project_id="caffeine_explainer", sentence_ids=["sentence_002"], force_regenerate=True, device="cuda")
    while q.state.running:
        time.sleep(0.3)
    export_info2 = pm.build_and_export_all("caffeine_explainer", export_mp3=True)

    sys_after_unload = em.unload_all()

    audio_dur = export_info2["duration"]
    rtf = round(t_gen / audio_dur, 3) if audio_dur > 0 else 0.0

    report = {
        "hardware_gpu": sys_after_load.get("gpu_name"),
        "vram_total_mb": sys_after_load.get("vram_total_mb"),
        "load_time_sec": t_load,
        "vram_alloc_after_load_mb": sys_after_load.get("torch_allocated_mb"),
        "vram_peak_allocated_mb": sys_after_infer.get("torch_peak_allocated_mb"),
        "ram_used_mb": sys_after_infer.get("ram_used_mb"),
        "total_generation_sec": t_gen,
        "audio_duration_sec": audio_dur,
        "real_time_factor": rtf,
        "total_samples": export_info2["total_samples"],
        "sample_rate": wav_info.samplerate,
        "vram_alloc_after_unload_mb": sys_after_unload.get("torch_allocated_mb"),
        "export_info": export_info2,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
