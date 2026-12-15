@echo off
cd /d "%~dp0pipeline"
..\.venv\Scripts\python.exe run_all.py
cd ..
.venv\Scripts\python.exe tests\sanity_checks.py
pause
