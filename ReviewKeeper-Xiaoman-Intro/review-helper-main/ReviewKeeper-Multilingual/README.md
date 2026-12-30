# 小店差评管家 · 多语言多模态版（单文件）

在 ReviewKeeper-Polished 基础上改造：整个应用整合为一份 `app.py`（内嵌前端界面与后端），保留原深绿商务界面，新增 5 种语言、图片上传分析、语音播报，无需安装任何第三方库。

## 栗小满版

小满的图像和交互已内嵌。更新已有项目时请先备份，保留本地的 config.json，替换同目录下的 app.py 后重启。上级目录的说明提供了测试步骤。

## 本地运行
1. 双击 `start.bat`，或命令行执行 `python app.py`，打开 http://localhost:8000
2. 需要 Python 3（终端 `python --version` 可查看）

## 配置大模型（密钥不进仓库）
在同目录新建 `config.json`（已被 `.gitignore` 忽略，不会提交）：
```json
{
  "LLM_URL": "https://api.openai-next.com/v1/chat/completions",
  "LLM_KEY": "你的 API Key",
  "LLM_MODEL": "gpt-6.2-sol",
  "LLM_VISION_MODEL": "gpt-6.2-sol"
}
```
- `LLM_VISION_MODEL` 可选，不填则用 `LLM_MODEL`
- 也可通过环境变量 `LLM_URL / LLM_KEY / LLM_MODEL` 配置，环境变量优先
- 未配置密钥时降级为中文关键词演示模式

## 功能
- **5 种语言**：简体中文 / English / 粵語 / Français / Русский，界面、示例、输入提示、分析结果、状态标签同步切换
- **多模态输入**：文字差评 + 图片上传（菜品 / 小票 / 评论截图，最多 4 张、单张 ≤5MB）
- **多模态输出**：结构化分析 + 问题分布条形图 + 浏览器语音播报（按所选语言，英文数字转英文单词）+ 可下载报告
- **安全**：手机号发送前脱敏；密钥仅留服务端；图片经格式与大小校验

## 文件
- `app.py` — 唯一核心文件
- `start.bat` — 一键启动
- `.gitignore` — 忽略 config.json，防止密钥泄露
