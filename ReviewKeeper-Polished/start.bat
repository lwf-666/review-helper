@echo off
cd /d "%~dp0"
set "LLM_URL=https://api.openai-next.com/v1/chat/completions"
set "LLM_MODEL=gpt-6.2-sol"
set /p "LLM_KEY=Paste your key, then press Enter: "
start "" http://localhost:8000
python app.py
pause
