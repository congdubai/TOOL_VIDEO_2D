@echo off
chcp 65001 >nul
if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
)
echo Khoi dong TOOL_VOICE_2D V1 tai http://127.0.0.1:8765 ...
python main.py
pause

