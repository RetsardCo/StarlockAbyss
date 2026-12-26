@echo off
title SABLE ORRERY V2 - THE ARCHIVIST PROTOCOL
cd /d "%~dp0"
python run_game.py
if errorlevel 1 (
    echo.
    echo [ERROR] SABLE ORRERY V2 exited with an error.
    pause
)
