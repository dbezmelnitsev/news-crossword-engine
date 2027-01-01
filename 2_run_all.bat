@echo off
chcp 65001 >nul
set PYTHONUTF8=1
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python -u run.py %*
echo.
for %%f in (output\final\*.json) do python check_puzzle.py "%%f"
pause
