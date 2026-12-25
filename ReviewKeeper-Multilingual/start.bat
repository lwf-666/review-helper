@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "config.json" goto run
echo ====================================================
echo 首次使用：请粘贴你的 API Key 后按回车
echo （留空直接回车 = 使用关键词演示模式，无需密钥）
echo ====================================================
set "LLM_KEY="
set /p "LLM_KEY=API Key: "
if not defined LLM_KEY goto nkey
python -c "import json,os; k=os.environ['LLM_KEY']; c={'LLM_URL':'https://api.openai-next.com/v1/chat/completions','LLM_KEY':k,'LLM_MODEL':'gpt-6.2-sol','LLM_VISION_MODEL':'gpt-6.2-sol'}; json.dump(c,open('config.json','w',encoding='utf-8'),ensure_ascii=False,indent=2)"
echo 已保存配置到 config.json（请勿提交到 GitHub）。
goto run
:nkey
echo 未填写密钥，将以关键词演示模式运行。
:run
start "" "http://localhost:8000"
python app.py
pause
