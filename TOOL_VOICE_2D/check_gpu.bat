@echo off
chcp 65001 >nul
if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
)
echo === Kiem tra GPU & CUDA cho TOOL_VOICE_2D ===
nvidia-smi --query-gpu=name,memory.total,memory.free,driver_version --format=csv
python -c "import torch; print('PyTorch:', torch.__version__, '| CUDA:', torch.cuda.is_available(), '| Device:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'None')"
python -c "import onnxruntime as ort; print('ONNX Runtime providers:', ort.get_available_providers())"
pause

