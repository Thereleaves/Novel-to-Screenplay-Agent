@echo off
setlocal
cd /d "%~dp0..\..\apps\web"
where npm.cmd >nul 2>nul
if errorlevel 1 (
  echo Node.js / npm is missing. Install Node.js 24, then reopen this window.
  pause
  exit /b 1
)
if not exist "node_modules\vite\bin\vite.js" (
  echo Frontend dependencies are missing. Run npm.cmd ci in apps\web first.
  pause
  exit /b 1
)
echo Open http://localhost:5173/projects/proj_acc/structure?run=run%%3Aacc%%3Areview
echo TEST_ONLY demo. Start the backend in a separate window first.
call npm.cmd run dev -- --host 127.0.0.1 --port 5173 --strictPort
set "DEMO_EXIT_CODE=%ERRORLEVEL%"
echo Frontend exit code: %DEMO_EXIT_CODE%
pause
exit /b %DEMO_EXIT_CODE%
