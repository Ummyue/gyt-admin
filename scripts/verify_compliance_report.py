#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合规验证报告详情页 · 十不准及四流一致性校验表 验证（v1.61.0）。

v1.61.0 变更（user 审核意见）：
  ① 删除 4 项检查项
  ② 关联类 5 项自「空壳企业风险」拆出 → 独立「关联关系风险」分组
  ③ 「客户产业链定位」整组取消
  ④ 交易实质类：品名类 3 条合 1 条、主体类 3 条合 1 条（保留两个分类）
  ⑤ 跨页一致性改为「子集校验」——按 user 要求只删合规验证报告，
     主体风险 tab（项目准入/详情）保持不动，故报告侧行数可以少于扫描侧

用法: python3 scripts/verify_compliance_report.py [BASE_URL]
"""
import sys
import os
from collections import Counter

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pb_auth import add_gate_cookie, host_of  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

PASS, FAIL = [], []

# 与企业风险扫描结果仍逐条一致的分组
# 「客户产业链定位」已取消（唯一项被删）→ 不再参与比对
SYNC_GROUPS = ["主责主业合规", "空壳企业风险", "资质缺失风险"]

# 已从十不准表移除的检查项
DELETED_ITEMS = [
    "近期平台未开展该项目品类的贸易，且与该企业无历史业务记录",
    "一方是否为另一方贸易合同提供连带责任担保",
    "特定货品无有效专项存储设备",
    "该企业为贸易类型企业，且我司目前合作客户中，贸易类企业占比超过80%",
    "成立时间＜6 个月且拟开展单笔＞500 万大额贸易",
]

# 关联关系风险组 5 项（连带责任担保已删）
RELATION_ITEMS = [
    "上下游是否为同一企业或同一实际控制人",
    "上下游股东交叉持股是否 ≥25%",
    "上下游董监高人员重合或交叉任职是否 ≥3 人",
    "上下游注册/经营地址、电话、邮箱是否完全相同",
    "上下游合作价差是否 ≥6 个月长期固定",
]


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

    report_rows = page.evaluate("""() => {
      const t = document.querySelector('.forbidden-table');
      if (!t) return [];
      const rows = [...t.querySelectorAll('tbody tr')];
      const out = [];
      let curModule = '', curCat = '';
      rows.forEach(r => {
        const tds = [...r.children];
        if (tds.length === 5) {
          curModule = tds[0].textContent.trim();
          curCat = tds[1].textContent.trim();
          out.push({module: curModule, cat: curCat,
                    rule: tds[2].textContent.trim(),
                    desc: tds[3].textContent.trim(),
                    result: tds[4].textContent.trim(), n: 5});
        } else if (tds.length === 4) {
          curCat = tds[0].textContent.trim();
          out.push({module: curModule, cat: curCat,
                    rule: tds[1].textContent.trim(),
                    desc: tds[2].textContent.trim(),
                    result: tds[3].textContent.trim(), n: 4});
        } else if (tds.length === 3) {
          out.push({module: curModule, cat: curCat,
                    rule: tds[0].textContent.trim(),
                    desc: tds[1].textContent.trim(),
                    result: tds[2].textContent.trim(), n: 3});
        } else {
          out.push({module: curModule, cat: curCat, rule: '', desc: '', result: '', n: tds.length});
        }
      });
      return out;
    }""")

    # ⑤ 表列结构归一：不再出现第 6 列（原多出的「值」单元格）
    bad_n = [r for r in report_rows if r["n"] not in (3, 4, 5)]
    check("每行单元格数 ≤ 5（无第 6 列）", not bad_n, f"异常行：{[r['rule'][:14] for r in bad_n]}")

    qual = [r for r in report_rows if r["module"] == "主体准入类"]
    check("主体准入类共 16 行", len(qual) == 16, f"实际 {len(qual)} 行")

    cats = Counter(r["cat"] for r in qual)
    check("主体准入类分组 = 主责主业合规4 / 空壳企业风险4 / 关联关系风险5 / 资质缺失风险3",
          cats == Counter({"主责主业合规": 4, "空壳企业风险": 4,
                           "关联关系风险": 5, "资质缺失风险": 3}), f"实际 {dict(cats)}")
    check("已取消「客户产业链定位」分组", "客户产业链定位" not in cats, f"实际 {list(cats)}")
    check("「关联关系风险」为独立分组（不在空壳企业风险内）",
          cats.get("关联关系风险") == 5 and cats.get("空壳企业风险") == 4, f"实际 {dict(cats)}")

    all_rules = [r["rule"] for r in report_rows]
    for it in DELETED_ITEMS:
        check(f"已删除检查项：{it}", it not in all_rules)
    for it in RELATION_ITEMS:
        check(f"关联关系风险组含：{it}", it in all_rules)

    # ② 关联类 5 项确实落在「关联关系风险」组内
    rel = [r for r in qual if r["cat"] == "关联关系风险"]
    check("关联关系风险组 5 项与预期一致",
          [r["rule"] for r in rel] == RELATION_ITEMS, f"实际 {[r['rule'] for r in rel]}")
    shell = [r for r in qual if r["cat"] == "空壳企业风险"]
    check("空壳企业风险组不再含关联类检查项",
          not any(k in r["rule"] for r in shell
                  for k in ("同一实际控制人", "交叉持股", "董监高", "注册/经营地址", "价差")),
          f"实际 {[r['rule'] for r in shell]}")

    # ---------- 2) 交易实质类 ----------
    subst = [r for r in report_rows if r["module"] == "交易实质类"]
    check("交易实质类共 11 行", len(subst) == 11, f"实际 {len(subst)} 行")
    scats = Counter(r["cat"] for r in subst)
    check("交易实质类分组 = 合同异常风险8 / 价格公允性风险1 / 交易真实性风险2",
          scats == Counter({"合同异常风险": 8, "价格公允性风险": 1, "交易真实性风险": 2}),
          f"实际 {dict(scats)}")
    # ④ 同类项合并：品名 / 主体各只保留 1 条
    check("品名类检查项只保留 1 条",
          len([r for r in subst if "品名一致" in r["rule"]]) == 1,
          f"实际 {[r['rule'] for r in subst if '品名一致' in r['rule']]}")
    check("主体类检查项只保留 1 条",
          len([r for r in subst if "主体一致" in r["rule"] or "主体闭环" in r["rule"]]) == 1,
          f"实际 {[r['rule'] for r in subst if '主体一致' in r['rule'] or '主体闭环' in r['rule']]}")
    check("合并后品名项为「上下游品名一致（合同及单据）」",
          any(r["rule"] == "上下游品名一致（合同及单据）" for r in subst))
    check("合并后主体项为「上下游主体一致（合同及单据）」",
          any(r["rule"] == "上下游主体一致（合同及单据）" for r in subst))
    check("交易真实性风险保留上下游业务逻辑自洽 2 项",
          {r["rule"] for r in subst if r["cat"] == "交易真实性风险"}
          == {"上游业务逻辑自洽", "下游业务逻辑自洽"},
          f"实际 {[r['rule'] for r in subst if r['cat'] == '交易真实性风险']}")
    # 合并项的检查过程须保留三个原始口径
    pn = [r for r in subst if r["rule"] == "上下游品名一致（合同及单据）"]
    if pn:
        d = pn[0]["desc"]
        check("合并品名项的检查过程保留合同+上游单据+下游单据三段口径",
              all(k in d for k in ("上游品名", "下游品名", "上游单据", "下游单据")), f"实际 {d[:80]}")
    zt = [r for r in subst if r["rule"] == "上下游主体一致（合同及单据）"]
    if zt:
        d = zt[0]["desc"]
        check("合并主体项的检查过程保留合同+上游单据+下游单据三段口径",
              all(k in d for k in ("上游买方", "下游卖方", "上游单据", "下游单据")), f"实际 {d[:80]}")

    goods = [r for r in report_rows if r["module"] == "货权管控类"]
    check("货权管控类 1 行不变", len(goods) == 1 and goods[0]["rule"] == "出库需经过审核")

    # ---------- 2b) 检查分类列：同类单元格必须合并（rowspan） ----------
    rs = page.evaluate("""() => {
      const t = document.querySelector('.forbidden-table');
      const rows = [...t.querySelectorAll('tbody tr')];
      const out = [];
      rows.forEach(r => {
        const tds = [...r.children];
        // 找该行里带 rowspan 的「检查分类」单元格（第 2 列位置）
        for (let i = 0; i < tds.length && i < 2; i++) {
          const el = tds[i];
          const span = el.getAttribute('rowspan');
          if (span && el.textContent.trim() && el.textContent.trim() !== '业务模块'
              && !el.classList.contains('category-cell')) {
            out.push({cat: el.textContent.trim(), span: Number(span), col: i});
          }
        }
      });
      // 各分类单元格实际出现次数（不靠 rowspan 覆盖的可见单元格）
      const seen = {};
      rows.forEach(r => {
        const tds = [...r.children];
        const el = tds[1];
        if (!el) return;
        if (el.getAttribute('rowspan')) {
          const k = el.textContent.trim();
          seen[k] = (seen[k] || 0) + 1;
        }
      });
      return {spans: out, seen};
    }""")

    span_map = {}
    for s in rs["spans"]:
        span_map.setdefault(s["cat"], []).append(s["span"])
    # 期望：每个检查分类只出现 1 个分类单元格，且 rowspan = 该分类的行数
    expect_span = {
        "主责主业合规": 4, "空壳企业风险": 4, "关联关系风险": 5, "资质缺失风险": 3,
        "合同异常风险": 8, "价格公允性风险": 1, "交易真实性风险": 2, "货权转移风险": 1,
    }
    for cat, n in expect_span.items():
        got = span_map.get(cat, [])
        check(f"「{cat}」分类单元格合并为 1 个（rowspan={n}）",
              len(got) == 1 and got[0] == n, f"实际 {got}")
    # 不允许同一分类出现多个独立单元格
    dup = [k for k, v in rs["seen"].items() if v > 1]
    check("无重复出现的检查分类单元格", not dup, f"实际 {dup}")
    # 分类列整体不得有重复文本
    cats_all = [r["cat"] for r in report_rows]
    for cat in expect_span:
        check(f"「{cat}」在整表只对应一个分组",
              cats_all.count(cat) == expect_span[cat],
              f"实际 {cats_all.count(cat)}")

    # ---------- 3) 企业风险扫描结果（项目详情 · 主体风险 tab） ----------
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
    # 按 user 要求「只删合规验证报告」→ 主体风险 tab 保持不动
    check("主体风险 tab 仍为 15 项（本轮未改动）", len(scan_rows) == 15, f"实际 {len(scan_rows)}")
    scan_names = [r["name"] for r in scan_rows]
    for it in ("近期平台未开展该项目品类的贸易，且与该企业无历史业务记录",
               "特定货品无有效专项存储设备",
               "该企业为贸易类型企业，且我司目前合作客户中，贸易类企业占比超过80%",
               "成立时间＜6 个月且拟开展单笔＞500 万大额贸易"):
        check(f"主体风险 tab 保留（未删）：{it[:18]}", it in scan_names)

    # ---------- 4) 跨页一致性（子集校验） ----------
    for g in SYNC_GROUPS:
        scan_g = [r for r in scan_rows if r["cat"] == g]
        rep_g = [r for r in qual if r["cat"] == g]
        if not scan_g:
            continue
        check(f"【{g}】报告行数 ≤ 扫描行数（报告 {len(rep_g)} / 扫描 {len(scan_g)}）",
              len(rep_g) <= len(scan_g))
        for r in rep_g:
            m = [s for s in scan_g if s["name"] == r["rule"]]
            check(f"【{g}】{r['rule'][:14]} 在扫描结果中存在且检查过程一致",
                  bool(m) and m[0]["desc"] == r["desc"],
                  f"扫描={[s['name'] for s in scan_g]}")
            if m:
                scan_res = "✗ 不通过" if "存在风险" in m[0]["result"] else "✓ 通过"
                check(f"【{g}】{r['rule'][:14]} 检验结果与风险提示一致",
                      scan_res == r["result"], f"扫描 {scan_res} / 报告 {r['result']}")

    # ---------- 5) 合作期间主体风险监控：列表页概览 ↔ 详情页 区块标题 同步 ----------
    page.goto(f"{BASE}/pages/report-compliance-detail.html", wait_until="networkidle")
    page.wait_for_timeout(1000)
    list_types = page.evaluate("""() => {
      const sec = document.querySelector('.monitoring-entry');
      if (!sec) return [];
      return [...sec.querySelectorAll('tbody tr')]
        .map(r => (r.querySelector('.risk-link') || {}).textContent || '');
    }""")
    check("列表页「合作期间主体风险监控情况」概览表 12 行",
          len(list_types) == 12, f"实际 {len(list_types)}")

    page.goto(f"{BASE}/pages/report-compliance-monitoring.html", wait_until="networkidle")
    page.wait_for_timeout(1000)
    detail_types = page.evaluate("""() => {
      return [...document.querySelectorAll('.info-section-title')]
        .filter(h => h.querySelector('.sec-index'))
        .map(h => {
          const t = h.textContent.trim();
          const chip = h.querySelector('.cat-chip');
          return {
            name: t.replace(/^[①-⑫]/, '').replace((chip ? chip.textContent : ''), '').trim(),
            tag: chip ? chip.textContent.trim() : '',
            cls: chip ? chip.className : ''
          };
        });
    }""")
    check("详情页 12 个监控区块", len(detail_types) == 12, f"实际 {len(detail_types)}")

    if len(list_types) == 12 and len(detail_types) == 12:
        for i, (a, b) in enumerate(zip(list_types, detail_types), 1):
            check(f"第 {i} 项 列表页「{a}」= 详情页「{b['name']}」", a == b["name"],
                  f"列表 {a} / 详情 {b['name']}")

    # 类型标签（分类列）= 详情页标签
    list_tags = page.evaluate("""() => {
      const sec = document.querySelector('.monitoring-entry');
      if (!sec) return [];
      return [...sec.querySelectorAll('tbody tr')]
        .map(r => (r.querySelector('.group-label') || {}).textContent || '');
    }""")
    if len(list_tags) == 12 and len(detail_types) == 12:
        for i, (a, b) in enumerate(zip(list_tags, detail_types), 1):
            check(f"第 {i} 项 类型标签一致：{a}", a == b["tag"], f"列表 {a} / 详情 {b['tag']}")

    check("无 JS 错误", not errs, "; ".join(errs[:3]))
    br.close()

print(f"\n通过 {len(PASS)}/{len(PASS) + len(FAIL)}")
if FAIL:
    print("未通过：")
    for f in FAIL:
        print("  -", f)
    sys.exit(1)
print("全部通过")
