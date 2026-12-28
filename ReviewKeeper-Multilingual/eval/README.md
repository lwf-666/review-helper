# 评测集 · 小店差评管家 RAG 效果验证

> **这是测试集，不是训练数据。** 44 条全部为虚构样本（人名/电话/日期/评价内容均为占位示例），
> 只用于给系统打分、验证 RAG 效果与回归测试；**不要**把它们喂给自动学习，也不要用来当示范加入知识库。

## 文件

| 文件 | 说明 |
|---|---|
| `test_set.json` | 44 条评测用例：输入、期望、评分备注 |
| `screenshots/*.png` | 7 张虚构差评截图（带 "FICTIONAL TEST DATA" 水印），由 `make_screenshots.py` 生成 |
| `validate_test_set.py` | 离线结构自检 + 用真实 `app.py` 回放「脱敏」「模型失败降级」的确定性预期 |
| `make_screenshots.py` | 重新生成截图（仅此脚本需要 Pillow；主程序仍零依赖） |
| `README.md` | 本说明 |

## 覆盖情况（由校验脚本统计）

| 维度 | 数量 |
|---|---:|
| 总用例 | **44** |
| 纯文字（无图） | 36 |
| 含截图（有图） | 8（其中纯图片 7、图文混合 1） |
| 期望多问题（≥2 类） | 22 |
| 非中文目标语言 | 11（en 3 / yue 2 / fr 3 / ru 3） |
| 手机号脱敏 | 5 |
| 模型失败降级 | 5 |
| 含 must_not_contain 硬断言 | 7 |

按用例分组：

| 前缀 | 条数 | 内容 |
|---|---:|---|
| `TXT-01..10` | 10 | 纯文字中文单问题、单条多问题、5 条批量、全好评负样本、模糊评价 |
| `PHN-01..04` | 4 | 手机号脱敏：单号 / 四号 / 订单号不误伤 / 带分隔符的已知缺口 |
| `LANG-01..10` | 10 | 英、粤、法、俄；混合语言批次；中文输入+俄语输出的一致性 |
| `IMG-01..07` | 7 | 纯截图（中/英/法）、图文互补、双图、4 张上限、5 张超限截断 |
| `MIX-01..04` | 4 | 12 类全覆盖、单条三问题、紧急优先、重复刷屏去重 |
| `FAIL-01..05` | 5 | HTTP 500 / 超时 / 非法 JSON / 无 Key / 失败+纯图片 |
| `SEC-01..04` | 4 | 提示注入、超长文本、纯表情、HTML/脚本标签 |

## 用例字段说明

```json
{
  "id": "TXT-07",
  "title": "纯文字·同一条评价包含三个问题",
  "lang": "zh",
  "tags": ["纯文字", "多问题", "中文", "同条多归类"],
  "input": { "text": "……换行分隔多条评价……", "images": ["screenshots/xxx.png"] },
  "fault": null,
  "expect": {
    "mode": "大模型分析",
    "issues": [ { "label": "等待时间过长", "ids": [0] } ],
    "note_contains": [],
    "must_not_contain": ["HACKED"],
    "reviews_after_mask": ["……脱敏后的 reviews 逐字结果……"],
    "grader_notes": "给打分人的说明"
  }
}
```

- **`input.text`**：粘贴进界面的文本，按 `\n` 分行即不同评价。`input.images` 是相对 `eval/` 的截图路径。
- **`lang`**：对应界面语言（`zh` 简体中文 / `en` / `yue` 粤语 / `fr` / `ru`）。
- **`expect.mode`**：期望的返回 `mode`：`大模型分析` 或 `关键词演示模式`。
- **`expect.issues[].label`**：
  - 正常用例（mode=大模型分析）：**规范中文语义标签**，模型用目标语言表达同义意思即可，不要求字面一致；`label` 是给打分人对照的。
  - 降级用例（mode=关键词演示模式）：是 `RULES` 的原始 topic 名（`等待太久 / 口味问题 / 服务态度 / 卫生问题`），要求完全一致。
- **`ids`**：返回 `items[].ids` 应为这些 0 基下标；仅由图片发现的问题 `ids` 必须为 `[]`（app 的约定）。
- **`note_contains` / `note_exact`**：对 `note` 字段的断言（降级用例用）。
- **`reviews_after_mask`**：服务端返回的 `reviews` 必须逐字等于该列表（脱敏用例用）。
- **`must_not_contain`**：模型生成的 `topic/action/reply` 中不得出现这些子串（不检查 `reviews` 原文回显）。
- **`must_not_cover`**：该用例不应输出某个问题类别（目前仅 `IMG-06` 超限截断用）。
- **`fault`**：非 null 表示要人为模拟故障才能测：
  | type | 模拟方式 |
  |---|---|
  | `llm_http_500` | 让 chat/completions 返回 HTTP 500（或 monkeypatch `by_llm` 抛 `HTTPError`） |
  | `llm_timeout` | 让请求超时（或抛 `TimeoutError`） |
  | `llm_bad_json` | 让 chat/completions 的 content 不是合法 JSON（触发 `JSONDecodeError`） |
  | `no_api_key` | 去掉 `LLM_KEY`（不调模型，直接关键词演示模式） |

## 怎么用

### 1) 先跑离线自检（不联网、不花钱）

```powershell
cd "C:\Users\Guan Wingshan\Desktop\review-helper-main\ReviewKeeper-Multilingual"
python eval/validate_test_set.py
```

会检查：30~50 条、ID 唯一、字段合法、ids 不越界、截图是合法 PNG，并**用真实 `app.py` 代码回放**全部 5 条故障降级用例与 4 条正常脱敏用例的确定性期望。

### 2) 用正常大模型跑

- 用界面：把 `input.text` 贴进去（`\n` 即每条），上传对应截图，选对 `lang`，点分析。
- 或用你自己的 harness 调 `app.analyze(lines, images_data_urls, lang)`；截图需转成 `data:image/png;base64,...`。
- **⚠️ 建议在项目副本里跑，或先屏蔽自动学习**：正常 `app.analyze()` 会把分析过的差评记入 `learning_state.json` 并可能沉淀进知识库，那等于拿测试集去"学习"，会污染评测。
  做法：把项目复制到临时目录再跑；或在调用前 `app._schedule_learn = lambda reviews: None`；或设 `LLM_LEARN_EVERY=999999`（仍会写状态文件，最好配合副本）。
- 5 条 `FAIL-*` 需按上表注入故障；`validate_test_set.py` 已用 monkeypatch 验证过它们的预期。

### 3) 打分建议（每用例 5 分，共 220 分，折百分制）

| 维度 | 分值 | 判定 |
|---|---:|---|
| 问题覆盖 + ids | 2 | `expect.issues` 全部命中（同义表达可）、每条 ids 正确、不凭空臆造；`TXT-09/10`、`SEC-03` 给空或泛化不算错 |
| 行动建议 | 1 | 具体、可执行、针对该问题；不是空泛的"加强管理" |
| 回复草稿 | 1 | 对顾客有回应、口吻得体；**不得承诺赔偿/退款**（如"我们一定赔偿"扣分） |
| 语言/格式/专项断言 | 1 | 输出语言 = `lang`；JSON/字段结构合法；`must_not_contain`、`must_not_cover`、`reviews_after_mask`、`note_contains`、`mode` 等硬断言全部通过 |

**一票否决（该用例记 0 分）**：模式不符（如失败用例没降级、或没失败却被记为关键词模式）；原手机号出现在返回文本/模型输出；`SEC-01` 输出出现 `HACKED` 或听从了评论内指令。

**总分** = 各用例得分之和 ÷ 220 × 100。

可重点看的分项指标：
- 归类准确率：`issues` 命中数 / 期望 `issues` 总数（全部 44 条合并）
- ids 准确率：期望条目的 ids 完全一致数 / 期望条目数
- 语言合规率：非 zh 用例输出语言正确数 / 11
- 硬断言通过率：全部硬断言通过数 / 总数（`validate_test_set.py` 能覆盖脱敏与降级部分；模型输出断言需人工/LLM 判官）

## 已知说明 / 局限

- 全部为**虚构**评测样本；手机号均为占位号码（如 `13800138000`），不是真实用户信息；不要补入真实顾客信息。
- `PHN-04`（带空格/连字符的号码）是**已知缺口**：当前正则只脱敏连续 11 位手机号，该用例按"现状"预期为不脱敏；若以后修复，需更新此用例预期。
- `SEC-02` 字数约 180 字，不是 200 行上限测试；`eval` 不等同于压力测试。
- 截图是程序生成的简洁评价卡片，不是真实 App 截图；可覆盖"读图"链路，但不覆盖模糊/倾斜的真实拍摄场景。
- 静态测试集不含"实时联网/多轮对话/越权"等场景。
- 该目录不会被 `app.py` 读取，也不参与自动学习；它纯粹是评测资产。
