@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 打开 http://localhost:8000
start "" "http://localhost:8000"
python app.py
pause
