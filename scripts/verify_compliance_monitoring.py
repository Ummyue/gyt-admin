#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合规验证报告 · 合作期间主体风险监控详情页验证（v1.40.0）。

需求：
1. 补做「合作期间主体风险监控情况」模块的详情页
2. 点击该模块中的**任意文字或区域**即可打开详情页

用法: python3 scripts/verify_compliance_monitoring.py [BASE_URL]
"""
import sys
import os

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pb_auth import add_gate_cookie, host_of  # noqa: E402

PASS, FAIL = [], []

# 12 类监控信息（与 report-compliance-detail.html 区块 2 的 12 行一致）
ITEMS = [
    "工商信息变更", "工商信息异常", "税务评级异常",
    "被执行人核查", "被列入失信被执行人", "被限制高消费", "股权冻结核查",
    "破产重整核查", "严重违法核查", "税收违法核查",
    "欠税公告核查", "动产抵押核查",
]
# 分类
GROUPS = {
    "工商变更": ITEMS[0:3],
    "司法诉讼": ITEMS[3:10],
    "经营风险": ITEMS[10:12],
}


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(f"{'✅' if cond else '❌'} {name}" + (f"  — {detail}" if detail and not cond else ""))


def main():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 1600, "height": 1000})
        add_gate_cookie(ctx, host_of(BASE))
        page = ctx.new_page()
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)

        # ---------- 1. 合规验证报告详情页：模块可点击 ----------
        page.goto(f"{BASE}/pages/report-compliance-detail.html", wait_until="networkidle")
        page.wait_for_timeout(900)
        block = page.locator(".monitoring-entry")
        check("合规报告详情页存在「合作期间主体风险监控情况」可点击模块", block.count() == 1,
              f"实际 {block.count()} 个")
        check("模块标题为「合作期间主体风险监控情况」",
              "合作期间主体风险监控情况" in block.inner_text(), block.inner_text()[:60])
        check("模块带「查看详情」提示",
              "查看详情" in block.inner_text(), block.inner_text()[:80])
        check("模块可点击（cursor: pointer）",
              block.evaluate("e => getComputedStyle(e).cursor") == "pointer")

        # 12 个信息类型都在模块里
        mod_text = block.inner_text()
        missing = [x for x in ITEMS if x not in mod_text]
        check("模块内含 12 类监控信息", not missing, f"缺 {missing}")

        # ---------- 2. 点击模块内任意位置都能跳转 ----------
        # 2a 点标题文字
        page.locator(".monitoring-entry .info-section-title").click()
        page.wait_for_timeout(1200)
        check("点击模块标题可跳转到详情页",
              page.url.endswith("report-compliance-monitoring.html"), page.url)
        check("新详情页可访问且有内容",
              len(page.locator("body").inner_text()) > 500)

        # 2b 点模块内表格里的「信息类型」文字（risk-link）
        page.goto(f"{BASE}/pages/report-compliance-detail.html", wait_until="networkidle")
        page.wait_for_timeout(900)
        page.locator(".monitoring-entry td.risk-link").first.click()
        page.wait_for_timeout(1200)
        check("点击模块内表格文字可跳转到详情页",
              page.url.endswith("report-compliance-monitoring.html"), page.url)

        # 2c 点模块内数字（信息数量）也可跳转
        page.goto(f"{BASE}/pages/report-compliance-detail.html", wait_until="networkidle")
        page.wait_for_timeout(900)
        page.locator(".monitoring-entry tbody td span.num-zero").first.click()
        page.wait_for_timeout(1200)
        check("点击模块内数量单元格可跳转到详情页",
              page.url.endswith("report-compliance-monitoring.html"), page.url)

        # ---------- 2d. 业务完整性校验表：已移除两项 ----------
        # 注意：上一步点击后已跳到新详情页，需先回到合规报告详情页
        page.goto(f"{BASE}/pages/report-compliance-detail.html", wait_until="networkidle")
        page.wait_for_timeout(800)
        tbl_txt = page.locator(".integrity-table").inner_text()
        check("业务完整性校验表不含「赎货总额」", "赎货总额" not in tbl_txt)
        check("业务完整性校验表不含「还款总额」", "还款总额" not in tbl_txt)
        check("业务完整性校验表仍含「已付款（元）」", "已付款（元）" in tbl_txt)
        check("业务完整性校验表仍含「回款情况」", "回款情况" in tbl_txt)
        check("业务完整性校验表仍含「回款总额」", "回款总额" in tbl_txt)
        up_span = page.evaluate(
            "() => { const td = document.querySelector('.integrity-table td.module-cell.pay-up');"
            " return td ? td.getAttribute('rowspan') : ''; }")
        check("「上游资金流」分组 rowspan = 2", up_span == "2", f"实际 {up_span!r}")

        # ---------- 3. 新详情页内容 ----------
        page.goto(f"{BASE}/pages/report-compliance-monitoring.html", wait_until="networkidle")
        page.wait_for_timeout(900)
        title = page.locator("h1.page-h1").inner_text()
        check("详情页标题为「合作期间主体风险监控情况」",
              "合作期间主体风险监控" in title, title)
        crumb = page.locator(".breadcrumb-inline").inner_text()
        check("详情页面包屑含「合规验证报告」", "合规验证报告" in crumb, crumb.replace("\n", " "))
        check("详情页面包屑含「合作期间主体风险监控」",
              "合作期间主体风险监控" in crumb, crumb.replace("\n", " "))

        sections = page.locator(".info-section")
        n_sec = sections.count()
        check("详情页有 12 个信息类型区块（+1 概览）", n_sec == 13, f"实际 {n_sec}")

        body_text = page.locator("body").inner_text()
        missing = [x for x in ITEMS if x not in body_text]
        check("详情页含全部 12 类监控信息标题", not missing, f"缺 {missing}")
        # ---------- 3b. v1.59.0：各类目标题后的胶囊标签已去掉 ----------
        # （原「工商变更 / 司法诉讼 / 经营风险」分类胶囊已移除，
        #   原 3 条「详情页含 XX 分类标签」断言随之失效，改为下面的胶囊回归防护）
        chips = page.locator(".cat-chip").count()
        check("详情页类目胶囊标签已去掉（工商变更/司法诉讼/经营风险）", chips == 0,
              f"实际残留 {chips} 个")
        heads3 = page.locator(".info-section-title")
        titles3 = [heads3.nth(i).inner_text().strip() for i in range(heads3.count())]
        cat_titles = [t for t in titles3 if t.split("\n")[-1].strip() in ITEMS]
        check("12 个类目标题只保留序号 + 名称（无胶囊文案）",
              len(cat_titles) == 12
              and all(t.split("\n")[0].strip() for t in cat_titles),
              f"实际 {cat_titles[:3]}（共 {len(cat_titles)}）")
        check("类目标题文本中不含胶囊文案「工商变更/司法诉讼/经营风险」",
              not any(w in t for t in titles3 for w in ("工商变更", "司法诉讼", "经营风险")),
              f"实际 {titles3[:3]}")

        # 表格字段
        heads = page.locator(".risk-table thead th").all_inner_texts()
        check("详情页表格含字段表头", len(heads) >= 6, f"实际 {len(heads)} 列")
        for f in ["变更事项", "变更前", "变更后", "案号", "执行法院", "登记编号", "抵押人"]:
            check(f"详情页表格含「{f}」字段", any(f in h for h in heads), f"表头 {heads}")

        # 空状态
        empties = page.locator(".empty-box").count()
        check("无数据的监控类型显示空状态", empties >= 6, f"实际 {empties} 个空状态")

        # 返回按钮
        check("详情页有返回按钮", page.locator("button.btn-secondary").count() >= 1)

        # 无 JS 错误 / 无 404
        bad = [r for r in page.evaluate("() => 1 ? [] : []")] if False else []
        check("无 JS 错误", not errs, "; ".join(errs[:3]))

        br.close()

    print(f"\n通过 {len(PASS)}/{len(PASS) + len(FAIL)}")
    if FAIL:
        print("未通过：")
        for f in FAIL:
            print("  -", f)
        sys.exit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
