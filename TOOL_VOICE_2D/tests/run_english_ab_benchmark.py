"""A/B Test & Benchmark thực tế cho tiếng Anh (VieNeu vs Kokoro US vs Kokoro UK vs Context Mode)."""
from __future__ import annotations

import json
import shutil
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

AB_SCRIPT = """[curious] Have you ever wondered how modern smartphone technology quietly reshapes human attention?
[serious] Every notification triggers a small surge of dopamine inside the brain.
[emphasis] Over time, this constant loop weakens deep cognitive focus across humanity.
[pause:0.5]
[slow] Yet technology itself is not the enemy when we set intentional boundaries.
[calm] Protecting your attention starts with how you use your phone tonight.
"""


def _run_variant(
    em: EngineManager,
    pm: ProjectManager,
    vr: VoiceRegistry,
    cm: CacheManager,
    *,
    project_id: str,
    language: str,
    engine: str,
    voice_id: str,
    context_mode: bool = False,
) -> dict:
    q = GenerationQueue(engine_manager=em, project_manager=pm, voice_registry=vr, cache_manager=cm)
    t_load0 = time.perf_counter()
    em.ensure_loaded(engine, device="cuda")
    t_load = round(time.perf_counter() - t_load0, 2)
    sys_load = get_system_status()

    pm.create_project(
        project_name=project_id,
        project_id=project_id,
        language=language,
        voice_id=voice_id,
        engine=engine,
        sample_rate=48000,
        script_with_emotions=AB_SCRIPT,
    )

    t0 = time.perf_counter()
    q.start_job(
        project_id=project_id,
        force_regenerate=True,
        device="cuda",
        context_mode=context_mode,
        context_group_size=3,
    )
    while q.state.running:
        time.sleep(0.2)
    t_infer = round(time.perf_counter() - t0, 2)
    sys_infer = get_system_status()

    if q.state.failed > 0:
        raise RuntimeError(f"Variant {project_id} failed: {q.state.last_error}")

    info = pm.build_and_export_all(project_id, export_mp3=True)
    errs = validate_timeline_file(Path(info["timeline_json"]))
    assert not errs, f"Timeline invalid for {project_id}: {errs}"

    dur = info["duration"]
    return {
        "project_id": project_id,
        "engine": engine,
        "voice_id": voice_id,
        "language": language,
        "context_mode": context_mode,
        "load_time_sec": t_load,
        "infer_time_sec": t_infer,
        "audio_duration_sec": dur,
        "rtf": round(t_infer / dur, 3) if dur > 0 else 0.0,
        "vram_alloc_mb": sys_load.get("torch_allocated_mb"),
        "vram_peak_mb": sys_infer.get("torch_peak_allocated_mb"),
        "narration_wav": info["narration_wav"],
        "timeline_simple_json": info["timeline_simple_json"],
    }


def main() -> int:
    em = EngineManager()
    pm = ProjectManager()
    vr = VoiceRegistry()
    cm = CacheManager()

    ab_dir = ROOT / "output" / "english_ab_test"
    ab_dir.mkdir(parents=True, exist_ok=True)

    results = []
    variants = [
        ("ab_vieneu_en", "en-US", "vieneu_v3turbo", "Xuân Vĩnh", False, "A_vieneu_en.wav"),
        ("ab_kokoro_us_sent", "en-US", "kokoro_en", "af_heart", False, "B_kokoro_us_sentence.wav"),
        ("ab_kokoro_uk_sent", "en-GB", "kokoro_en", "bm_george", False, "C_kokoro_uk_sentence.wav"),
        ("ab_kokoro_us_ctx", "en-US", "kokoro_en", "af_heart", True, "D_kokoro_us_context_aligned.wav"),
    ]

    for pid, lang, eng, vid, ctx, wav_name in variants:
        r = _run_variant(em, pm, vr, cm, project_id=pid, language=lang, engine=eng, voice_id=vid, context_mode=ctx)
        shutil.copy2(r["narration_wav"], ab_dir / wav_name)
        r["ab_wav"] = str(ab_dir / wav_name)
        results.append(r)

    em.unload_all()
    summary_path = ab_dir / "ab_benchmark_report.json"
    summary_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

