# -*- coding: utf-8 -*-
"""探测当前 LLM 服务是否支持 /embeddings 接口（决定 RAG 能否升级为向量检索）。

用法（在 ReviewKeeper-Multilingual 目录下）：
    python probe_embedding.py

配置优先级：环境变量 LLM_URL / LLM_KEY → 同目录 config.json → 现场输入。
不修改任何文件，只打印探测结果。密钥只用于本次探测请求，不落盘。
"""
import json, os, sys, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "config.json")
DEFAULT_URL = "https://api.openai-next.com/v1/chat/completions"

cfg = {}
if os.path.exists(CFG):
    try:
        cfg = json.load(open(CFG, encoding="utf-8"))
        print("已读取配置文件:", CFG)
    except Exception as e:
        print("config.json 读取失败:", e)

url = os.environ.get("LLM_URL") or cfg.get("LLM_URL") or ""
key = os.environ.get("LLM_KEY") or cfg.get("LLM_KEY") or ""

if not url:
    url = DEFAULT_URL
    print("未配置 LLM_URL，使用默认地址:", url)
if not key:
    print("未找到 LLM_KEY（config.json 或环境变量都没有）。")
    print("请粘贴你的 API Key 后按回车（只用于本次探测，不会保存）：")
    try:
        key = input("API Key: ").strip()
    except EOFError:
        key = ""
    if not key:
        print("没有密钥，无法探测。")
        raise SystemExit(1)

# 从 chat completions 地址推导 embeddings 地址
# 例如 https://api.openai-next.com/v1/chat/completions -> https://api.openai-next.com/v1/embeddings
if "/chat/completions" in url:
    base = url.split("/chat/completions")[0]
else:
    base = url.rsplit("/", 1)[0]
emb_url = base.rstrip("/") + "/embeddings"

CANDIDATES = ["text-embedding-3-small", "text-embedding-ada-002", "bge-m3", "bge-large-zh", "text-embedding-3-large"]

print("推导出的 embeddings 接口:", emb_url)
print("尝试的模型:", ", ".join(CANDIDATES))
print("-" * 60)

ok = False
for model in CANDIDATES:
    body = json.dumps({"model": model, "input": ["头发 太咸 等很久"]}).encode("utf-8")
    req = urllib.request.Request(
        emb_url, body,
        {"Content-Type": "application/json",
         "Authorization": "Bearer " + key,
         "User-Agent": "Mozilla/5.0"})
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        data = json.loads(resp.read())
        emb = (data.get("data") or [{}])[0].get("embedding")
        if isinstance(emb, list) and emb:
            dim = len(emb)
            print(f"[OK]   {model:24s} 可用，向量维度 {dim}")
            ok = True
        else:
            print(f"[?]    {model:24s} 返回成功但无 embedding 字段")
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "ignore")[:160]
        except Exception:
            pass
        print(f"[FAIL] {model:24s} HTTP {e.code}: {detail or e.reason}")
    except Exception as e:
        print(f"[FAIL] {model:24s} {type(e).__name__}: {str(e)[:120]}")

print("-" * 60)
if ok:
    print("结论：支持 embeddings，可升级为向量检索（语义匹配更准）。")
else:
    print("结论：不支持或未找到可用模型。继续用当前的整词关键词检索即可，对差评场景已经够用。")
