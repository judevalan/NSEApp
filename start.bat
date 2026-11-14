@echo off
title NSEApp Server - Port 8000
echo.
echo  ==========================================
echo   NSEApp - Stock Valuation Platform
echo   http://127.0.0.1:8000/docs
echo  ==========================================
echo.
cd /d D:\Jude\Codex\NSEApp
D:\Jude\Codex\NSEApp\.venv\Scripts\uvicorn.exe main:app --reload --port 8000
pause
