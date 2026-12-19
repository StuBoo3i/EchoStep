@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  uv venv .venv --python 3.13 || goto error
  uv pip install -r backend\requirements.txt || goto error
)
if not exist "frontend\dist\index.html" (
  pushd frontend
  call npm ci || goto error
  call npm run build || goto error
  popd
)
echo EchoStep  http://127.0.0.1:8765
".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8765 --no-access-log
if errorlevel 1 goto error
exit /b
:error
echo Could not start EchoStep. See README.md
pause
exit /b 1
