@echo off
rem Double-click to start Resume Builder. Close this window to stop it.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Setting up Python, first run only...
  python -m venv .venv || goto :failed
  .venv\Scripts\python -m pip install -q -r requirements.txt || goto :failed
)
(
  echo Building the page...
  pushd frontend
  if not exist node_modules call npm ci || goto :failed
  call npm run build || goto :failed
  popd
)
start "" http://127.0.0.1:8765
cd backend
..\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8765 --log-level warning
:failed
echo.
echo Resume Builder stopped. If you see an error above, copy it to Codex CLI.
pause
