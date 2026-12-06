@echo off
setlocal
cd /d "%~dp0"
set "PYTHONDONTWRITEBYTECODE=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "PYTHON=python"
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"
"%PYTHON%" -B -m research.operator_run "..\NSR-operator-smoke-v1" --profile smoke --hours 2
set "RESULT=%ERRORLEVEL%"
echo Return file is NSR-operator-smoke-v1\return.zip beside the checkout if produced.
pause
exit /b %RESULT%
