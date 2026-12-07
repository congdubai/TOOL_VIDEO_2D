"""Sinh giọng đọc + timeline chính xác cho kịch bản smartphone_impact_2min.txt."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.cache_manager import CacheManager
from core.generation_queue import GenerationQueue
from core.project_manager import ProjectManager
from core.validator import validate_timeline_file
from core.voice_registry import VoiceRegistry
from engines.engine_manager import EngineManager


def main() -> int:
    script_text = (ROOT / "examples" / "smartphone_impact_2min.txt").read_text(encoding="utf-8")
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

    proj = pm.create_project(
        project_name="Smartphone Impact 2Min",
        project_id="smartphone_impact_2min",
        voice_id="Xuân Vĩnh",
        engine="vieneu_v3turbo",
        sample_rate=48000,
        script_with_emotions=script_text,
    )
    print(f"Sentences: {len(proj['sentences'])}")

    q.start_job(
        project_id="smartphone_impact_2min",
        force_regenerate=True,
        device="cuda",
        release_vram_on_done=True,
    )
    while q.state.running:
        time.sleep(0.5)

    if q.state.failed > 0:
        print("FAILED:", q.state.last_error)
        return 1

    info = pm.build_and_export_all("smartphone_impact_2min", export_mp3=True)
    errs = validate_timeline_file(Path(info["timeline_json"]))
    assert not errs, f"Timeline errors: {errs}"
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

