# -*- coding: utf-8 -*-
"""图片差评计数回归自检（不联网、不调用真实模型、不写本地状态文件）。

用法（在本目录下）：
    python test_image_reviews.py

验证：模型返回的图片评价会并入 reviews 并建立原文依据；重复项、无效编号、
手机号脱敏、200 条上限以及纯文字输入和模型失败降级都保持正确。
"""
import importlib.util
import json
import os
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("reviewkeeper_app", os.path.join(HERE, "app.py"))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)

FAILURES = []


def check(name, cond, detail=""):
    print(("  [PASS] " if cond else "  [FAIL] ") + name + ((" -> " + str(detail)) if detail and not cond else ""))
    if not cond:
        FAILURES.append(name)


class FakeResponse:
    def __init__(self, content):
        self.data = json.dumps({"choices": [{"message": {"content": content}}]}).encode("utf-8")

    def read(self, *args, **kwargs):
        return self.data


def run_analyze(reviews, images, model_content, lang="zh"):
    """用假的模型响应走 analyze() 的完整解析流程，并记录发出的请求。"""
    captured, scheduled = {}, []

    def fake_urlopen(req, timeout=None):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        content = captured["body"]["messages"][0]["content"]
        captured["text"] = " ".join(part.get("text", "") for part in content if part.get("type") == "text")
        captured["image_count"] = sum(1 for part in content if part.get("type") == "image_url")
        if isinstance(model_content, Exception):
            raise model_content
        raw = model_content if isinstance(model_content, str) else json.dumps(model_content, ensure_ascii=False)
        return FakeResponse(raw)

    with mock.patch.dict(os.environ, {
        "LLM_KEY": "dummy-for-test",
        "LLM_URL": "https://example.invalid/v1/chat/completions",
    }):
        os.environ.pop("LLM_VISION_MODEL", None)
        with mock.patch.object(app, "_rag_context", return_value=""), \
                mock.patch.object(app.urllib.request, "urlopen", side_effect=fake_urlopen), \
                mock.patch.object(app, "_schedule_learn", side_effect=lambda rows: scheduled.append(list(rows))):
            result = app.analyze(reviews, images, lang)
    return result, captured, scheduled


IMAGE = ["data:image/png;base64,AAAA"]

print("1) 只上传评论截图：自动转写并计入差评总数")
extracted = ["等了快一个小时才上菜，饿得不行了。", "汤里有一根头发，恶心死了。"]
structured = {
    "image_reviews": extracted,
    "items": [
        {"topic": "等待时间过长", "ids": [], "image_ids": [0],
         "action": "高峰期提前备料并告知预计时间。", "reply": "抱歉让您久等了。"},
        {"topic": "卫生与异物", "ids": [], "image_ids": [1],
         "action": "立即核查后厨与餐具。", "reply": "非常抱歉，请私信具体时间。"},
    ],
}


def test_image_only():
    payload = "```json\n" + json.dumps(structured, ensure_ascii=False) + "\n```"
    result, captured, scheduled = run_analyze([], IMAGE, payload)
    check("模式仍为大模型分析", result["mode"] == "大模型分析", result["mode"])
    check("差评总数 = 图片中的 2 条", len(result["reviews"]) == 2, result["reviews"])
    check("图片转写结果已返回用于更新输入框", result["imageReviews"] == extracted, result["imageReviews"])
    check("两条评价都计入统计并带原文依据", [it["ids"] for it in result["items"]] == [[0], [1]], result["items"])
    check("自动学习拿到合并后的评价", scheduled == [extracted], scheduled)
    check("提示词要求同时转写并分类", all(s in captured["text"] for s in ("image_reviews", "image_ids", "Return ONLY a JSON object")))
    check("原图片仍随请求发送", captured["image_count"] == 1, captured)


test_image_only()

print("\n2) 图文混合：去重、无效编号过滤、手机号脱敏")
mixed = {
    "image_reviews": ["汤太咸了。", "等了四十分钟才上菜。", "", "等了四十分钟才上菜。", "电话13800138000等了四十分钟。"],
    "items": [
        {"topic": "口味问题", "ids": [0], "image_ids": [0], "action": "a", "reply": "b"},
        {"topic": "等待时间过长", "ids": [], "image_ids": [1, 3, 99, -1, "1"], "action": "a", "reply": "b"},
        {"topic": "联系方式", "ids": [], "image_ids": [4], "action": "a", "reply": "b"},
        {"topic": "缺字段", "ids": [], "image_ids": [0]},
    ],
}
result, _, scheduled = run_analyze(["汤太咸了。"], IMAGE, mixed)
check("重复转写不重复计数", len(result["reviews"]) == 3, result["reviews"])
check("只返回新增且去重后的图片评价", result["imageReviews"] == ["等了四十分钟才上菜。", "电话[手机号]等了四十分钟。"], result["imageReviews"])
check("纯文字编号与图片编号都正确映射", [it["ids"] for it in result["items"]] == [[0], [1], [2]], result["items"])
check("缺字段的脏结果被忽略", [it["topic"] for it in result["items"]] == ["口味问题", "等待时间过长", "联系方式"], result["items"])
check("图片原文的手机号已脱敏", result["reviews"][2] == "电话[手机号]等了四十分钟。", result["reviews"][2])
check("自动学习不会少算图片评价", len(scheduled[0]) == 3 if scheduled else False, scheduled)

print("\n3) 纯文字输入保持原有数组协议和统计")
legacy = [{"topic": "口味问题", "ids": [0], "action": "a", "reply": "b"}]
result, captured, _ = run_analyze(["汤太咸了。"], [], legacy)
check("纯文字模式仍为数组请求", "Return ONLY a JSON array" in captured["text"], captured["text"][-120:])
check("纯文字评价与依据不变", result["reviews"] == ["汤太咸了。"] and result["items"][0]["ids"] == [0], result)
check("纯文字不额外追加图片评价", result["imageReviews"] == [], result["imageReviews"])

print("\n4) 模型失败时保留原降级逻辑，不把图片内容冒充为已记录差评")
result, _, scheduled = run_analyze([], IMAGE, RuntimeError("boom"))
check("降级为关键词模式", result["mode"] == "关键词演示模式" and result["items"] == [], result)
check("降级提示仍说明图片分析需大模型", "图片分析需大模型" in result["note"], result["note"])
check("失败时评价数不被虚构", result["reviews"] == [] and result["imageReviews"] == [], result)
check("失败时不触发自动学习", scheduled == [], scheduled)

print("\n5) 单批最多 200 条的保护对图片转写同样有效")
result, _, _ = run_analyze(["原文"] * 199, IMAGE, {
    "image_reviews": ["图片评价一", "图片评价二"],
    "items": [{"topic": "其他", "ids": [], "image_ids": [0, 1], "action": "a", "reply": "b"}],
})
check("合并后总数不超过 200", len(result["reviews"]) == 200, len(result["reviews"]))
check("只保留在名额内的图片评价", result["imageReviews"] == ["图片评价一"], result["imageReviews"])
check("被截断评价的编号不会被引用", result["items"][0]["ids"] == [199], result["items"])

print("\n6) JSON 解析兼容代码围栏并拒绝非 JSON")
check("可解析 fenced JSON", app._parse_llm_json("```json\n{\"a\": 1}\n```", True) == {"a": 1})
try:
    app._parse_llm_json("没有 JSON", True)
    check("非 JSON 会抛出异常", False)
except ValueError:
    check("非 JSON 会抛出异常", True)

print("\n" + ("全部通过 ✅" if not FAILURES else f"有 {len(FAILURES)} 项失败: {FAILURES}"))
raise SystemExit(0 if not FAILURES else 1)
