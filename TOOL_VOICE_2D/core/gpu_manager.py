"""Quản lý GPU, CUDA VRAM và tài nguyên hệ thống cho RTX 4050 6 GB VRAM."""
from __future__ import annotations

import ctypes
import gc
import subprocess
from typing import Any, Dict, Optional


def _get_windows_ram_mb() -> Dict[str, float]:
    """Đọc dung lượng RAM hệ thống trên Windows bằng Win32 API."""
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    try:
        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            total_mb = round(stat.ullTotalPhys / (1024 ** 2), 1)
            avail_mb = round(stat.ullAvailPhys / (1024 ** 2), 1)
            used_mb = round(total_mb - avail_mb, 1)
            return {
                "ram_total_mb": total_mb,
                "ram_used_mb": used_mb,
                "ram_free_mb": avail_mb,
                "ram_percent": float(stat.dwMemoryLoad),
            }
    except Exception:
        pass
    return {
        "ram_total_mb": 0.0,
        "ram_used_mb": 0.0,
        "ram_free_mb": 0.0,
        "ram_percent": 0.0,
    }


def _query_nvidia_smi() -> Optional[Dict[str, Any]]:
    """Truy vấn nvidia-smi để biết tổng VRAM và VRAM đang dùng toàn hệ thống."""
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.total,memory.used,memory.free",
                "--format=csv,noheader,nounits",
            ],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        ).strip()
        if not out:
            return None
        first_line = out.splitlines()[0]
        parts = [p.strip() for p in first_line.split(",")]
        if len(parts) >= 4:
            return {
                "gpu_name": parts[0],
                "vram_total_mb": float(parts[1]),
                "vram_used_mb": float(parts[2]),
                "vram_free_mb": float(parts[3]),
            }
    except Exception:
        return None
    return None


def get_system_status() -> Dict[str, Any]:
    """Lấy trạng thái GPU, VRAM, CUDA và RAM hiện tại."""
    status: Dict[str, Any] = {
        "cuda_available": False,
        "gpu_name": None,
        "vram_total_mb": 0.0,
        "vram_used_mb": 0.0,
        "vram_free_mb": 0.0,
        "torch_allocated_mb": 0.0,
        "torch_reserved_mb": 0.0,
        "torch_peak_allocated_mb": 0.0,
    }
    status.update(_get_windows_ram_mb())

    try:
        import torch

        status["cuda_available"] = bool(torch.cuda.is_available())
        if status["cuda_available"]:
            status["gpu_name"] = torch.cuda.get_device_name(0)
            free_b, total_b = torch.cuda.mem_get_info(0)
            status["vram_total_mb"] = round(total_b / (1024 ** 2), 1)
            status["vram_free_mb"] = round(free_b / (1024 ** 2), 1)
            status["vram_used_mb"] = round((total_b - free_b) / (1024 ** 2), 1)
            status["torch_allocated_mb"] = round(torch.cuda.memory_allocated(0) / (1024 ** 2), 1)
            status["torch_reserved_mb"] = round(torch.cuda.memory_reserved(0) / (1024 ** 2), 1)
            status["torch_peak_allocated_mb"] = round(torch.cuda.max_memory_allocated(0) / (1024 ** 2), 1)
    except Exception:
        pass

    smi = _query_nvidia_smi()
    if smi:
        status["gpu_name"] = status["gpu_name"] or smi["gpu_name"]
        if status["vram_total_mb"] <= 0:
            status["vram_total_mb"] = smi["vram_total_mb"]
            status["vram_used_mb"] = smi["vram_used_mb"]
            status["vram_free_mb"] = smi["vram_free_mb"]

    return status


def is_oom_error(exc: BaseException) -> bool:
    """Nhận diện lỗi CUDA Out of Memory."""
    msg = str(exc).lower()
    return (
        "out of memory" in msg
        or "cuda error: out of memory" in msg
        or "cublas_status_alloc_failed" in msg
    )


def release_cuda_memory() -> Dict[str, Any]:
    """Thu gom rác và giải phóng cache CUDA khi người dùng yêu cầu hoặc khi unload/OOM."""
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
    except Exception:
        pass
    return get_system_status()

