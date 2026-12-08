"""Project Manager – Lưu/nạp project, autosave, khôi phục & đóng gói project di động (.zip)."""

from __future__ import annotations

import json
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any

import config
from studio.asset_manager import AssetManager
from studio.character_engine import _chibi_chars_dir


def _projects_dir() -> Path:
    d = config.BASE_DIR / "projects"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _autosave_path() -> Path:
    return _projects_dir() / "_autosave.json"


def save_project(name: str, project_data: dict[str, Any], *, is_autosave: bool = False) -> Path:
    safe_name = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in name.strip()) or "untitled"
    target = _autosave_path() if is_autosave else (_projects_dir() / f"{safe_name}.json")
    payload = {
        "saved_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "engine": project_data.get("engine", "vector"),
        "schema_version": project_data.get("schema_version", "1.0"),
        "project_data": project_data,
    }
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def load_project(name: str) -> dict[str, Any]:
    p = _autosave_path() if name == "_autosave" else (_projects_dir() / (name if name.endswith(".json") else f"{name}.json"))
    if not p.exists():
        raise FileNotFoundError(f"Không tìm thấy project '{name}'.")
    raw = json.loads(p.read_text(encoding="utf-8"))
    return raw.get("project_data", raw)


def list_projects() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for p in sorted(_projects_dir().glob("*.json")):
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            out.append({
                "name": p.stem,
                "filename": p.name,
                "saved_at": raw.get("saved_at", ""),
                "engine": raw.get("engine", "vector"),
                "is_autosave": p.stem == "_autosave",
            })
        except Exception:  # noqa: BLE001
            continue
    return out


def package_project_zip(name: str, project_data: dict[str, Any], asset_manager: AssetManager | None = None) -> Path:
    """Đóng gói toàn bộ JSON kịch bản + assets + character manifests thành 1 file .zip di động."""
    am = asset_manager or AssetManager()
    safe_name = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in name.strip()) or "project_bundle"
    out_zip = config.OUTPUT_DIR / f"{safe_name}_bundle.zip"
    temp_json = config.CACHE_DIR / f"{safe_name}_project.json"
    temp_json.write_text(json.dumps(project_data, ensure_ascii=False, indent=2), encoding="utf-8")

    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(temp_json, arcname="project.json")
        if am.manifest_path.exists():
            zf.write(am.manifest_path, arcname="assets/library/manifest.json")
        for a in am.list_assets():
            ap = am.resolve_path(a["id"])
            if ap and ap.exists():
                if ap.is_dir():
                    for f in ap.rglob("*"):
                        if f.is_file():
                            zf.write(f, arcname=f"assets/library/{f.relative_to(am.library_dir).as_posix()}")
                else:
                    zf.write(ap, arcname=f"assets/library/{ap.relative_to(am.library_dir).as_posix()}")
        cdir = _chibi_chars_dir()
        for f in cdir.rglob("manifest.json"):
            zf.write(f, arcname=f"assets/chibi_characters/{f.relative_to(cdir).as_posix()}")
    return out_zip

