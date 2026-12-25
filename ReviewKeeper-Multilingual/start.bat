@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "config.json" goto clean
echo ====================================================
echo 首次使用：请粘贴你的 API Key 后按回车
echo （留空直接回车 = 使用关键词演示模式，无需密钥）
echo ====================================================
set "LLM_KEY="
set /p "LLM_KEY=API Key: "
if not defined LLM_KEY goto nkey
python -c "import json,os; k=os.environ['LLM_KEY']; c={'LLM_URL':'https://api.openai-next.com/v1/chat/completions','LLM_KEY':k,'LLM_MODEL':'gpt-6.2-sol','LLM_VISION_MODEL':'gpt-6.2-sol'}; json.dump(c,open('config.json','w',encoding='utf-8'),ensure_ascii=False,indent=2)"
echo 已保存配置到 config.json（请勿提交到 GitHub）。
goto clean
:nkey
echo 未填写密钥，将以关键词演示模式运行。
:clean
rem 结束占用 8000 端口的旧服务，并等待端口释放
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000" ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1
timeout /t 1 /nobreak >nul
echo 正在启动服务，请稍候…
start "ReviewKeeper Server" /min python app.py
set /a n=0
:wait
timeout /t 1 /nobreak >nul
netstat -ano | findstr ":8000" | findstr "LISTENING" >nul
if not errorlevel 1 goto ready
set /a n+=1
if %n% LSS 15 goto wait
echo 服务启动超时，请确认已安装 Python 3 后重试。
pause
exit /b
:ready
start "" "http://localhost:8000"
echo 服务已就绪，浏览器已打开。关闭「ReviewKeeper Server」窗口即可停止服务。
pause
