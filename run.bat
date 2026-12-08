@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    py -3.12 -m venv .venv
    if errorlevel 1 goto :fail
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    if errorlevel 1 goto :fail
)
if not exist data\retail.db (
    .venv\Scripts\python.exe -m src.bootstrap
    if errorlevel 1 goto :fail
)
if not exist data\demo.db (
    .venv\Scripts\python.exe -m src.database --create-demo
    if errorlevel 1 goto :fail
)
.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1
:fail
pause
