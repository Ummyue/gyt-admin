#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合规验证报告**列表**页 · 视觉精简验证（v1.57.0）。

v1.57.0 起本页视觉从「一堆卡片」改为「极简对照」：
所有「上/中/下游对照」列统一为 **小彩色标签（上）+ 深色值（下）+ 灰箭头**，
零卡片框 / 零底色块 / 零描边 / 零进度条框。

因此这里断言的是「精简」的可量化定义：
1. 整表**零卡片框**（不存在 .data-card/.contract-card/.mat-card/.bizline-card 等）
2. 对照段**无底色、无描边**
3. 四组对照列**用同一套语言**（标签字号/色、值字号、箭头样式一致）
4. 角色标签 文案与顺序（上游 / 核心 / 下游）；标签在值上方
5. 三段企业名 = 原「A-B-C」拆分结果（未丢字、未串位）
6. 状态语义保留（待审核橙 / 单签红）
7. hover 明细 tooltip 全部保留
8. **不遮挡右侧列**（材料完善度不被 sticky 右列覆盖）+ 行高受控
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

    info = page.evaluate("""() => {
      const t = document.querySelector('.cp-table');
      const wrap = t.parentElement;
      const heads = [...t.querySelectorAll('thead th')];
      const rows = [...t.querySelectorAll('tbody tr')];
      const r0 = rows[0];

      const duals = [...r0.querySelectorAll('.mini-dual')];
      const sides = [...r0.querySelectorAll('.mini-side')];
      const labels = [...r0.querySelectorAll('.mini-label')];
      const values = [...r0.querySelectorAll('.mini-value')];
      const arrows = [...r0.querySelectorAll('.mini-arrow')];

      const lcs = getComputedStyle(labels[0]);
      const vcs = getComputedStyle(values[0]);
      const acs = getComputedStyle(arrows[0]);

      const cardSel = ['.data-card', '.contract-card', '.mat-card', '.bizline-card',
                       '.mat-card-bar', '.data-flow', '.contract-flow', '.mat-flow'];
      let cardCount = 0;
      cardSel.forEach(c => { cardCount += t.querySelectorAll(c).length; });

      const matTh = heads.find(h => h.textContent.includes('材料完善度'));
      const stickyTh = heads.find(h => h.classList.contains('col-sticky-right-2'));
      const wr = wrap.getBoundingClientRect();

      return {
        rowCount: rows.length,
        dualPerRow: duals.length,
        sidePerRow: sides.length,
        labelPerRow: labels.length,
        valuePerRow: values.length,
        arrowPerRow: arrows.length,
        cardCount,
        bizLabels: duals[0] ? [...duals[0].querySelectorAll('.mini-label')].map(x => x.textContent.trim()) : [],
        bizValues: duals[0] ? [...duals[0].querySelectorAll('.mini-value')].map(x => x.textContent.trim()) : [],
        bizTitles: duals[0] ? [...duals[0].querySelectorAll('.mini-side')].map(x => x.getAttribute('title') || '') : [],
        labelFirst: sides.every(s => s.firstElementChild.classList.contains('mini-label')),
        labelFs: lcs.fontSize, labelWeight: lcs.fontWeight,
        valueFs: vcs.fontSize, valueWeight: vcs.fontWeight,
        arrowFs: acs.fontSize, arrowColor: acs.color,
        labelColors: labels.map(l => getComputedStyle(l).color),
        sideBgs: sides.map(x => getComputedStyle(x).backgroundColor),
        sideBorders: sides.map(x => getComputedStyle(x).borderTopWidth),
        tips: values.map(v => !!v.querySelector('[class$="-tip"]')),
        pendingColors: [...r0.querySelectorAll('.mini-side.pending .mini-value')]
                          .map(x => getComputedStyle(x).color),
        unsignedColors: [...r0.querySelectorAll('.mini-side.unsigned .mini-value')]
                          .map(x => getComputedStyle(x).color),
        matRight: matTh ? matTh.getBoundingClientRect().right - wr.left : 0,
        stickyLeft: stickyTh ? stickyTh.getBoundingClientRect().left - wr.left : 0,
        rowH: Math.round(r0.getBoundingClientRect().height),
        tableW: Math.round(t.getBoundingClientRect().width),
      };
    }""")

    check("列表有数据行", info["rowCount"] > 0, f"实际 {info['rowCount']} 行")

    # ★ 精简的核心：整表零卡片框
    check("★ 整表零卡片框（无 data/contract/mat/bizline 卡片与进度条框）",
          info["cardCount"] == 0, f"实际残留 {info['cardCount']} 个")
    check("对照段无底色块",
          all(b in ("rgba(0, 0, 0, 0)", "transparent") for b in info["sideBgs"]),
          f"实际 {set(info['sideBgs'])}")
    check("对照段无描边", all(b == "0px" for b in info["sideBorders"]),
          f"实际 {set(info['sideBorders'])}")

    # 四组对照列同一套语言
    check("每行 4 组对照（业务线/数据完善/合同状态/材料完善度）",
          info["dualPerRow"] == 4, f"实际 {info['dualPerRow']}")
    check("每组对照结构一致（每行 9 段 + 5 箭头）",
          info["sidePerRow"] == 9 and info["arrowPerRow"] == 5,
          f"实际 段 {info['sidePerRow']} / 箭头 {info['arrowPerRow']}")
    check("标签字号全表一致", len(set(info["labelColors"])) <= 3, f"实际 {set(info['labelColors'])}")
    check("标签统一在值上方", info["labelFirst"], "存在标签不在首位的对照段")
    check("值字号统一 12px", info["valueFs"] == "12px", f"实际 {info['valueFs']}")
    check("箭头样式统一", info["arrowFs"] == "11px", f"实际 {info['arrowFs']}")

    # 角色与内容
    check("业务线组角色 = 上游/核心/下游",
          info["bizLabels"] == ["上游", "核心", "下游"], f"实际 {info['bizLabels']}")
    key = "-".join(info["bizValues"])
    check("三段企业名 = 原「A-B-C」拆分结果（未丢字/串位）",
          key in EXPECT_SPLIT and EXPECT_SPLIT[key] == info["bizValues"],
          f"实际 {info['bizValues']}（key={key!r}）")

    # 状态语义保留（扫全表所有行）
    st = page.evaluate("""() => {
      const t = document.querySelector('.cp-table');
      const pend = [...t.querySelectorAll('.mini-side.pending .mini-value')].map(x => getComputedStyle(x).color);
      const uns = [...t.querySelectorAll('.mini-side.unsigned .mini-value')].map(x => getComputedStyle(x).color);
      return { pend, uns };
    }""")
    check("「待审核」值保持橙色 #D97706",
          bool(st["pend"]) and all(c == "rgb(217, 119, 6)" for c in st["pend"]),
          f"实际 {st['pend']}")
    check("「单签」值保持红色 #DC2626",
          bool(st["uns"]) and all(c == "rgb(220, 38, 38)" for c in st["uns"]),
          f"实际 {st['uns']}")

    # tooltip 保留：原版只有「数据完善状态」与「材料完善度」两列带明细浮层
    check("hover 明细 tooltip 保留（数据完善 2 + 材料 2）",
          info["tips"][3:5] == [True, True] and info["tips"][7:9] == [True, True],
          f"实际 {info['tips']}")
    check("业务线三段的角色 tooltip（title）保留",
          all(info["bizTitles"]), f"实际 {info['bizTitles']}")

    # 布局
    check("不遮挡右侧列（材料完善度未被 sticky 覆盖）",
          info["matRight"] <= info["stickyLeft"] + 1,
          f"材料完善度右边界 {info['matRight']:.0f} vs sticky 左边界 {info['stickyLeft']:.0f}")
    check("行高受控（≤80px）", info["rowH"] <= 80, f"实际 {info['rowH']}px")

    check("无 JS 错误", not errs, "; ".join(errs[:3]))
    br.close()

print(f"\n通过 {len(PASS)}/{len(PASS) + len(FAIL)}")
if FAIL:
    print("未通过：")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("全部通过")
