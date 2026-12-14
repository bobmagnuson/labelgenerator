@echo off
rem Label Studio launcher: creates .venv on first run, then starts the app.
rem Extra arguments are passed through, e.g.  run.bat --sample   or   run.bat my-project.json
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo First run: creating the virtual environment...
    py -3.11 -m venv .venv 2>nul || python -m venv .venv
    if errorlevel 1 ( echo Could not create the venv. Install Python 3.11. & exit /b 1 )
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 ( echo pip install failed. & exit /b 1 )
)
".venv\Scripts\python.exe" -m labelstudio %*
endlocal
