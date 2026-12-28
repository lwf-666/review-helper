# -*- coding: utf-8 -*-
"""RAG 离线自检（不联网、不花钱、不读写你的 config.json）。

用法（在本目录下）：
    python test_rag.py

验证三件事：
  1. knowledge_base.json 能加载，关键词检索能命中正确类别；
  2. 向量检索流程（_retrieve_vector）用假向量验证排序、阈值、缓存逻辑正确；
  3. embedding 接口失败时，_rag_context 能自动回退关键词检索。
"""
import importlib.util
import os
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("reviewkeeper_app", os.path.join(HERE, "app.py"))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)

FAILURES = []


def check(name, cond, detail=""):
    print(("  [PASS] " if cond else "  [FAIL] ") + name + ((" -> " + detail) if detail and not cond else ""))
    if not cond:
        FAILURES.append(name)


print("知识库条目数:", len(app.KNOWLEDGE))
check("知识库已加载(>=10 条)", len(app.KNOWLEDGE) >= 10)

print("\n1) 关键词检索")
cases = {
    "汤太咸了，喝不下去。": "口味问题",
    "菜里吃出一根头发，再也不来了。": "卫生与异物",
    "等了四十分钟才上菜，催了两次。": "等待时间过长",
    "店员态度很不耐烦。": "服务态度差",
    "外卖洒了，还少送了一份。": "外卖/配送问题",
}
for review, expected in cases.items():
    hits = app._retrieve([review])
    got = hits[0][1]["topic"] if hits else "(none)"
    check(f"{review} -> {expected}", got == expected, "got: " + got)

print("\n2) embeddings 地址推导")
os.environ["LLM_URL"] = "https://api.openai-next.com/v1/chat/completions"
os.environ.pop("LLM_EMBED_URL", None)
check("chat/completions -> embeddings",
      app._embed_url() == "https://api.openai-next.com/v1/embeddings", app._embed_url())

print("\n3) 向量检索（假向量模拟，只验证代码逻辑）")
CUES = ["头发", "卫生", "异物", "太咸", "口味", "等", "慢", "态度", "不耐烦", "贵", "外卖", "分量", "漏", "天气"]


def fake_embed(texts):
    out = []
    for t in texts:
        t = str(t)
        out.append([float(t.count(c)) for c in CUES] + [0.001])
    return out


app._embed = fake_embed
app.EMBED_MODEL = "test-model"
app.VECTOR_CACHE = os.path.join(tempfile.gettempdir(), "reviewkeeper_test_vectors.json")
try:
    os.remove(app.VECTOR_CACHE)
except OSError:
    pass
os.environ["LLM_KEY"] = "dummy-for-test"

hits = app._retrieve_vector(["菜里吃出一根头发，太恶心了"], k=3)
check("向量检索能返回结果", bool(hits), repr(hits))
if hits:
    check("向量检索 top1 = 卫生与异物", hits[0][1]["topic"] == "卫生与异物", hits[0][1]["topic"])
check("向量缓存文件已生成", os.path.exists(app.VECTOR_CACHE))

# 再查一次：应走缓存，不应再调用 _embed 计算知识条目（只嵌入查询）
calls = []
_orig_embed = app._embed


def counting_embed(texts):
    calls.append(len(texts))
    return _orig_embed(texts)


app._embed = counting_embed
hits2 = app._retrieve_vector(["菜品里有头发"], k=3)
check("第二次命中缓存（embedding 只发 1 次查询）", calls == [1], repr(calls))

# 无关文本 + 阈值过滤：不该硬塞知识
hits3 = app._retrieve_vector(["今天天气不错"], k=3)
check("无关文本不过阈值 -> 空", hits3 == [], repr([(round(s, 2), e["topic"]) for s, e in hits3 or []]))

print("\n4) embedding 失败自动回退关键词检索")
app._embed = lambda texts: (_ for _ in ()).throw(RuntimeError("boom"))
ctx = app._rag_context(["菜里吃出一根头发"])
check("回退后仍注入了知识", "卫生与异物" in ctx, ctx[:80])

try:
    os.remove(app.VECTOR_CACHE)
except OSError:
    pass

print("\n" + ("全部通过 ✅" if not FAILURES else f"有 {len(FAILURES)} 项失败: {FAILURES}"))
raise SystemExit(0 if not FAILURES else 1)
