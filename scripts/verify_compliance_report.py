#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合规验证报告详情页 · 十不准及四流一致性校验表 验证（v1.52.0）。

校验点：
1. 表头：业务模块 / 检查分类 / 检查规则 / 检查过程 / 检验结果
2. 「主体准入类」下 5 个分组与行数：主责主业合规(4)/空壳企业风险(6)/关联交易风险(6)/
   资质缺失风险(4)/客户产业链定位(1) = 21
3. **跨页一致性**：与「企业风险扫描结果」（项目详情 · 主体风险 tab）的
   校验项名 / 检查过程 / 风险提示 ↔ 本表的 检查规则 / 检查过程 / 检验结果
   逐条完全一致（4 个同步分组）

用法: python3 scripts/verify_compliance_report.py [BASE_URL]
"""
import sys
import os

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pb_auth import add_gate_cookie, host_of  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

PASS, FAIL = [], []

# 与企业风险扫描结果同步的 4 个分组（关联交易风险为十不准表独有，不参与比对）
SYNC_GROUPS = ["主责主业合规", "空壳企业风险", "资质缺失风险", "客户产业链定位"]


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

    # ---------- 1) 合规验证报告详情页 ----------
    page.goto(f"{BASE}/pages/report-compliance-detail.html", wait_until="networkidle")
    page.wait_for_timeout(1200)

    heads = page.evaluate("""() => {
      const t = document.querySelector('.forbidden-table');
      if (!t) return [];
      return [...t.querySelectorAll('thead th')].map(e => e.textContent.trim());
    }""")
    check("十不准表表头 = 业务模块 │ 检查分类 │ 检查规则 │ 检查过程 │ 检验结果",
          heads == ["业务模块", "检查分类", "检查规则", "检查过程", "检验结果"], f"实际 {heads}")

    # 主体准入类各行（分组 / 检查规则 / 检查过程 / 检验结果）
    report_rows = page.evaluate("""() => {
      const t = document.querySelector('.forbidden-table');
      if (!t) return [];
      const rows = [...t.querySelectorAll('tbody tr')];
      const out = [];
      let curModule = '', curCat = '';
      rows.forEach(r => {
        const tds = [...r.children];
        if (tds.length === 5) {
          // 模块列(category-cell, rowspan) + 分组列 + 检查规则 + 检查过程 + 检验结果
          curModule = tds[0].textContent.trim();
          curCat = tds[1].textContent.trim();
          out.push({module: curModule, cat: curCat,
                    rule: tds[2].textContent.trim(),
                    desc: tds[3].textContent.trim(),
                    result: tds[4].textContent.trim()});
        } else if (tds.length === 4) {
          // 分组列 + 检查规则 + 检查过程 + 检验结果
          curCat = tds[0].textContent.trim();
          out.push({module: curModule, cat: curCat,
                    rule: tds[1].textContent.trim(),
                    desc: tds[2].textContent.trim(),
                    result: tds[3].textContent.trim()});
        } else if (tds.length === 3) {
          // 检查规则 + 检查过程 + 检验结果（分组列被 rowspan 覆盖）
          out.push({module: curModule, cat: curCat,
                    rule: tds[0].textContent.trim(),
                    desc: tds[1].textContent.trim(),
                    result: tds[2].textContent.trim()});
        }
      });
      return out;
    }""")

    qual = [r for r in report_rows if r["module"] == "主体准入类"]
    check("主体准入类共 21 行", len(qual) == 21, f"实际 {len(qual)} 行")

    from collections import Counter
    cats = Counter(r["cat"] for r in qual)
    check("主体准入类分组 = 主责主业合规4 / 空壳企业风险12 / 资质缺失风险4 / 客户产业链定位1",
          cats == Counter({"主责主业合规": 4, "空壳企业风险": 12,
                           "资质缺失风险": 4, "客户产业链定位": 1}), f"实际 {dict(cats)}")
    check("已去掉原分组「背离主业风险」", "背离主业风险" not in cats, f"实际 {list(cats)}")
    # v1.58.0：贸易风控合规报告的 6 项（关联交易风险）已并入「空壳企业风险」组，
    # 独立的「关联交易风险」分组取消 → 同一批检查不在表里出现两次
    check("已取消独立的「关联交易风险」分组（6 项已并入空壳企业风险）",
          "关联交易风险" not in cats, f"实际 {list(cats)}")
    _shell = [r for r in qual if r["cat"] == "空壳企业风险"]
    _assoc_kw = ["同一实际控制人", "交叉持股", "董监高", "注册/经营地址",
                 "连带责任担保", "价差"]
    check("空壳企业风险组后 6 行为贸易风控合规报告的关联交易 6 项",
          len(_shell) == 12 and all(
              any(kw in r["rule"] for kw in [_assoc_kw[i]]) for i, r in enumerate(_shell[6:])),
          f"实际 {[r['rule'] for r in _shell[6:]]}")

    # ---------- 2) 企业风险扫描结果（项目详情 · 主体风险 tab）----------
    page.goto(f"{BASE}/pages/project-detail.html", wait_until="networkidle")
    page.wait_for_timeout(1200)
    page.click('.step-label[data-step="2"]')
    page.wait_for_timeout(1500)

    scan_rows = page.evaluate("""() => {
      const el = document.getElementById('riskPanelSubject');
      if (!el) return [];
      const rows = [...el.querySelectorAll('tbody tr')];
      const out = [];
      let curCat = '';
      rows.forEach(r => {
        const tds = [...r.children];
        const nameEl = r.querySelector('td.risk-td-name');
        const descEl = r.querySelector('td.risk-td-desc');
        const resEl = r.querySelector('td.risk-td-result');
        const catEl = r.querySelector('td.risk-td-category');
        if (catEl) curCat = catEl.textContent.trim();
        if (!nameEl) return;
        out.push({cat: curCat, name: nameEl.textContent.trim(),
                  desc: descEl ? descEl.textContent.trim() : '',
                  result: resEl ? resEl.textContent.trim() : ''});
      });
      return out;
    }""")
    check("主体风险 tab 共 15 项", len(scan_rows) == 15, f"实际 {len(scan_rows)}")

    # ---------- 3) 跨页一致性比对 ----------
    for g in SYNC_GROUPS:
        scan_g = [r for r in scan_rows if r["cat"] == g]
        rep_g = [r for r in qual if r["cat"] == g]
        # v1.58.0：空壳企业风险组额外并入了贸易风控合规报告的 6 项（关联交易），
        # 该组的前 N 行仍与扫描结果一一对应，N = 扫描侧该项数
        n = len(scan_g)
        rep_head = rep_g[:n]
        check(f"【{g}】与扫描结果对应的前 {n} 行行数一致（报告组共 {len(rep_g)} 行）",
              len(rep_head) == n, f"扫描 {n} / 报告 {len(rep_g)}")
        if not scan_g or not rep_head:
            continue
        check(f"【{g}】校验项名逐条一致",
              [r["name"] for r in scan_g] == [r["rule"] for r in rep_head],
              f"扫描 {[r['name'] for r in scan_g][:2]} / 报告 {[r['rule'] for r in rep_head][:2]}")
        check(f"【{g}】检查过程逐条一致",
              [r["desc"] for r in scan_g] == [r["desc"] for r in rep_head],
              f"首个差异：{[ (a,b) for a,b in zip([r['desc'] for r in scan_g],[r['desc'] for r in rep_head]) if a!=b ][:1]}")
        scan_res = ["✗ 不通过" if "存在风险" in r["result"] else "✓ 通过" for r in scan_g]
        rep_res = [r["result"] for r in rep_head]
        check(f"【{g}】检验结果与风险提示一致",
              scan_res == rep_res, f"扫描 {scan_res} / 报告 {rep_res}")

    check("无 JS 错误", not errs, "; ".join(errs[:3]))
    br.close()

print(f"\n通过 {len(PASS)}/{len(PASS) + len(FAIL)}")
if FAIL:
    print("未通过：")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("全部通过")
