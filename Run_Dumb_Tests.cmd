@echo off
setlocal
cd /d "%~dp0"
set "PYTHONDONTWRITEBYTECODE=1"
set "OMP_NUM_THREADS=1"
set "MKL_NUM_THREADS=1"
set "OPENBLAS_NUM_THREADS=1"
set "PYTHON=python"
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"
echo NSR operator mode: run tests, then measured research if the tests pass.
echo You do not need to choose a circuit, seed, or experimental strategy.
echo Keep this checkout unchanged until the campaign is finished.
"%PYTHON%" -B -m research.operator_run "..\NSR-operator-days-v1" --profile days --hours 72
set "RESULT=%ERRORLEVEL%"
echo Copy NSR-operator-days-v1\return.zip from beside this checkout and send it for review.
echo To resume after stopping, double-click this same file.
if not "%RESULT%"=="0" echo Run needs attention. Send the ZIP if one exists and the messages above.
pause
exit /b %RESULT%
