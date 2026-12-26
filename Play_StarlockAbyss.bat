@echo off
title STARLOCK ABYSS - SOVEREIGN PROTOCOL
cd /d "%~dp0"
python run_game.py
if errorlevel 1 (
    echo.
    echo [ERROR] STARLOCK ABYSS exited with an error.
    pause
)
