# -*- coding: utf-8 -*-
"""自动学习离线自检（不联网、不花钱、不改你的真实知识库）。

用法（在本目录下）：
    python test_learn.py

在临时目录副本里模拟：差评累积到阈值 -> 模型（假）提出新类型 -> 校验通过 -> 写入知识库副本 -> 下次可检索。
"""
import importlib.util
import json
import os
import shutil
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("reviewkeeper_app", os.path.join(HERE, "app.py"))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)

FAILURES = []


def check(name, cond, detail=""):
    print(("  [PASS] " if cond else "  [FAIL] ") + name + ((" -> " + str(detail)) if detail and not cond else ""))
    if not cond:
        FAILURES.append(name)


tmp = tempfile.mkdtemp(prefix="rk_learn_test_")
shutil.copy(os.path.join(HERE, "knowledge_base.json"), os.path.join(tmp, "knowledge_base.json"))
app.HERE = tmp                                    # 所有读写都指向临时副本
app.LEARN_STATE = os.path.join(tmp, "learning_state.json")
app.KNOWLEDGE = app._load_knowledge()
os.environ["LLM_KEY"] = "dummy-for-test"
os.environ["LLM_URL"] = "https://example.invalid/v1/chat/completions"
os.environ["LLM_LEARN_EVERY"] = "3"
os.environ["LLM_LEARN_MIN"] = "3"

ORIGINAL_COUNT = len(app.KNOWLEDGE)
REVIEWS = [
    "店里的狗叫了一整晚，宠物没人管，太吵了。",
    "带狗狗的客人不牵绳，狗叫得很凶，宠物影响到别人。",
    "隔壁桌的狗一直叫，宠物主人不管，狗叫影响用餐。",
]

calls = []


def fake_ask(recent, min_ev):
    calls.append(list(recent))
    idx = [i for i, r in enumerate(recent) if "狗" in r]
    if len(idx) < min_ev:
        return []
    return [{
        "topic": "宠物扰民",
        "keywords": ["狗叫", "宠物"],
        "action": "安排宠物远离其他顾客的座位，并提醒宠物主人看管。",
        "reply": "抱歉狗狗叫影响了您用餐，我们会和宠物主人沟通并调整座位。",
        "evidence": idx,
    }]


app._ask_new_entries = fake_ask

print("初始知识条目数:", ORIGINAL_COUNT)

print("\n1) 差评数量不够阈值时不会触发学习")
app._learn_worker(REVIEWS[:1])
check("未满 LLM_LEARN_EVERY=3，不调用模型", len(calls) == 0, calls)
st = json.load(open(app.LEARN_STATE, encoding="utf-8"))
check("差评已记入本地历史", len(st.get("history", [])) == 1, st)

print("\n2) 累积到阈值后触发：模型发现新类型 -> 自动写入知识库")
app._learn_worker(REVIEWS[1:])
check("触发了一次模型检查", len(calls) == 1, len(calls))
kb = json.load(open(os.path.join(tmp, "knowledge_base.json"), encoding="utf-8"))
topics = [e["topic"] for e in kb["entries"]]
check("知识库副本新增 1 条", len(topics) == ORIGINAL_COUNT + 1, len(topics))
check("新条目 topic 正确", "宠物扰民" in topics, topics[-3:])
new = [e for e in kb["entries"] if e.get("topic") == "宠物扰民"]
check("新条目带 origin=auto 标记", bool(new) and new[0].get("origin") == "auto", new[:1])
check("新条目含 keywords/action/reply", bool(new) and all(new[0].get(k) for k in ("keywords", "action", "reply")), new[:1])
check("内存知识库已热更新", any(e["topic"] == "宠物扰民" for e in app.KNOWLEDGE))
check("真实项目知识库未被改动", len(json.load(open(os.path.join(HERE, "knowledge_base.json"), encoding="utf-8"))["entries"]) == ORIGINAL_COUNT)

print("\n3) 重复类型不会重复收录")
app._learn_worker(["又一只狗在叫，宠物又闹了，狗叫不停。", "狗叫扰民，宠物乱跑很吵。", "狗叫太吵，宠物太多。"])
check("再次触发检查", len(calls) == 2, len(calls))
kb = json.load(open(os.path.join(tmp, "knowledge_base.json"), encoding="utf-8"))
check("知识库条目数未增加", len(kb["entries"]) == ORIGINAL_COUNT + 1, len(kb["entries"]))

print("\n4) 校验防呆")
raw = [
    {"topic": "证据不足类", "keywords": ["狗叫"], "action": "a", "reply": "b", "evidence": [0]},
    {"topic": "编造关键词类", "keywords": ["根本没有的词"], "action": "a", "reply": "b", "evidence": [0, 1, 2]},
    {"topic": "口味问题", "keywords": ["狗叫"], "action": "a", "reply": "b", "evidence": [0, 1, 2]},
    {"topic": "缺字段类", "keywords": ["狗叫"], "evidence": [0, 1, 2]},
]
cleaned = app._clean_learn_items(raw, REVIEWS, 3)
check("证据不足/关键词编造/重名/缺字段 全部被拒", cleaned == [], cleaned)

print("\n5) 无关新输入不会污染知识库")
before = len(app.KNOWLEDGE)
app._learn_worker(["今天天气很好。", "服务员很热情。", "菜上得很快，谢谢。"])
check("没有新类型时知识库不变", len(app.KNOWLEDGE) == before, len(app.KNOWLEDGE))

shutil.rmtree(tmp, ignore_errors=True)
print("\n" + ("全部通过 ✅" if not FAILURES else f"有 {len(FAILURES)} 项失败: {FAILURES}"))
raise SystemExit(0 if not FAILURES else 1)
