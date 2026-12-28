# -*- coding: utf-8 -*-
"""评测集离线自检（不联网、不花钱、不改任何项目文件）。

用法（在 ReviewKeeper-Multilingual 目录下）：
    python eval/validate_test_set.py

检查内容：
  1. 测试集结构：30~50 条、ID 唯一、字段齐全、语言合法、ids 不越界；
  2. 覆盖度：纯文字 / 截图 / 多问题 / 多语言 / 手机号脱敏 / 模型失败；
  3. 截图文件存在且是合法 PNG；
  4. 用真实 app.py 代码回放「脱敏」和「模型失败降级」的确定性预期（monkeypatch 模拟故障）。
"""
import base64
import collections
import importlib.util
import json
import os
import re
import sys
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(HERE, "test_set.json")

FAILURES = []


def check(name, cond, detail=""):
    if not cond:
        FAILURES.append(name)
    # 详细的失败原因后置打印
    if not cond:
        print("  [FAIL] %s%s" % (name, (" -> " + str(detail)) if detail else ""))
    return bool(cond)


def ok_group(title):
    print("\n== " + title + " ==")


with open(DATA, encoding="utf-8") as f:
    data = json.load(f)
cases = data["cases"]
meta = data.get("meta", {})

ok_group("1. 结构与规模")
check("30 <= 测试集条数 <= 50", 30 <= len(cases) <= 50, len(cases))
check("meta.total_cases 与实际一致", meta.get("total_cases") == len(cases), meta.get("total_cases"))
ids = [c.get("id") for c in cases]
check("ID 无重复", len(ids) == len(set(ids)))
check("ID 无空值", all(ids))
ALLOWED_LANGS = {"zh", "en", "yue", "fr", "ru"}
for c in cases:
    cid = c.get("id", "?")
    check(f"{cid}: 必填字段齐全", all(k in c for k in ("id", "title", "lang", "tags", "input", "fault", "expect")))
    check(f"{cid}: lang 合法", c.get("lang") in ALLOWED_LANGS, c.get("lang"))
    inp, exp = c["input"], c["expect"]
    check(f"{cid}: input.text 是字符串", isinstance(inp.get("text"), str))
    check(f"{cid}: input.images 是列表", isinstance(inp.get("images"), list))
    lines = [l for l in inp["text"].splitlines() if l.strip()]
    check(f"{cid}: 文本行数 <= 200", len(lines) <= 200, len(lines))
    check(f"{cid}: 图片数 <= 5", len(inp["images"]) <= 5, len(inp["images"]))
    for rel in inp["images"]:
        p = os.path.join(HERE, rel)
        exists = os.path.isfile(p)
        if not check(f"{cid}: 图片存在 {rel}", exists):
            continue
        with open(p, "rb") as ff:
            sig = ff.read(8)
        check(f"{cid}: PNG 文件头正确 {rel}", sig == b"\x89PNG\r\n\x1a\n")
        check(f"{cid}: 图片 <= 5MB {rel}", os.path.getsize(p) <= 5_000_000)
    check(f"{cid}: expect.mode 合法", exp.get("mode") in ("大模型分析", "关键词演示模式"))
    check(f"{cid}: expect.issues 是列表", isinstance(exp.get("issues"), list))
    for it in exp.get("issues", []):
        check(f"{cid}: issue 有 label/ids", isinstance(it.get("label"), str) and isinstance(it.get("ids"), list))
        for i in it.get("ids", []):
            check(f"{cid}: ids 不越界", isinstance(i, int) and 0 <= i < len(lines), i)
    if c.get("fault") is None:
        check(f"{cid}: 无故障时预期大模型分析", exp.get("mode") == "大模型分析", exp.get("mode"))
    else:
        check(f"{cid}: 有故障时预期关键词降级", exp.get("mode") == "关键词演示模式", exp.get("mode"))
        check(f"{cid}: 故障类型已定义", c["fault"].get("type") in
              ("llm_http_500", "llm_timeout", "llm_bad_json", "no_api_key"), c["fault"])

# 覆盖度
ok_group("2. 覆盖度统计")
cats = collections.OrderedDict()
cats["纯文字（无图）"] = sum(1 for c in cases if not c["input"]["images"] and c["input"]["text"].strip())
cats["含截图（有图）"] = sum(1 for c in cases if c["input"]["images"])
cats["纯图片（无文字）"] = sum(1 for c in cases if c["input"]["images"] and not c["input"]["text"].strip())
cats["图文混合"] = sum(1 for c in cases if c["input"]["images"] and c["input"]["text"].strip())
cats["期望多问题（>=2 类）"] = sum(1 for c in cases if len(c["expect"].get("issues", [])) >= 2)
cats["非中文目标语言"] = sum(1 for c in cases if c["lang"] != "zh")
cats["手机号脱敏"] = sum(1 for c in cases if "reviews_after_mask" in c["expect"])
cats["模型失败降级"] = sum(1 for c in cases if c.get("fault"))
cats["带 must_not_contain 断言"] = sum(1 for c in cases if c["expect"].get("must_not_contain"))
for k, v in cats.items():
    print("  %-24s %d" % (k, v))
langs = collections.Counter(c["lang"] for c in cases)
print("  语言分布:", dict(langs))
check("有纯文字用例", cats["纯文字（无图）"] >= 15, cats["纯文字（无图）"])
check("有截图用例", cats["含截图（有图）"] >= 5, cats["含截图（有图）"])
check("有纯图片用例", cats["纯图片（无文字）"] >= 2)
check("有图文混合用例", cats["图文混合"] >= 1)
check("有多问题用例（>=10）", cats["期望多问题（>=2 类）"] >= 10, cats["期望多问题（>=2 类）"])
for lg in ("zh", "en", "yue", "fr", "ru"):
    check(f"覆盖语言 {lg}", langs.get(lg, 0) >= 2, langs.get(lg, 0))
check("有手机号脱敏用例", cats["手机号脱敏"] >= 3)
check("有模型失败用例", cats["模型失败降级"] >= 3)
check("有安全/注入类用例", sum(1 for c in cases if "安全" in c.get("tags", [])) >= 2)

# 加载真实 app.py 验证确定性逻辑
ok_group("3. 用 app.py 回放：脱敏 + 模型失败降级")
spec = importlib.util.spec_from_file_location("reviewkeeper_app_eval", os.path.join(ROOT, "app.py"))
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)

SAVED_ENV = {k: os.environ.get(k) for k in ("LLM_KEY", "LLM_URL")}
ORIG_BY_LLM = app.by_llm


def images_to_data_urls(rel_list):
    out = []
    for rel in rel_list:
        with open(os.path.join(HERE, rel), "rb") as ff:
            b64 = base64.b64encode(ff.read()).decode("ascii")
        out.append("data:image/png;base64," + b64)
    return out


def make_fault(fault):
    t = fault["type"]
    if t == "llm_http_500":
        def raiser(*a, **k):
            raise urllib.error.HTTPError("https://example.invalid/chat/completions", 500,
                                         "Internal Server Error", {}, None)
        return raiser
    if t == "llm_timeout":
        def raiser(*a, **k):
            raise TimeoutError("simulated timeout")
        return raiser
    if t == "llm_bad_json":
        def raiser(*a, **k):
            raise json.JSONDecodeError("Expecting value", "not json at all", 0)
        return raiser
    return None


try:
    fault_checked = 0
    mask_checked = 0
    for c in cases:
        cid = c["id"]
        inp, exp = c["input"], c["expect"]
        lines = [l.strip() for l in inp["text"].splitlines() if l.strip()]
        fault = c.get("fault")
        # --- A. 故障降级回放 ---
        if fault:
            os.environ["LLM_URL"] = "https://example.invalid/v1/chat/completions"
            os.environ["LLM_KEY"] = "dummy-eval-key"
            if fault["type"] == "no_api_key":
                os.environ.pop("LLM_KEY", None)
            else:
                app.by_llm = make_fault(fault)
            try:
                res = app.analyze(lines, images_to_data_urls(inp["images"]), c["lang"])
            finally:
                app.by_llm = ORIG_BY_LLM
            got_mode = res.get("mode")
            check(f"{cid}: 降级 mode 正确", got_mode == exp["mode"], got_mode)
            for frag in exp.get("note_contains", []):
                check(f"{cid}: note 含 {frag!r}", frag in (res.get("note") or ""), res.get("note"))
            if "note_exact" in exp:
                check(f"{cid}: note 精确匹配", (res.get("note") or "") == exp["note_exact"], res.get("note"))
            got_issues = {(it["topic"], tuple(it["ids"])) for it in res.get("items", [])}
            want_issues = {(it["label"], tuple(it["ids"])) for it in exp.get("issues", [])}
            check(f"{cid}: 降级后的问题类别与 ids 完全一致", got_issues == want_issues,
                  f"got={got_issues} want={want_issues}")
            if "reviews_after_mask" in exp:
                check(f"{cid}: 脱敏后 reviews 一致", res.get("reviews") == exp["reviews_after_mask"], res.get("reviews"))
            fault_checked += 1
        # --- B. 正常/失败 都验证脱敏回显 ---
        if "reviews_after_mask" in exp and not fault:
            os.environ["LLM_URL"] = "https://example.invalid/v1/chat/completions"
            os.environ["LLM_KEY"] = "dummy-eval-key"

            def boom(*a, **k):
                raise TimeoutError("eval-mask-sim")

            app.by_llm = boom
            try:
                res = app.analyze(lines, [], c["lang"])
            finally:
                app.by_llm = ORIG_BY_LLM
            check(f"{cid}: 脱敏后 reviews 一致", res.get("reviews") == exp["reviews_after_mask"], res.get("reviews"))
            for bad in exp.get("must_not_contain", []):
                # 原号码可能出现在 reviews_after_mask（非标准号码用例）——只查脱敏后的 reviews 是否还残留
                if bad.isdigit() and len(bad) == 11:
                    check(f"{cid}: 原手机号 {bad} 不残留", all(bad not in r for r in res.get("reviews", [])), res.get("reviews"))
            mask_checked += 1
finally:
    app.by_llm = ORIG_BY_LLM
    for k, v in SAVED_ENV.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

print("  已回放故障降级用例: %d 条；已回放脱敏用例: %d 条" % (fault_checked, mask_checked))

ok_group("4. 一致性抽查")
# 手机号用例子串确认
for c in cases:
    for bad in c["expect"].get("must_not_contain", []):
        if bad.isdigit() and len(bad) == 11 and "reviews_after_mask" in c["expect"]:
            check(f"{c['id']}: 脱敏期望中不含原号 {bad}", all(bad not in r for r in c["expect"]["reviews_after_mask"]))
# 测试集不应被自动学习读取（只做提醒性断言）
check("测试集文件与自动学习状态文件不同名", os.path.basename(DATA) != "learning_state.json")

print()
if FAILURES:
    print("❌ 有 %d 项未通过:" % len(FAILURES))
    for x in FAILURES:
        print("   -", x)
    sys.exit(1)
print("✅ 评测集自检全部通过：共 %d 条，结构/覆盖/脱敏/降级 预期均正确。" % len(cases))
