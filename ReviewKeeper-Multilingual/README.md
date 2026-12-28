# 小店差评管家 · 多语言多模态版（单文件）

在 ReviewKeeper-Polished 基础上改造：整个应用整合为一份 `app.py`（内嵌前端界面与后端），保留原深绿商务界面，新增 5 种语言、图片上传分析、语音播报，无需安装任何第三方库。

## 在线演示
https://review-helper-29896.app.workbuddy.host/?sharecode=V6LZNNLP3U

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
  "LLM_VISION_MODEL": "gpt-6.2-sol",
  "LLM_EMBED_MODEL": "text-embedding-3-small"
}
```
- `LLM_VISION_MODEL` 可选，不填则用 `LLM_MODEL`
- `LLM_EMBED_MODEL` 可选，默认 `text-embedding-3-small`（RAG 向量检索用）
- `LLM_EMBED_URL` 可选，不填则自动从 `LLM_URL` 推导（`/chat/completions` → `/embeddings`）
- `LLM_RAG_MIN` 可选，语义相似度阈值，默认 0.30
- 也可通过环境变量 `LLM_URL / LLM_KEY / LLM_MODEL` 配置，环境变量优先
- 未配置密钥时降级为中文关键词演示模式

## RAG 知识库（让分析更准）
- `knowledge_base.json` — 可编辑的通用差评知识库：每个条目含 `topic / keywords / action / reply`
- 分析时先检索最相关的 3 条知识注入 prompt：优先**向量检索**（调用 `/embeddings`），失败或无结果自动回退**关键词检索**
- 向量缓存在 `knowledge_vectors.json`（自动生成，可删，下次重算；知识库改了只重算改动项）
- 想加店铺专属经验：直接往 `knowledge_base.json` 的 `entries` 里加条目即可，重启服务生效
- 探测接口是否支持 embeddings：`python probe_embedding.py`（不修改任何文件）
- 想核对你的知识库能否被正确检索：`python test_rag.py`（离线自检）

## 自动学习（自助长出新知识条目）
- 每次大模型分析后，差评原文会记入本地 `learning_state.json`（只在本机，已被 `.gitignore` 忽略）
- 每新累积 `LLM_LEARN_EVERY` 条（默认 5）差评，后台让模型检查：有没有**反复出现 ≥ `LLM_LEARN_MIN` 次（默认 3）且现有类别没覆盖**的新类型
- 有就自动生成 `topic / keywords / action / reply` 并**追加**进 `knowledge_base.json`（带 `"origin":"auto"` 和 `learned_at`），下次分析立即被检索参考
- 防呆：关键词必须原样出现在所引用的差评里、证据不足或与现有类别重名的不收、每次最多收 3 类、只追加不覆盖手写条目
- 控制台会打印 `[学习] 自动新增 N 类: ...` 或 `[学习] 本次检查：没有需要补充的新类型`
- 想关掉：`config.json` 或环境变量设 `LLM_LEARN_EVERY` 为一个很大的数（如 9999）
- 这不是训练模型权重，而是给知识库自动续页（模型"记住"的方式是写入手册，不是改参数）
- 想清空记忆：删除 `learning_state.json` 即可（已学进知识库的条目会留在 `knowledge_base.json`，可手动删）

## 功能
- **5 种语言**：简体中文 / English / 粵語 / Français / Русский，界面、示例、输入提示、分析结果、状态标签同步切换
- **多模态输入**：文字差评 + 图片上传（菜品 / 小票 / 评论截图，最多 4 张、单张 ≤5MB）
- **多模态输出**：结构化分析 + 问题分布条形图 + 浏览器语音播报（按所选语言，英文数字转英文单词）+ 可下载报告
- **安全**：手机号发送前脱敏；密钥仅留服务端；图片经格式与大小校验

## 文件
- `app.py` — 唯一核心文件
- `knowledge_base.json` — RAG 知识库（可手改，也会被自动学习追加新条目）
- `knowledge_vectors.json` — 自动生成的向量缓存（可删）
- `learning_state.json` — 自动学习的差评累积状态（可删）
- `probe_embedding.py` / `test_rag.py` / `test_learn.py` — 探测与离线自检脚本
- `eval/` — 44 条虚构评测样本（`test_set.json` + `screenshots/` + 说明与校验脚本），仅用于打分验证，不是训练数据；见 `eval/README.md`
- `start.bat` — 一键启动
- `.gitignore` — 忽略 config.json 及本地状态文件，防止密钥/差评泄露
