@echo off
title SOLAR DRIFT
cd /d "%~dp0"

where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "%~dp0run_game.py"
    exit /b 0
)

where python >nul 2>&1
if %errorlevel%==0 (
    python "%~dp0run_game.py"
    if %errorlevel% neq 0 (
        echo.
        echo Solar Drift exited with an error.
        pause
    )
    exit /b %errorlevel%
)

echo Python was not found in PATH. Please install Python 3.10+ to run Solar Drift.
pause
exit /b 1
