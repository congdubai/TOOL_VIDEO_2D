@echo off
cd /d "%~dp0"

set "PY=D:\Python311\python.exe"
if not exist "%PY%" set "PY=python"

if not exist "web\dist\index.html" (
    echo [START] Chua co web\dist, dang build giao dien React...
    pushd web
    call npm.cmd install
    call npm.cmd run build
    popd
)

echo [START] Khoi dong TOOL_VIDEO_2D V3 Studio tai http://127.0.0.1:8000 ...

start "" /b cmd /c "timeout /t 2 /nobreak >nul & (start chrome http://127.0.0.1:8000 2>nul || start "" http://127.0.0.1:8000)"

"%PY%" api_server.py
pause

