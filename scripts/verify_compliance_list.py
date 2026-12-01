#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合规验证报告**列表**页 ·「业务线」列交互显示验证（v1.53.0）。

校验点：
1. 每行业务线 = 上/中/下游 三段，角色徽标文案与顺序正确
2. 三段企业名 = 原「A-B-C」拆分结果（未丢字、未串位）
3. 角色徽标三色可区分（上游蓝 / 中间灰 / 下游绿）
4. 每段有 tooltip 说明角色含义
5. 行 hover 有徽标微交互反馈
6. 无 JS 错误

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
      return [...t.querySelectorAll('tbody tr')].map(r => ({
        roles: [...r.querySelectorAll('.bizline-role')].map(e => e.textContent.trim()),
        names: [...r.querySelectorAll('.bizline-node .biz')].map(e => e.textContent.trim()),
        tips:  [...r.querySelectorAll('.bizline-node .biz')].map(e => e.getAttribute('title') || ''),
        arrows: r.querySelectorAll('.bizline-arrow').length,
        badgeColors: [...r.querySelectorAll('.bizline-role')]
          .map(e => getComputedStyle(e).backgroundColor),
      }));
    }""")
    check("列表有数据行", len(rows) > 0, f"实际 {len(rows)} 行")

    check("每行都是 上游/中间/下游 三段",
          all(r["roles"] == ["上游", "中间", "下游"] for r in rows),
          f"实际 {[(r['roles']) for r in rows][:2]}")
    check("每行 2 个流向箭头", all(r["arrows"] == 2 for r in rows),
          f"实际 {[r['arrows'] for r in rows][:3]}")
    check("每段都有 tooltip 角色说明",
          all(len(r["tips"]) == 3 and all(t and ("企业" in t) for t in r["tips"]) for r in rows),
          f"实际 {rows[0]['tips'] if rows else []}")
    check("tooltip 含上游采购合同 / 下游销售合同 措辞",
          all("上游采购合同" in r["tips"][0] and "下游销售合同" in r["tips"][2] for r in rows),
          f"实际 {rows[0]['tips'] if rows else []}")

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
    def distinct(r):
        return len(set(r["badgeColors"])) == 3
    check("上游/中间/下游 徽标三色可区分", all(distinct(r) for r in rows),
          f"实际 {rows[0]['badgeColors'] if rows else []}")
    if rows:
        colors = rows[0]["badgeColors"]
        check("上游=蓝 / 中间=灰 / 下游=绿",
              colors == ["rgb(29, 78, 216)", "rgb(75, 85, 99)", "rgb(16, 185, 129)"],
              f"实际 {colors}")

    # 行 hover 微交互
    page.hover(".cp-table tbody tr:first-child .bizline-role")
    page.wait_for_timeout(400)
    tf = page.evaluate("""() => {
      const el = document.querySelector('.cp-table tbody tr:first-child .bizline-role');
      return el ? getComputedStyle(el).transform : '';
    }""")
    check("行 hover 时徽标有放大反馈", tf not in ("", "none"), f"实际 transform={tf!r}")

    # ---- v1.54.0：胶囊按钮样式 + 全圆角 + 标识统一在名称前方 ----
    style = page.evaluate("""() => {
      const r = document.querySelector('.cp-table tbody tr:first-child .bizline-role');
      const b = document.querySelector('.cp-table tbody tr:first-child .bizline-node .biz');
      const node = document.querySelector('.cp-table tbody tr:first-child .bizline-node');
      const rs = getComputedStyle(r), bs = getComputedStyle(b);
      // DOM 顺序：角色标识必须在企业名之前
      const firstIsRole = node.firstElementChild.classList.contains('bizline-role');
      return {
        roleRadius: rs.borderRadius, roleH: rs.borderHeight || rs.height,
        bizRadius: bs.borderRadius,
        firstIsRole,
        roleBg: rs.backgroundColor,
      };
    }""")
    check("角色标识为胶囊圆角（border-radius 999px / 等于半高）",
          style["roleRadius"].startswith("999") or
          style["roleRadius"].split()[0].startswith("999"),
          f"实际 {style['roleRadius']}")
    check("企业名标签为圆角（非直角）",
          style["bizRadius"].split()[0].rstrip("px") not in ("0", ""),
          f"实际 {style['bizRadius']}")
    check("上游/中间/下游标识统一置于企业名前方",
          style["firstIsRole"], f"实际首个元素是角色标识={style['firstIsRole']}")

    check("无 JS 错误", not errs, "; ".join(errs[:3]))
    br.close()

print(f"\n通过 {len(PASS)}/{len(PASS) + len(FAIL)}")
if FAIL:
    print("未通过：")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("全部通过")
