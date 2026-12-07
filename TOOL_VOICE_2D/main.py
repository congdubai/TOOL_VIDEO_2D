"""Điểm khởi chạy chính cho TOOL_VOICE_2D V1 (Web UI Local + CLI)."""
from __future__ import annotations

import argparse
import sys
import time
import webbrowser

import uvicorn

from voice_config import APP_NAME, APP_VERSION, DEFAULT_HOST, DEFAULT_PORT


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} v{APP_VERSION} - Local AI Voice Studio")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Địa chỉ lắng nghe local (mặc định 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Cổng local (mặc định 8765)")
    parser.add_argument("--no-browser", action="store_true", help="Không tự động mở trình duyệt")
    args = parser.parse_args()

    url = f"http://{args.host}:{args.port}"
    print(f"===================================================")
    print(f"  {APP_NAME} v{APP_VERSION} — Local AI Voice Studio")
    print(f"  URL: {url}")
    print(f"===================================================")

    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    uvicorn.run("app:app", host=args.host, port=args.port, reload=False, log_level="info")
    return 0


if __name__ == "__main__":
    sys.exit(main())

