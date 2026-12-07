"""Context Mode + Forced Alignment (faster-whisper) để tạo theo cụm câu và căn chỉnh timeline thực tế."""
from __future__ import annotations

import logging
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger("TOOL_VOICE_2D.ContextAligner")

_ALIGNER_MODEL: Any = None


def _get_whisper_aligner() -> Any:
    """Tải faster-whisper 'base' trên CPU int8 để không chiếm VRAM của GPU 6 GB."""
    global _ALIGNER_MODEL
    if _ALIGNER_MODEL is None:
        from faster_whisper import WhisperModel

        _ALIGNER_MODEL = WhisperModel("base", device="cpu", compute_type="int8")
        logger.info("Đã tải faster-whisper (base, CPU int8) cho Context Mode forced alignment.")
    return _ALIGNER_MODEL


def _tokenize_words(text: str) -> List[str]:
    return re.findall(r"[a-zA-Z0-9\u00C0-\u1EF9']+", (text or "").lower())


def align_sentences_in_wav(
    wav_path: Path,
    sentences: List[str],
    sample_rate: int,
    total_samples: int,
    language: str = "en",
) -> List[Tuple[int, int]]:
    """Căn chỉnh mốc (start_sample, end_sample) của từng câu trong file WAV cụm bằng forced word timestamps."""
    model = _get_whisper_aligner()
    lang_code = "en" if str(language).lower().startswith("en") else "vi"
    segments, _ = model.transcribe(str(wav_path), language=lang_code, word_timestamps=True)

    transcribed_words: List[Tuple[str, float, float]] = []
    for seg in segments:
        if getattr(seg, "words", None):
            for w in seg.words:
                toks = _tokenize_words(w.word)
                for t in toks:
                    transcribed_words.append((t, float(w.start), float(w.end)))

    if not transcribed_words:
        raise RuntimeError("Forced alignment không nhận diện được từ nào trong audio cụm.")

    # Nối tất cả từ mục tiêu của các câu và ánh xạ từng câu -> khoảng từ tương ứng
    target_tokens: List[str] = []
    sent_token_ranges: List[Tuple[int, int]] = []
    for s in sentences:
        toks = _tokenize_words(s)
        s0 = len(target_tokens)
        target_tokens.extend(toks)
        s1 = len(target_tokens)
        sent_token_ranges.append((s0, s1))

    asr_tokens = [w[0] for w in transcribed_words]
    matcher = SequenceMatcher(None, target_tokens, asr_tokens, autojunk=False)
    target_to_asr: Dict[int, int] = {}
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in ("equal", "replace"):
            span = min(i2 - i1, j2 - j1)
            for k in range(span):
                target_to_asr[i1 + k] = j1 + k

    boundaries: List[Tuple[int, int]] = []
    prev_end_sample = 0

    for idx, (t0, t1) in enumerate(sent_token_ranges):
        matched_indices = [target_to_asr[ti] for ti in range(t0, t1) if ti in target_to_asr]
        if matched_indices:
            first_w = transcribed_words[min(matched_indices)]
            last_w = transcribed_words[max(matched_indices)]
            s_sample = max(prev_end_sample, int(round(first_w[1] * sample_rate)))
            e_sample = min(total_samples, max(s_sample + 1, int(round(last_w[2] * sample_rate))))
        else:
            # Nếu 1 câu ngắn không khớp trực tiếp, neo sát sau câu trước đến câu kế
            s_sample = prev_end_sample
            e_sample = total_samples if idx == len(sent_token_ranges) - 1 else min(total_samples, s_sample + int(0.4 * sample_rate))

        if idx == len(sent_token_ranges) - 1:
            e_sample = total_samples
        boundaries.append((s_sample, e_sample))
        prev_end_sample = e_sample

    return boundaries

