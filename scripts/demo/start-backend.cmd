@echo off
setlocal
cd /d "%~dp0..\.."
if not exist ".venv-demo\Scripts\python.exe" (
  echo Missing .venv-demo. Follow the Windows Demo guide to install dependencies first.
  pause
  exit /b 1
)
echo TEST_ONLY: fixed sample and fake Provider; real API, runtime and storage.
echo No model API key is required. Keep this window open; use Ctrl+C to stop.
echo Each launch creates a new isolated seed directory. Old results are preserved.
".venv-demo\Scripts\python.exe" -m tests.acceptance.server --profile multi --slow-seconds 3 --host 127.0.0.1 --port 8000
set "DEMO_EXIT_CODE=%ERRORLEVEL%"
echo Backend exit code: %DEMO_EXIT_CODE%
pause
exit /b %DEMO_EXIT_CODE%
