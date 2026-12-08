@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    py -3.12 -m venv .venv
    if errorlevel 1 goto :fail
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    if errorlevel 1 goto :fail
)
if not exist data\retail.db (
    .venv\Scripts\python.exe -m src.pipeline
    if errorlevel 1 goto :fail
    .venv\Scripts\python.exe -m src.extra_analysis
    if errorlevel 1 goto :fail
)
.venv\Scripts\python.exe -m streamlit run app.py
:fail
pause
