@echo off
setlocal
cd /d "%~dp0"
title EV Infra Map

rem ---- first run only: create a private Python environment and install the packages ----
if exist ".venv\Scripts\python.exe" goto run

echo.
echo  EV Infra Map - first-time setup
echo  This takes 2-5 minutes and needs internet. Later starts are instant.
echo.

set "PY="
for %%V in (3.12 3.11 3.10) do (
    if not defined PY (
        py -%%V -c "import sys" >nul 2>nul && set "PY=py -%%V"
    )
)
if not defined PY (
    python -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,12) else 1)" >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo  Python 3.10, 3.11 or 3.12 is needed and was not found.
    echo  Install Python 3.11 from https://www.python.org/downloads/
    echo  and tick "Add python.exe to PATH" during install, then run this file again.
    echo.
    pause
    exit /b 1
)

echo  Using: %PY%
%PY% -m venv .venv || goto fail
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet || goto fail
echo  Installing packages...
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
echo  Setup done.

:run
echo.
echo  Starting EV Infra Map. Your browser will open at http://localhost:8501
echo  Keep this window open while you use the app. Close it to stop.
echo.
start "" cmd /c "timeout /t 6 >nul & start http://localhost:8501"
".venv\Scripts\python.exe" -m streamlit run app\streamlit_app.py --server.port 8501
pause
exit /b 0

:fail
echo.
echo  Setup failed. Check your internet connection and run this file again.
echo  (The half-made .venv folder is removed so the next try starts clean.)
rmdir /s /q .venv >nul 2>nul
pause
exit /b 1
