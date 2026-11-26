@echo off
setlocal
cd /d "%~dp0"
set "HEADED=true"
if not defined SLOW_MO_MS set "SLOW_MO_MS=800"
".venv\Scripts\python.exe" -m pytest %*
exit /b %errorlevel%

