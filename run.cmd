@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.12 -m venv .venv || python -m venv .venv || goto :fail
)
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto :fail
.venv\Scripts\python.exe app.py || goto :fail
exit /b 0
:fail
echo Setup failed. Check Python 3.12 and your package index connection.
pause
exit /b 1
