@echo off
chcp 65001 >nul
echo ===================================================
echo   TOOL_VOICE_2D V1 - Cai dat moi truong Windows
echo ===================================================

python --version >nul 2>&1
if errorlevel 1 (
    echo [LOI] Khong tim thay Python. Vui long cai Python 3.10 - 3.12 va them vao PATH.
    pause
    exit /b 1
)

ffmpeg -version >nul 2>&1
if errorlevel 1 (
    echo [CANH BAO] Khong tim thay FFmpeg trong PATH. Can FFmpeg de xuat MP3 va xu ly atempo.
) else (
    echo [OK] Da phat hien FFmpeg.
)

if not exist ".venv" (
    echo [1/3] Dang tao virtual environment (.venv)...
    python -m venv .venv
)

call .venv\Scripts\activate.bat
echo [2/3] Dang cai dat cac dependency trong requirements.txt...
pip install --upgrade pip
pip install -r requirements.txt

echo [3/3] Kiem tra PyTorch & CUDA...
python -c "import torch; print('PyTorch:', torch.__version__, '| CUDA available:', torch.cuda.is_available(), '| GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU only')" 2>nul
if errorlevel 1 (
    echo [THONG BAO] Chua co PyTorch CUDA trong .venv. Neu ban co GPU NVIDIA, hay cai PyTorch CUDA phu hop tu pytorch.org.
    echo             Hoac tool van co the chay tren CPU qua ONNX Runtime.
)

echo.
echo [HOAN TAT] Chay run.bat de khoi dong TOOL_VOICE_2D.
echo Model VieNeu-TTS v3 Turbo se tu dong tai lan dau khi chay (can ket noi mang lan dau).
pause

