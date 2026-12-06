@echo off
setlocal
cd /d "%~dp0"
set "PYTHONDONTWRITEBYTECODE=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "PYTHON=python"
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"
"%PYTHON%" -B -m research.box_ladder "..\NSR-box-ladder-v1"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo Run needs attention. See messages above.
pause
exit /b %RESULT%
