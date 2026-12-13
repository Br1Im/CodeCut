@echo off
setlocal
cd /d "%~dp0"
set MIDAS_DEMO_WAIT=1
node "%~dp0studio\productions.mjs" demo draft "%~dp0."
if errorlevel 1 (echo Render failed. See Studio jobs and STUDIO.md. & pause & exit /b 1)
echo Render checked. Open the index.html in your latest Studio project render.
pause
