# 小店差评管家
帮小餐饮店主从差评里找出本周最该改的问题，每条结论都能查到原始评价。

运行：`python app.py`，打开 http://localhost:8000（只需 Python 3，无需安装依赖）。
接大模型：设置 `LLM_URL`、`LLM_KEY`、`LLM_MODEL` 后再运行。密钥不要提交到 GitHub。

现状：已接入gpt-6.2 sol 模型。示例评价为虚构；尚未经商家试用；未实现每周对比。
