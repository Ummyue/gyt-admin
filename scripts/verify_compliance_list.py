#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合规验证报告**列表**页 ·「业务线」列交互显示验证（v1.53.0 ~ v1.55.0）。

校验点：
1. 每行业务线 = 上/核心/下游 三段，**每段只有一枚融合胶囊**（角色词 + 企业名合一）
2. 角色词文案与顺序正确（上游 / 核心 / 下游）
3. 三段企业名 = 原「A-B-C」拆分结果（未丢字、未串位）
4. 三枚胶囊角色色可区分（上游=蓝 / 核心=灰 / 下游=绿）
5. 每枚胶囊有 tooltip 说明角色含义
6. 胶囊为完全倒角（border-radius: 999px，零直角）
7. 角色词统一置于企业名前方（DOM 顺序）
8. 行 hover 有胶囊微交互反馈
9. 无 JS 错误

用法: python3 scripts/verify_compliance_list.py [BASE_URL]
"""
import sys
import os

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pb_auth import add_gate_cookie, host_of  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

PASS, FAIL = [], []

# 原始业务线文本 → 期望拆分（源数据里就是 A-B-C 三段）
EXPECT_SPLIT = {
    "河南诚泽-河南中豫港通-郑州信必达": ["河南诚泽", "河南中豫港通", "郑州信必达"],
    "泰州凯佳-郑州卓鼎-华能陕西渭": ["泰州凯佳", "郑州卓鼎", "华能陕西渭"],
}
ROLES = ["上游", "核心", "下游"]


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"{'✅' if cond else '❌'} {name}" + (f"  — {detail}" if detail and not cond else ""))


with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900})
    add_gate_cookie(ctx, host_of(BASE))
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))

    page.goto(f"{BASE}/pages/report-compliance.html", wait_until="networkidle")
    page.wait_for_timeout(1200)

    rows = page.evaluate("""() => {
      const t = document.querySelector('.cp-table');
      return [...t.querySelectorAll('tbody tr')].map(r => {
        const pills = [...r.querySelectorAll('.bizline-pill')];
        return {
          pillCount: pills.length,
          roles: pills.map(p => {
            const b = p.querySelector('.bizline-role');
            return b ? b.textContent.trim() : '';
          }),
          names: pills.map(p => {
            const b = p.querySelector('.biz');
            return b ? b.textContent.trim() : '';
          }),
          tips: pills.map(p => p.getAttribute('title') || ''),
          arrows: r.querySelectorAll('.bizline-arrow').length,
          colors: pills.map(p => getComputedStyle(p).backgroundColor),
          radii: pills.map(p => getComputedStyle(p).borderRadius),
          roleFirst: pills.map(p => p.firstElementChild.classList.contains('bizline-role')),
        };
      });
    }""")
    check("列表有数据行", len(rows) > 0, f"实际 {len(rows)} 行")

    check("每段只有一枚融合胶囊（角色词 + 企业名合一）",
          all(r["pillCount"] == 3 for r in rows), f"实际 {[r['pillCount'] for r in rows][:3]}")
    check("每行角色词 = 上游/核心/下游",
          all(r["roles"] == ROLES for r in rows), f"实际 {[r['roles'] for r in rows][:2]}")
    check("每行 2 个流向箭头", all(r["arrows"] == 2 for r in rows),
          f"实际 {[r['arrows'] for r in rows][:3]}")
    check("角色词统一置于企业名前方",
          all(r["roleFirst"] == [True, True, True] for r in rows),
          f"实际 {[r['roleFirst'] for r in rows][:2]}")
    check("每枚胶囊都有 tooltip 角色说明",
          all(len(r["tips"]) == 3 and all(t and "企业" in t for t in r["tips"]) for r in rows),
          f"实际 {rows[0]['tips'] if rows else []}")
    check("tooltip 含上游采购合同 / 下游销售合同 措辞",
          all("上游采购合同" in r["tips"][0] and "下游销售合同" in r["tips"][2] for r in rows),
          f"实际 {rows[0]['tips'] if rows else []}")
    check("已无「中间」旧角色文案",
          not any("中间" in t for r in rows for t in r["roles"]),
          f"实际 {[r['roles'] for r in rows][:2]}")

    # 企业名 = 原 A-B-C 三段
    ok_split = True
    detail = ""
    for r in rows:
        key = "-".join(r["names"])
        if key not in EXPECT_SPLIT:
            ok_split = False
            detail = f"未预期的业务线：{key!r}"
            break
        if EXPECT_SPLIT[key] != r["names"]:
            ok_split = False
            detail = f"{key!r} 拆分不符：{r['names']}"
            break
    check("三段企业名 = 原「A-B-C」拆分结果（未丢字/串位）", ok_split, detail)

    # 三色可区分
    check("上游/核心/下游 胶囊三色可区分",
          all(len(set(r["colors"])) == 3 for r in rows),
          f"实际 {rows[0]['colors'] if rows else []}")
    if rows:
        colors = rows[0]["colors"]
        check("上游=蓝 / 核心=灰 / 下游=绿",
              colors == ["rgb(29, 78, 216)", "rgb(75, 85, 99)", "rgb(16, 185, 129)"],
              f"实际 {colors}")

    # 胶囊完全倒角（零直角）
    check("胶囊为完全倒角（border-radius 999px）",
          all(all(x.split()[0].startswith("999") for x in r["radii"]) for r in rows),
          f"实际 {rows[0]['radii'] if rows else []}")

    # 行 hover 微交互
    page.hover(".cp-table tbody tr:first-child .bizline-pill")
    page.wait_for_timeout(400)
    tf = page.evaluate("""() => {
      const el = document.querySelector('.cp-table tbody tr:first-child .bizline-pill');
      return el ? getComputedStyle(el).transform : '';
    }""")
    check("行 hover 时胶囊有放大反馈", tf not in ("", "none"), f"实际 transform={tf!r}")

    check("无 JS 错误", not errs, "; ".join(errs[:3]))
    br.close()

print(f"\n通过 {len(PASS)}/{len(PASS) + len(FAIL)}")
if FAIL:
    print("未通过：")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("全部通过")
