# 小店差评管家
帮小餐饮店主从差评里找出本周最该改的问题，每条结论都能查到原始评价。

## 支持语言
中文、英语、粤语、法语、俄语

## 运行方法
需要 Python 3，无需安装第三方库。

1. 下载本仓库（Code → Download ZIP）并解压
2. 进入目录：`cd ReviewKeeper-Multilingual`
3. 在该目录新建 `config.json`，填入自己的接口信息（不要上传）：
   ```json
   {"LLM_URL": "接口地址", "LLM_KEY": "你的密钥", "LLM_MODEL": "gpt-6.2-sol"}
   ```
4. 运行 `python app.py`，打开 http://localhost:8000

## 示例
**输入：**
中午等了四十分钟才上菜，催了两次。
汤太咸了，喝不下去。


**输出：**
<img width="1025" height="524" alt="image" src="https://github.com/user-attachments/assets/56e8d924-0518-42aa-b960-c938fab234be" />
本周午市试行出餐提醒：下单满20分钟仍未上菜时，由前厅向后厨确认进度，并主动告知顾客预计还需等多久。
本周按标准配方称量盐和其他调味料，由值班厨师在每锅汤出餐前试味，发现偏咸就先调整再上桌。
