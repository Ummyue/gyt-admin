#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""导出「十不准及四流一致性校验」三列（业务模块/检查分类/检查规则）为 xlsx。

数据源：pages/report-compliance-detail.html 的 .forbidden-table（按 rowspan 还原
业务模块 → 检查分类 → 检查规则 三级对应）。

产出：docs/十不准及四流一致性校验检查项清单.xlsx
  Sheet1 十不准检查项清单 —— 三级对应（业务模块/检查分类纵向合并单元格）
  Sheet2 分组汇总         —— 各检查分类项数（COUNTA 跨表引用公式）+ 合计（SUM）
  Sheet3 说明             —— 数据来源与口径

实现：XML 直写（scripts/xlsx_builder.py），不用 openpyxl；派生值一律 Excel 公式。

用法:
    python3 scripts/export_compliance_items_xlsx.py
"""
import os
import re
import shutil
import subprocess
import sys
import html as html_mod

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from xlsx_builder import Builder, Cell, STYLE  # noqa: E402

SRC_PAGE = os.path.join(ROOT, 'pages', 'report-compliance-detail.html')
OUT = os.path.join(ROOT, 'docs', '十不准及四流一致性校验检查项清单.xlsx')
PLATFORM = '大宗商品数字供应链平台'
DATE = '2026-12-03'

SHEET1, SHEET2, SHEET3 = '十不准检查项清单', '分组汇总', '说明'


def extract_rows():
    """从页面源码解析十不准表 → [(业务模块, 检查分类, 检查规则)]"""
    page_html = open(SRC_PAGE, encoding='utf-8').read()
    i = page_html.index('<table class="forbidden-table">')
    blk = page_html[i:page_html.index('</table>', i)]
    out = []
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>', blk, re.S):
        cells = re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)
        # 去标签 → 反转义实体（&gt; &lt; &amp; &nbsp; 等）
        ts = [html_mod.unescape(re.sub(r'<[^>]+>', '', c)).strip() for c in cells]
        if len(ts) == 5:      # 业务模块(rowspan) + 分类 + 规则 + ...
            out.append((ts[0], ts[1], ts[2]))
        elif len(ts) == 4:    # 分类 + 规则 + ...
            out.append((None, ts[0], ts[1]))
        elif len(ts) == 3:    # 规则 + ...
            out.append((None, None, ts[0]))
    # 回填 rowspan 覆盖的 业务模块 / 检查分类
    res, mod, cat = [], '', ''
    for m, c, rule in out:
        if m:
            mod = m
        if c:
            cat = c
        res.append((mod, cat, rule))
    return res


rows = extract_rows()
if not rows:
    print('❌ 未从页面解析到检查项')
    sys.exit(1)
print('解析到 %d 个检查项' % len(rows))

# 分组：业务模块 → [(检查分类, 起止行, 条数)]
groups = []
for i, (mod, cat, _rule) in enumerate(rows):
    r = i + 2
    if not groups or groups[-1][0] != mod:
        groups.append((mod, []))
    if not groups[-1][1] or groups[-1][1][-1][0] != cat:
        groups[-1][1].append([cat, r, r, 0])
    groups[-1][1][-1][2] = r
    groups[-1][1][-1][3] += 1

b = Builder()

# ---------------------------------------------------------------- Sheet1
s1 = []
merge1 = []
for mod, cats in groups:
    if cats[-1][2] > cats[0][1]:
        merge1.append('B%d:B%d' % (cats[0][1], cats[-1][2]))
    for cat, r0, r1, _ in cats:
        if r1 > r0:
            merge1.append('C%d:C%d' % (r0, r1))

for i, (mod, cat, rule) in enumerate(rows):
    r = i + 2
    cells = [Cell.number(i + 1, STYLE['seq'])]
    if any(g[0] == mod and g[1][0][1] == r for g in groups):
        cells.append(Cell.text(mod, STYLE['group']))
    else:
        cells.append(Cell.blank(STYLE['group']))
    if any(c0[0] == cat and c0[1] == r for g in groups for c0 in g[1]):
        cells.append(Cell.text(cat, STYLE['cat']))
    else:
        cells.append(Cell.blank(STYLE['cat']))
    cells.append(Cell.text(rule, STYLE['rule']))
    s1.append(cells)

b.add_sheet(SHEET1,
            header=['序号', '业务模块', '检查分类', '检查规则'],
            rows=s1,
            cols=[(1, 1, 7), (2, 2, 16), (3, 3, 20), (4, 4, 48)],
            merges=merge1, freeze=True, tab=True)

# ---------------------------------------------------------------- Sheet2
s2 = []
merge2 = []
r = 2
sum_rows = []
for mod, cats in groups:
    start = r
    for cat, r0, r1, n in cats:
        f = "COUNTA('%s'!$D$%d:$D$%d)" % (SHEET1, r0, r1)
        s2.append([Cell.text(mod, STYLE['group']),
                   Cell.text(cat, STYLE['cat']),
                   Cell.formula(f, STYLE['xref_formula'], cached=n)])
        sum_rows.append(r)
        r += 1
    if r - 1 > start:
        merge2.append('A%d:A%d' % (start, r - 1))
s2.append([Cell.text('合计', STYLE['total']),
           Cell.text('—', STYLE['total']),
           Cell.formula('SUM(C%d:C%d)' % (sum_rows[0], sum_rows[-1]),
                        STYLE['num_formula'], cached=len(rows))])
b.add_sheet(SHEET2,
            header=['业务模块', '检查分类', '检查项数'],
            rows=s2,
            cols=[(1, 1, 16), (2, 2, 22), (3, 3, 12)],
            merges=merge2, freeze=True)

# ---------------------------------------------------------------- Sheet3
notes = [
    ('数据来源', '%s · 合规验证报告详情页 ·「十不准及四流一致性校验」表（pages/report-compliance-detail.html）' % PLATFORM),
    ('导出日期', DATE),
    ('导出范围', '业务模块 / 检查分类 / 检查规则 三列，按页面上的三级对应关系还原；未包含「检查过程」「检验结果」两列'),
    ('对应关系', '业务模块（%d 类）→ 检查分类（%d 类）→ 检查规则（%d 项）；清单表中业务模块与检查分类为纵向合并单元格，与页面呈现一致'
     % (len(groups), sum(len(g[1]) for g in groups), len(rows))),
    ('当前口径', '共 %d 项检查项；其中%s' % (len(rows), '、'.join(
        '%s %d 项' % (g[0], sum(c[3] for c in g[1])) for g in groups))),
    ('维护提示', '本表由页面源码解析导出，页面调整后重新跑本脚本即可；分组汇总页的检查项数为公式，随清单表自动重算'),
]
s3 = [[Cell.text(k, STYLE['note']), Cell.text(v, STYLE['note'])] for k, v in notes]
b.add_sheet(SHEET3, header=None, rows=s3, cols=[(1, 1, 14), (2, 2, 92)], freeze=False)

if not b.save(OUT):
    print('❌ 打包失败')
    sys.exit(1)
print('✅ 输出：%s（%.1f KB）' % (OUT, os.path.getsize(OUT) / 1024))
