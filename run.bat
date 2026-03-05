@echo off
echo.
echo  =========================
echo    WordNest - Word Puzzle
echo  =========================
echo.

REM Check if pygame-ce is installed (Python 3.14 compatible drop-in for pygame)
python -c "import pygame" 2>nul
if %errorlevel% neq 0 (
    echo [*] Installing pygame-ce ^(Python 3.14 compatible^)...
    pip install pygame-ce
)

echo [*] Starting WordNest...
python main.py
pause
