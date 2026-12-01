#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合规验证报告**列表**页 ·「业务线」列验证（v1.53.0 ~ v1.56.0）。

v1.56.0 起核心诉求是**视觉一致性**：业务线列必须与同行「数据完善状态 / 合同状态 /
材料完善度」用的是同一套卡片规范（淡底 + 顶部色条 + 小灰标签 + 灰底箭头 + 4px 圆角），
因此这里**直接比对两者的 computed style**，而不是只断言结构。

校验点：
1. 每行 = 1 组横向三卡（上游 → 核心 → 下游）+ 2 个灰底箭头
2. 角色词文案与顺序（上游 / 核心 / 下游）；角色标签在企业名之前
3. 三段企业名 = 原「A-B-C」拆分结果（未丢字、未串位）
4. **样式与参照卡 .data-card 逐项一致**（圆角 / 底色 / 顶部色条 / 标签字号 / 标签颜色）
5. 三张卡顶部色条分别为 上游蓝 / 核心灰 / 下游绿
6. 业务线列宽不挤压右侧列（不被 sticky 右列遮挡）
7. 每张卡有 tooltip 说明角色含义
8. 无 JS 错误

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

    info = page.evaluate("""() => {
      const t = document.querySelector('.cp-table');
      const wrap = t.parentElement;
      const heads = [...t.querySelectorAll('thead th')];
      const rows = [...t.querySelectorAll('tbody tr')];
      const r0 = rows[0];

      const tri = r0.querySelector('.bizline-tri');
      const cards = [...r0.querySelectorAll('.bizline-card')];
      const flows = [...r0.querySelectorAll('.bizline-flow')];

      const pick = (el) => {
        const cs = getComputedStyle(el);
        return { radius: cs.borderRadius, bg: cs.backgroundColor,
                 borderTop: cs.borderTopWidth + ' ' + cs.borderTopColor,
                 labelFs: getComputedStyle(el.querySelector('.bizline-card-label')).fontSize,
                 labelColor: getComputedStyle(el.querySelector('.bizline-card-label')).color,
                 labelWeight: getComputedStyle(el.querySelector('.bizline-card-label')).fontWeight };
      };

      // 参照卡：同行「数据完善状态」的第一张 .data-card
      const ref = document.querySelector('.data-card');
      const refCs = getComputedStyle(ref);
      const refLabel = ref.querySelector('.data-card-label');

      // 可见性：材料完善度列右边界 vs sticky 右列左边界
      const matTh = heads.find(h => h.textContent.includes('材料完善度'));
      const stickyTh = heads.find(h => h.classList.contains('col-sticky-right-2'));
      const wrapRect = wrap.getBoundingClientRect();

      return {
        rowCount: rows.length,
        triCount: rows.filter(r => r.querySelector('.bizline-tri')).length,
        cardCount: cards.length,
        flowCount: flows.length,
        roles: cards.map(c => c.querySelector('.bizline-card-label').textContent.trim()),
        names: cards.map(c => c.querySelector('.bizline-card-value').textContent.trim()),
        tips: cards.map(c => c.getAttribute('title') || ''),
        labelFirst: cards.map(c => c.firstElementChild.classList.contains('bizline-card-label')),
        styles: cards.map(pick),
        refStyle: { radius: refCs.borderRadius, bg: refCs.backgroundColor,
                    borderTop: refCs.borderTopWidth + ' ' + refCs.borderTopColor,
                    labelFs: getComputedStyle(refLabel).fontSize,
                    labelColor: getComputedStyle(refLabel).color,
                    labelWeight: getComputedStyle(refLabel).fontWeight },
        triRadius: getComputedStyle(tri).borderRadius,
        flowBg: flows.length ? getComputedStyle(flows[0]).backgroundColor : '',
        matRight: matTh ? matTh.getBoundingClientRect().right - wrapRect.left : 0,
        stickyLeft: stickyTh ? stickyTh.getBoundingClientRect().left - wrapRect.left : 0,
        bizThW: Math.round(heads[0].getBoundingClientRect().width),
        rowH: Math.round(r0.getBoundingClientRect().height),
      };
    }""")

    check("列表有数据行", info["rowCount"] > 0, f"实际 {info['rowCount']} 行")
    check("每行一组横向三卡",
          info["triCount"] == info["rowCount"], f"实际 {info['triCount']}/{info['rowCount']}")
    check("每行 3 张卡 + 2 个灰底箭头",
          info["cardCount"] == 3 and info["flowCount"] == 2,
          f"实际 卡 {info['cardCount']} / 箭头 {info['flowCount']}")
    check("角色词 = 上游/核心/下游", info["roles"] == ROLES, f"实际 {info['roles']}")
    check("角色标签统一置于企业名前方",
          all(info["labelFirst"]), f"实际 {info['labelFirst']}")
    check("每张卡有 tooltip 角色说明",
          len(info["tips"]) == 3 and all(t and "企业" in t for t in info["tips"]),
          f"实际 {info['tips']}")
    check("tooltip 含上游采购合同 / 下游销售合同 措辞",
          "上游采购合同" in info["tips"][0] and "下游销售合同" in info["tips"][2],
          f"实际 {info['tips']}")

    # 企业名 = 原 A-B-C 三段
    key = "-".join(info["names"])
    check("三段企业名 = 原「A-B-C」拆分结果（未丢字/串位）",
          key in EXPECT_SPLIT and EXPECT_SPLIT[key] == info["names"],
          f"实际 {info['names']}（key={key!r}）")

    # ★ 视觉一致性：与参照卡 .data-card 逐项比对 computed style
    st = info["styles"][0]
    ref = info["refStyle"]
    for label, k in [("圆角", "radius"), ("底色", "bg"), ("顶部色条", "borderTop"),
                     ("标签字号", "labelFs"), ("标签颜色", "labelColor"), ("标签字重", "labelWeight")]:
        check(f"与参照卡（数据完善状态）{label}一致",
              st[k] == ref[k], f"业务线 {st[k]!r} vs 参照 {ref[k]!r}")
    check("容器圆角与参照 .data-dual 一致（4px）",
          info["triRadius"] == "4px", f"实际 {info['triRadius']}")
    check("箭头为灰底（同参照 .data-flow）",
          info["flowBg"] == "rgb(249, 250, 251)", f"实际 {info['flowBg']}")

    # 三张卡顶部色条：上蓝 / 中灰 / 下绿
    tops = [s["borderTop"].split(" ", 1)[1] for s in info["styles"]]
    check("三卡顶部色条 = 上游蓝 / 核心灰 / 下游绿",
          tops == ["rgb(29, 78, 216)", "rgb(156, 163, 175)", "rgb(16, 185, 129)"],
          f"实际 {tops}")

    # 列宽不挤压右侧列（不被 sticky 右列遮挡）
    check("业务线列加宽后不遮挡右侧列（材料完善度未被 sticky 覆盖）",
          info["matRight"] <= info["stickyLeft"] + 1,
          f"材料完善度右边界 {info['matRight']:.0f} vs sticky 左边界 {info['stickyLeft']:.0f}")
    check("行高未异常膨胀（≤100px）", info["rowH"] <= 100, f"实际 {info['rowH']}px")

    check("无 JS 错误", not errs, "; ".join(errs[:3]))
    br.close()

print(f"\n通过 {len(PASS)}/{len(PASS) + len(FAIL)}")
if FAIL:
    print("未通过：")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("全部通过")
