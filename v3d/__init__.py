"""Hybrid 3D Background + 2D Character rendering module for TOOL_VIDEO_2D."""

from v3d.camera3d import Camera3D, evaluate_camera_3d
from v3d.scene3d import (
    SUPPORTED_3D_EFFECTS,
    SUPPORTED_3D_OBJECT_TYPES,
    SUPPORTED_3D_POSES,
    render_3d_world_canvas,
)
from v3d.validator3d import validate_3d_scene

__all__ = [
    "Camera3D",
    "evaluate_camera_3d",
    "SUPPORTED_3D_EFFECTS",
    "SUPPORTED_3D_OBJECT_TYPES",
    "SUPPORTED_3D_POSES",
    "render_3d_world_canvas",
    "validate_3d_scene",
]

