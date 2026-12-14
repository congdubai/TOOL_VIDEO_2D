"""V8.3 CapCut-Style Karaoke Word-by-Word Subtitle Engine (Cached Layout, Chunking, Alignment & ASS)."""
from __future__ import annotations

import difflib
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import config

SUBTITLE_PRESETS: dict[str, dict[str, Any]] = {
    "classic_white": {
        "preset": "classic_white",
        "karaoke_mode": False,
        "font_family": "Be Vietnam Pro",
        "font_weight": 800,
        "font_size": 44,
        "normal_color": "#FFFFFF",
        "active_color": "#FFFFFF",
        "outline_color": "#111111",
        "outline_width": 3,
        "shadow": True,
        "bg_opacity": 0.65,
        "position": "bottom",
        "bottom_margin": 55,
        "max_words_per_chunk": 10,
        "max_lines": 2,
        "active_word_scale": 1.0,
        "highlight_mode": "active_word_only",
    },
    "montserrat_green_karaoke": {
        "preset": "montserrat_green_karaoke",
        "display_name": "Montserrat Green Karaoke",
        "karaoke_mode": True,
        "font_family": "Montserrat",
        "font_weight": 800,
        "font_size": 32,
        "normal_color": "#FFFFFF",
        "active_color": "#BAFF00",
        "outline_color": "#333333",
        "outline_width": 3,
        "shadow": True,
        "shadow_color": "#000000",
        "shadow_opacity": 0.65,
        "shadow_blur": 3,
        "shadow_offset_y": 2,
        "bg_opacity": 0.0,
        "alignment": "center",
        "position": "bottom",
        "bottom_margin": 55,
        "max_words_per_chunk": 10,
        "preferred_words_per_chunk": 6,
        "max_lines": 2,
        "active_word_scale": 1.0,
        "letter_spacing": 0,
        "extra_word_spacing": 0,
        "highlight_mode": "active_word_only",
    },
    "green_karaoke": {
        "preset": "green_karaoke",
        "karaoke_mode": True,
        "font_family": "Be Vietnam Pro",
        "font_weight": 800,
        "font_size": 52,
        "normal_color": "#FFFFFF",
        "active_color": "#A8F536",
        "outline_color": "#111111",
        "outline_width": 4,
        "shadow": True,
        "bg_opacity": 0.0,
        "position": "bottom",
        "bottom_margin": 75,
        "max_words_per_chunk": 7,
        "max_lines": 2,
        "active_word_scale": 1.0,
        "highlight_mode": "active_word_only",
    },
    "yellow_karaoke": {
        "preset": "yellow_karaoke",
        "karaoke_mode": True,
        "font_family": "Be Vietnam Pro",
        "font_weight": 800,
        "font_size": 52,
        "normal_color": "#FFFFFF",
        "active_color": "#FACC15",
        "outline_color": "#111111",
        "outline_width": 4,
        "shadow": True,
        "bg_opacity": 0.0,
        "position": "bottom",
        "bottom_margin": 75,
        "max_words_per_chunk": 7,
        "max_lines": 2,
        "active_word_scale": 1.0,
        "highlight_mode": "active_word_only",
    },
    "cyan_karaoke": {
        "preset": "cyan_karaoke",
        "karaoke_mode": True,
        "font_family": "Be Vietnam Pro",
        "font_weight": 800,
        "font_size": 52,
        "normal_color": "#FFFFFF",
        "active_color": "#22D3EE",
        "outline_color": "#111111",
        "outline_width": 4,
        "shadow": True,
        "bg_opacity": 0.0,
        "position": "bottom",
        "bottom_margin": 75,
        "max_words_per_chunk": 7,
        "max_lines": 2,
        "active_word_scale": 1.0,
        "highlight_mode": "active_word_only",
    },
    "custom": {
        "preset": "custom",
        "karaoke_mode": True,
        "font_family": "Be Vietnam Pro",
        "font_weight": 800,
        "font_size": 52,
        "normal_color": "#FFFFFF",
        "active_color": "#A8F536",
        "outline_color": "#111111",
        "outline_width": 4,
        "shadow": True,
        "bg_opacity": 0.0,
        "position": "bottom",
        "bottom_margin": 75,
        "max_words_per_chunk": 7,
        "max_lines": 2,
        "active_word_scale": 1.0,
        "highlight_mode": "active_word_only",
    },
}

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
_LAYOUT_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}
_FRAME_CACHE: dict[tuple[Any, ...], Image.Image] = {}


def resolve_karaoke_settings(raw: dict[str, Any] | None) -> dict[str, Any]:
    cfg = dict(raw or {})
    preset_name = str(cfg.get("preset", "")).strip().lower()
    if preset_name in SUBTITLE_PRESETS:
        base = dict(SUBTITLE_PRESETS[preset_name])
    elif cfg.get("karaoke_mode"):
        base = dict(SUBTITLE_PRESETS["montserrat_green_karaoke"])
    else:
        base = dict(SUBTITLE_PRESETS["classic_white"])
    for k, v in cfg.items():
        if v is not None:
            base[k] = v
    if "color" in cfg and "normal_color" not in cfg:
        base["normal_color"] = cfg["color"]
    if "font_color" in cfg and "normal_color" not in cfg:
        base["normal_color"] = cfg["font_color"]
    return base


def _load_bold_font(font_family: str, font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    key = (font_family.lower(), font_size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    candidates: list[Path] = []
    ff_low = font_family.lower()
    if "montserrat" in ff_low:
        if config.FONTS_DIR.exists():
            candidates.extend(sorted(config.FONTS_DIR.glob("*Montserrat*ExtraBold*.ttf")))
            candidates.extend(sorted(config.FONTS_DIR.glob("*Montserrat*Bold*.ttf")))
        candidates.extend([
            Path("C:/Windows/Fonts/Montserrat-ExtraBold.ttf"),
            Path("C:/Windows/Fonts/Montserrat-Bold.ttf"),
        ])
    if config.FONTS_DIR.exists():
        for pat in ("*ExtraBold*.ttf", "*Bold*.ttf", "*.ttf", "*.otf"):
            candidates.extend(sorted(config.FONTS_DIR.glob(pat)))
    candidates.extend([
        Path("C:/Windows/Fonts/BeVietnamPro-ExtraBold.ttf"),
        Path("C:/Windows/Fonts/Montserrat-ExtraBold.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("C:/Windows/Fonts/segoeuib.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
    ])
    for p in candidates:
        if p.exists():
            try:
                fnt = ImageFont.truetype(str(p), size=max(14, font_size))
                _FONT_CACHE[key] = fnt
                return fnt
            except Exception:
                continue
    fnt = ImageFont.load_default()
    _FONT_CACHE[key] = fnt
    return fnt


def chunk_words_into_subtitles(
    segments: list[dict[str, Any]],
    max_words: int = 10,
    preferred_min: int = 6,
) -> list[dict[str, Any]]:
    """Chia các câu thành cụm tối đa 10 từ (1 dòng) tôn trọng dấu câu và giữ timestamp thực tế."""
    max_w = max(2, min(14, int(max_words)))
    out_chunks: list[dict[str, Any]] = []

    for seg in segments or []:
        if not isinstance(seg, dict):
            continue
        words = seg.get("words") or []
        if not words:
            txt = str(seg.get("text") or "").strip()
            if txt:
                toks = txt.split()
                s0 = float(seg.get("start", 0.0))
                s1 = float(seg.get("end", 0.0))
                if len(toks) <= max_w or s1 <= s0:
                    out_chunks.append({
                        "text": txt,
                        "start": s0,
                        "end": s1,
                        "words": [],
                        "estimated": bool(seg.get("estimated", False)),
                    })
                else:
                    # Tách câu dài thành các cụm ngắn 3-5 từ để tránh 2 dòng dài khó đọc
                    tot_c = max(1, sum(len(t) for t in toks))
                    cur_t = s0
                    buf_t: list[str] = []
                    buf_s = s0
                    for idx_t, tok in enumerate(toks):
                        buf_t.append(tok)
                        cur_t += (s1 - s0) * (len(tok) / tot_c)
                        ends_p = tok[-1] in (".", ",", "!", "?", ";", ":")
                        rem = len(toks) - (idx_t + 1)
                        if len(buf_t) >= max_w or (ends_p and len(buf_t) >= preferred_min and rem >= 2) or rem == 0:
                            out_chunks.append({
                                "text": " ".join(buf_t),
                                "start": round(buf_s, 3),
                                "end": round(s1 if rem == 0 else cur_t, 3),
                                "words": [],
                                "estimated": bool(seg.get("estimated", False)),
                            })
                            buf_t = []
                            buf_s = cur_t
            continue

        seg_chunks: list[dict[str, Any]] = []
        buf: list[dict[str, Any]] = []
        for idx_w, w in enumerate(words):
            w_txt = str(w.get("text", w.get("word", ""))).strip()
            if not w_txt:
                continue
            buf.append({
                "text": w_txt,
                "start": float(w.get("start", seg.get("start", 0.0))),
                "end": float(w.get("end", seg.get("end", 0.0))),
            })
            ends_punct = w_txt[-1] in (".", ",", "!", "?", ";", ":")
            remaining = len(words) - (idx_w + 1)
            should_split = len(buf) >= max_w or (ends_punct and len(buf) >= preferred_min and remaining >= 2)
            if should_split:
                seg_chunks.append({
                    "text": " ".join(x["text"] for x in buf),
                    "start": buf[0]["start"],
                    "end": buf[-1]["end"],
                    "words": list(buf),
                    "estimated": bool(seg.get("estimated", False)),
                })
                buf = []
        if buf:
            seg_chunks.append({
                "text": " ".join(x["text"] for x in buf),
                "start": buf[0]["start"],
                "end": buf[-1]["end"],
                "words": list(buf),
                "estimated": bool(seg.get("estimated", False)),
            })
        if seg_chunks:
            s0 = float(seg.get("start", seg_chunks[0]["start"]))
            s1 = float(seg.get("end", seg_chunks[-1]["end"]))
            seg_chunks[0]["start"] = min(seg_chunks[0]["start"], s0)
            seg_chunks[-1]["end"] = max(seg_chunks[-1]["end"], s1)
            for k in range(len(seg_chunks) - 1):
                if 0.0 < seg_chunks[k + 1]["start"] - seg_chunks[k]["end"] < 0.35:
                    seg_chunks[k]["end"] = seg_chunks[k + 1]["start"]
            out_chunks.extend(seg_chunks)
    return out_chunks


def generate_word_timestamps(
    timeline_segments: list[dict[str, Any]],
    audio_path: Path | None = None,
    *,
    language: str | None = None,
    allow_estimated_fallback: bool = False,
) -> dict[str, Any]:
    """Tạo word-level timestamps từ timeline sẵn có hoặc faster-whisper-base local (không tải model mới)."""
    warnings: list[str] = []
    # 1. Nếu timeline đã có word timestamps thật -> dùng trực tiếp
    if timeline_segments and all(isinstance(s, dict) and s.get("words") for s in timeline_segments):
        return {"ok": True, "source": "timeline_words", "estimated": False, "segments": timeline_segments, "warnings": warnings}

    # 2. Thử faster-whisper local cache nếu có audio_path
    if audio_path and Path(audio_path).exists():
        try:
            from faster_whisper import WhisperModel
            model = WhisperModel("base", device="auto", compute_type="int8", local_files_only=True)
            segs_it, _info = model.transcribe(str(audio_path), language=language, word_timestamps=True)
            asr_words: list[dict[str, Any]] = []
            for seg in segs_it:
                for w in getattr(seg, "words", []) or []:
                    asr_words.append({"text": str(w.word).strip(), "start": float(w.start), "end": float(w.end)})
            if asr_words:
                if not timeline_segments:
                    auto_segs: list[dict[str, Any]] = []
                    cur_grp: list[dict[str, Any]] = []
                    for aw in asr_words:
                        cur_grp.append(aw)
                        if len(cur_grp) >= 8 or aw["text"].endswith((".", "!", "?", ",")):
                            auto_segs.append({
                                "text": " ".join(x["text"] for x in cur_grp),
                                "start": cur_grp[0]["start"],
                                "end": cur_grp[-1]["end"],
                                "words": list(cur_grp),
                            })
                            cur_grp = []
                    if cur_grp:
                        auto_segs.append({
                            "text": " ".join(x["text"] for x in cur_grp),
                            "start": cur_grp[0]["start"],
                            "end": cur_grp[-1]["end"],
                            "words": list(cur_grp),
                        })
                    return {"ok": True, "source": "faster_whisper_base_asr", "estimated": False, "segments": auto_segs, "warnings": warnings}
                aligned_segs: list[dict[str, Any]] = []
                for seg in timeline_segments:
                    raw_tokens = str(seg.get("text") or "").split()
                    if not raw_tokens:
                        continue
                    s0, s1 = float(seg.get("start", 0.0)), float(seg.get("end", 0.0))
                    if s1 <= s0:
                        s1 = s0 + max(0.3, len(raw_tokens) * 0.25)
                    # Lọc các từ Whisper trong cửa sổ thời gian thực tế của câu [s0 - 0.8, s1 + 0.8] để không bao giờ bị trôi/chậm dần
                    win_asr = [w for w in asr_words if w["end"] >= (s0 - 0.8) and w["start"] <= (s1 + 0.8)]
                    sub_asr = [w["text"].lower().strip(".,!?;:\"'") for w in win_asr]
                    tok_clean = [t.lower().strip(".,!?;:\"'") for t in raw_tokens]
                    sm = difflib.SequenceMatcher(None, tok_clean, sub_asr)
                    mapped: list[dict[str, Any] | None] = [None] * len(raw_tokens)
                    for tag, i1, i2, j1, j2 in sm.get_opcodes():
                        if tag in ("equal", "replace"):
                            for k in range(min(i2 - i1, j2 - j1)):
                                aw = win_asr[j1 + k]
                                ws = max(s0, min(s1 - 0.04, float(aw["start"])))
                                we = max(ws + 0.04, min(s1, float(aw["end"])))
                                mapped[i1 + k] = {"text": raw_tokens[i1 + k], "start": round(ws, 3), "end": round(we, 3)}
                    # Nội suy đều theo độ dài ký tự cho các từ chưa khớp trong khoảng [prev_e, next_s]
                    idx_m = 0
                    while idx_m < len(mapped):
                        if mapped[idx_m] is not None:
                            idx_m += 1
                            continue
                        run_start = idx_m
                        while idx_m < len(mapped) and mapped[idx_m] is None:
                            idx_m += 1
                        run_end = idx_m
                        prev_e = mapped[run_start - 1]["end"] if run_start > 0 and mapped[run_start - 1] else s0  # type: ignore[index]
                        next_s = mapped[run_end]["start"] if run_end < len(mapped) and mapped[run_end] else s1  # type: ignore[index]
                        if next_s <= prev_e:
                            next_s = min(s1, prev_e + 0.08 * (run_end - run_start))
                        tot_chars = max(1, sum(len(raw_tokens[q]) for q in range(run_start, run_end)))
                        cur_t = prev_e
                        for q in range(run_start, run_end):
                            dur_q = max(0.04, (next_s - prev_e) * (len(raw_tokens[q]) / tot_chars))
                            mapped[q] = {"text": raw_tokens[q], "start": round(cur_t, 3), "end": round(min(s1, cur_t + dur_q), 3)}
                            cur_t += dur_q
                    final_words = [m for m in mapped if m is not None]
                    aligned_segs.append({"text": seg.get("text"), "start": s0, "end": s1, "words": final_words})
                return {"ok": True, "source": "faster_whisper_base", "estimated": False, "segments": aligned_segs, "warnings": warnings}
        except Exception as exc:
            warnings.append(f"Không dùng được faster-whisper-base local ({exc}).")

    # 3. Không tự chia đều rồi gọi là chính xác! Chỉ trả estimated nếu người dùng cho phép rõ ràng.
    if allow_estimated_fallback:
        warnings.append("Chỉ có timestamp cấp câu; đang dùng chế độ ước lượng theo độ dài ký tự (không phải forced alignment thực tế).")
        est_segs: list[dict[str, Any]] = []
        for seg in timeline_segments:
            txt = str(seg.get("text") or "").strip()
            toks = txt.split()
            s0, s1 = float(seg.get("start", 0.0)), float(seg.get("end", 0.0))
            tot_c = max(1, sum(len(t) for t in toks))
            cur = s0
            words_out: list[dict[str, Any]] = []
            for t in toks:
                dur = (s1 - s0) * (len(t) / tot_c)
                words_out.append({"text": t, "start": round(cur, 3), "end": round(cur + dur, 3)})
                cur += dur
            est_segs.append({"text": txt, "start": s0, "end": s1, "words": words_out, "estimated": True})
        return {"ok": True, "source": "estimated_sentence_split", "estimated": True, "segments": est_segs, "warnings": warnings}

    warnings.append("Timeline chỉ có timestamp cấp câu và chưa có faster-whisper-base cached; giữ phụ đề cấp câu.")
    return {"ok": False, "source": "sentence_only", "estimated": False, "segments": timeline_segments, "warnings": warnings}


def _compute_chunk_layout(
    chunk: dict[str, Any],
    frame_w: int,
    frame_h: int,
    settings: dict[str, Any],
) -> dict[str, Any]:
    """Tính & cache cố định tọa độ (x, y) từng từ để khi đổi màu không bị nhảy/dịch chuyển."""
    words = chunk.get("words") or [{"text": w, "start": chunk["start"], "end": chunk["end"]} for w in str(chunk.get("text", "")).split()]
    scale_h = frame_h / 1080.0
    font_size = max(16, int(round(float(settings.get("font_size", 52)) * scale_h)))
    stroke_w = max(0, int(round(float(settings.get("outline_width", 4)) * scale_h)))
    max_lines = max(1, int(settings.get("max_lines", 2)))
    bottom_margin = int(round(float(settings.get("bottom_margin", 75)) * scale_h))
    position = str(settings.get("position", "bottom")).lower()
    font_family = str(settings.get("font_family", "Be Vietnam Pro"))
    extra_ws = float(settings.get("extra_word_spacing", 0.0)) * scale_h

    lkey = (
        tuple(w["text"] for w in words),
        frame_w, frame_h, font_size, stroke_w, max_lines, bottom_margin, position, font_family.lower(), round(extra_ws, 2),
    )
    if lkey in _LAYOUT_CACHE:
        return _LAYOUT_CACHE[lkey]

    font = _load_bold_font(font_family, font_size)
    tmp_img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tmp_img)
    max_w = int(frame_w * 0.86)
    space_w = max(2.0, float(draw.textlength(" ", font=font)) + extra_ws)

    word_sizes: list[tuple[float, int]] = []
    for w in words:
        adv_w = float(draw.textlength(w["text"], font=font))
        bb = draw.textbbox((0, 0), w["text"], font=font, stroke_width=stroke_w)
        word_sizes.append((adv_w, bb[3] - bb[1]))

    # Greedy wrap into <= max_lines
    lines: list[list[int]] = [[]]
    cur_w = 0.0
    for idx, (ww, _wh) in enumerate(word_sizes):
        add_w = ww + (space_w if lines[-1] else 0.0)
        if lines[-1] and cur_w + add_w > max_w and len(lines) < max_lines:
            lines.append([idx])
            cur_w = ww
        else:
            lines[-1].append(idx)
            cur_w += add_w

    line_h = max((wh for _, wh in word_sizes), default=font_size)
    line_gap = max(6, int(round(font_size * 0.24)))
    total_h = len(lines) * line_h + max(0, len(lines) - 1) * line_gap
    y0 = bottom_margin if position == "top" else (frame_h - bottom_margin - total_h)

    placements: list[dict[str, Any]] = []
    for r_idx, line_idxs in enumerate(lines):
        line_tokens = [words[i]["text"] for i in line_idxs]
        full_line = " ".join(line_tokens)
        lw = float(draw.textlength(full_line, font=font)) + extra_ws * max(0, len(line_idxs) - 1)
        x_line0 = (frame_w - lw) * 0.5
        y_cur = y0 + r_idx * (line_h + line_gap)
        for pos_in_line, i in enumerate(line_idxs):
            prefix = (" ".join(line_tokens[:pos_in_line]) + " ") if pos_in_line > 0 else ""
            x_cur = int(round(x_line0 + float(draw.textlength(prefix, font=font)) + extra_ws * pos_in_line))
            ww, wh = word_sizes[i]
            placements.append({
                "index": i,
                "text": words[i]["text"],
                "start": float(words[i]["start"]),
                "end": float(words[i]["end"]),
                "x": x_cur,
                "y": y_cur,
                "w": int(round(ww)),
                "h": wh,
            })

    layout = {
        "font": font,
        "stroke_w": stroke_w,
        "placements": placements,
        "box": (
            max(0, min((p["x"] for p in placements), default=0) - 20),
            max(0, y0 - 12),
            min(frame_w, max((p["x"] + p["w"] for p in placements), default=frame_w) + 20),
            min(frame_h, y0 + total_h + 12),
        ),
    }
    if len(_LAYOUT_CACHE) > 256:
        _LAYOUT_CACHE.clear()
    _LAYOUT_CACHE[lkey] = layout
    return layout


def render_karaoke_overlay(
    chunk: dict[str, Any],
    global_t: float,
    frame_w: int,
    frame_h: int,
    settings: dict[str, Any] | None = None,
) -> Image.Image:
    """Render phụ đề karaoke word-by-word với vị trí từ cố định & frame cache theo active_idx."""
    cfg = resolve_karaoke_settings(settings)
    layout = _compute_chunk_layout(chunk, frame_w, frame_h, cfg)
    placements = layout["placements"]

    highlight_mode = str(cfg.get("highlight_mode", "active_word_only")).lower()
    active_flags: list[bool] = []
    for p in placements:
        if highlight_mode == "cumulative":
            active_flags.append(global_t >= p["start"])
        else:
            active_flags.append(p["start"] <= global_t <= p["end"])

    normal_col = str(cfg.get("normal_color", "#FFFFFF"))
    active_col = str(cfg.get("active_color", "#BAFF00"))
    outline_col = str(cfg.get("outline_color", "#333333"))
    bg_op = float(cfg.get("bg_opacity", 0.0))
    shadow_on = bool(cfg.get("shadow", True))
    shadow_col = str(cfg.get("shadow_color", "#000000")).lstrip("#")
    shadow_op = max(0.0, min(1.0, float(cfg.get("shadow_opacity", 0.65))))
    shadow_blur = max(0.0, float(cfg.get("shadow_blur", 3.0)))
    shadow_oy = int(round(float(cfg.get("shadow_offset_y", 2.0)) * (frame_h / 1080.0)))

    fkey = (
        tuple((p["text"], p["x"], p["y"]) for p in placements),
        tuple(active_flags),
        frame_w, frame_h, normal_col, active_col, outline_col,
        layout["stroke_w"], round(bg_op, 2), shadow_on,
        shadow_col, round(shadow_op, 2), round(shadow_blur, 1), shadow_oy,
    )
    if fkey in _FRAME_CACHE:
        return _FRAME_CACHE[fkey]

    overlay = Image.new("RGBA", (frame_w, frame_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    if bg_op > 0.01:
        bx0, by0, bx1, by1 = layout["box"]
        draw.rounded_rectangle([bx0, by0, bx1, by1], radius=14, fill=(14, 16, 22, int(round(bg_op * 255))))

    font = layout["font"]
    sw = layout["stroke_w"]
    if shadow_on and placements:
        sr = int(shadow_col[0:2], 16) if len(shadow_col) == 6 else 0
        sg = int(shadow_col[2:4], 16) if len(shadow_col) == 6 else 0
        sb = int(shadow_col[4:6], 16) if len(shadow_col) == 6 else 0
        sa = int(round(shadow_op * 255))
        if shadow_blur > 0.1:
            sh_layer = Image.new("RGBA", (frame_w, frame_h), (0, 0, 0, 0))
            sh_draw = ImageDraw.Draw(sh_layer)
            for p in placements:
                sh_draw.text((p["x"], p["y"] + shadow_oy), p["text"], font=font, fill=(sr, sg, sb, sa), stroke_width=sw, stroke_fill=(sr, sg, sb, sa))
            sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=shadow_blur * (frame_h / 1080.0)))
            overlay.alpha_composite(sh_layer)
            draw = ImageDraw.Draw(overlay)
        else:
            for p in placements:
                draw.text((p["x"], p["y"] + shadow_oy), p["text"], font=font, fill=(sr, sg, sb, sa))
    for idx_p, p in enumerate(placements):
        col = active_col if active_flags[idx_p] else normal_col
        draw.text(
            (p["x"], p["y"]),
            p["text"],
            font=font,
            fill=col,
            stroke_width=sw,
            stroke_fill=outline_col,
        )

    if len(_FRAME_CACHE) > 256:
        _FRAME_CACHE.clear()
    _FRAME_CACHE[fkey] = overlay
    return overlay


def _ass_color(hex_col: str) -> str:
    s = hex_col.strip().lstrip("#")
    if len(s) == 6:
        r, g, b = s[0:2], s[2:4], s[4:6]
        return f"&H00{b}{g}{r}".upper()
    return "&H00FFFFFF"


def _fmt_ass_ts(sec: float) -> str:
    cs_tot = max(0, int(round(sec * 100)))
    h, rem = divmod(cs_tot, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def export_karaoke_ass(
    chunks: list[dict[str, Any]],
    output_path: Path,
    *,
    width: int = 1920,
    height: int = 1080,
    settings: dict[str, Any] | None = None,
) -> Path:
    """Xuất file .ass chứa hiệu ứng karaoke \\k từng từ."""
    cfg = resolve_karaoke_settings(settings)
    prim = _ass_color(str(cfg.get("active_color", "#A8F536")))
    sec = _ass_color(str(cfg.get("normal_color", "#FFFFFF")))
    outl = _ass_color(str(cfg.get("outline_color", "#111111")))
    fs = int(cfg.get("font_size", 52))
    sw = int(cfg.get("outline_width", 4))
    mv = int(cfg.get("bottom_margin", 75))
    fn = str(cfg.get("font_family", "Be Vietnam Pro"))

    header = "\n".join([
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Karaoke,{fn},{fs},{prim},{sec},{outl},&H00000000,-1,0,0,0,100,100,0,0,1,{sw},1,2,40,40,{mv},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ])
    lines: list[str] = []
    for ch in chunks:
        words = ch.get("words") or []
        if words:
            k_txt = " ".join(
                f"{{\\k{max(1, int(round((float(w['end']) - float(w['start'])) * 100)))}}}{w['text']}"
                for w in words
            )
        else:
            k_txt = str(ch.get("text", "")).strip()
        if k_txt:
            lines.append(f"Dialogue: 0,{_fmt_ass_ts(float(ch['start']))},{_fmt_ass_ts(float(ch['end']))},Karaoke,,0,0,0,,{k_txt}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(header + "\n" + "\n".join(lines) + "\n", encoding="utf-8-sig")
    return output_path

