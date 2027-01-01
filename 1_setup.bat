@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
echo === Setup ===
set PY=
where python >nul 2>nul && set PY=python
if not defined PY where py >nul 2>nul && set PY=py
if not defined PY if exist "%USERPROFILE%\anaconda3\python.exe" set PY="%USERPROFILE%\anaconda3\python.exe"
if not defined PY (
  echo Python not found. Install it from python.org with "Add python.exe to PATH".
  pause
  exit /b 1
)
if not exist .venv %PY% -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install -q --upgrade pip
pip install -q -r requirements.txt
if not exist .env (
  copy .env.example .env >nul
  if exist "%USERPROFILE%\OneDrive\Desktop\ozon-morning-digest\.env" (
    findstr /B "LLM_" "%USERPROFILE%\OneDrive\Desktop\ozon-morning-digest\.env" > .env
    echo GUARDIAN_API_KEY=>> .env
  )
)
python -m pytest -q
echo.
echo Setup done. Put GUARDIAN_API_KEY into .env if it is empty, then run 2_run_all.bat
notepad .env
pause
