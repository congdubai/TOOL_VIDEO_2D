"""TOOL_VIDEO_2D Segmented JSON Generation & Project Pipeline."""
from __future__ import annotations

from pipeline.context_package import build_segment_context_package, format_context_prompt_markdown
from pipeline.continuity import (
    CharacterRegistryEntry,
    SharedAssetEntry,
    default_character_registry,
    extract_continuity_state,
)
from pipeline.merger import MergeError, merge_project_segments
from pipeline.models import (
    ContinuityState,
    GlobalStoryboard,
    SegmentMetadata,
    SegmentStatus,
    SegmentedProject,
    TimelineCue,
    global_to_scene_local,
    global_to_segment_local,
    segment_local_to_global,
    time_to_frame_range,
)
from pipeline.planner import parse_master_timeline, plan_segments
from pipeline.validator import validate_master_project, validate_segment_json

__all__ = [
    "CharacterRegistryEntry",
    "ContinuityState",
    "GlobalStoryboard",
    "MergeError",
    "SegmentMetadata",
    "SegmentStatus",
    "SegmentedProject",
    "SharedAssetEntry",
    "TimelineCue",
    "build_segment_context_package",
    "default_character_registry",
    "extract_continuity_state",
    "format_context_prompt_markdown",
    "global_to_scene_local",
    "global_to_segment_local",
    "merge_project_segments",
    "parse_master_timeline",
    "plan_segments",
    "segment_local_to_global",
    "time_to_frame_range",
    "validate_master_project",
    "validate_segment_json",
]

