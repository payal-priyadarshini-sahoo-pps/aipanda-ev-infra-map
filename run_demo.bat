@echo off
cd /d "%~dp0"
echo Starting EV Infra Map India... open http://localhost:8501
.venv\Scripts\python.exe -m streamlit run app\streamlit_app.py
pause
