@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    py -3 -m venv .venv
    if errorlevel 1 goto failed
)
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe src\app.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo CMA failed to start. Install Python 3.11 or 3.12 with Tcl/Tk and try again.
pause
