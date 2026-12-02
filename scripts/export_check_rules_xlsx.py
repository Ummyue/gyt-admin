#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""导出「校验规则清单」为 xlsx。

源：docs/校验规则清单.md（user 提供图的逐条誊录，21 条）
层级：检查分类 → 校验项 → 检查规则（合并单元格表达关系）

产出：docs/校验规则清单.xlsx
  Sheet1 校验规则清单 —— 序号/检查分类/校验项/检查规则/检查过程/校验结果
                        检查分类、校验项按层级纵向合并；「校验结果」列红字
  Sheet2 分组汇总     —— 各校验项条数（COUNTA 跨表引用公式）+ 合计（SUM 公式）
  Sheet3 说明         —— 来源、导出范围、对应关系、维护提示

用法:
    python3 scripts/export_check_rules_xlsx.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from xlsx_builder import Builder, Cell, STYLE, col_letter  # noqa: E402

SRC_MD = os.path.join(ROOT, 'docs', '校验规则清单.md')
OUT = os.path.join(ROOT, 'docs', '校验规则清单.xlsx')
DATE = '2026-12-03'
PLATFORM = '大宗商品数字供应链平台'

SHEET1, SHEET2, SHEET3 = '校验规则清单', '分组汇总', '说明'


def parse_md(path):
    """解析源 md 的校验规则表 → [(检查分类, 校验项, 检查规则, 检查过程, 校验结果)]"""
    txt = open(path, encoding='utf-8').read()
    rows = []
    for ln in txt.split('\n'):
        ln = ln.strip()
        if not ln.startswith('|'):
            continue
        cells = [c.strip() for c in re.split(r'(?<!\\)\|', ln.strip().strip('|'))]
        if len(cells) != 5:
            continue
        if cells[0] in ('检查分类',) or set(cells[0]) <= set('-: '):
            continue
        rows.append([c.replace('<br>', '\n') for c in cells])
    return rows


rows = parse_md(SRC_MD)
if not rows:
    print('❌ 未解析到校验规则')
    sys.exit(1)
print('解析到 %d 条校验规则' % len(rows))

# 层级：检查分类 → 校验项 → 行区间
groups = []          # [(检查分类, [(校验项, 起止行, 条数)])]
for i, r in enumerate(rows):
    xl = i + 2       # sheet 行号（1 是表头）
    if not groups or groups[-1][0] != r[0]:
        groups.append((r[0], []))
    if not groups[-1][1] or groups[-1][1][-1][0] != r[1]:
        groups[-1][1].append([r[1], xl, xl, 0])
    groups[-1][1][-1][2] = xl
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

for i, r in enumerate(rows):
    xl = i + 2
    cells = [Cell.number(i + 1, STYLE['seq'])]
    # 检查分类：分组首行写值，其余补空单元格（合并区）
    if any(g[0] == r[0] and g[1][0][1] == xl for g in groups):
        cells.append(Cell.text(r[0], STYLE['group']))
    else:
        cells.append(Cell.blank(STYLE['group']))
    # 校验项：同一（检查分类, 校验项）内首行写值，其余补空
    if any(c0[0] == r[1] and c0[1] == xl for g in groups for c0 in g[1]):
        cells.append(Cell.text(r[1], STYLE['cat']))
    else:
        cells.append(Cell.blank(STYLE['cat']))
    cells.append(Cell.text(r[2], STYLE['rule']))
    cells.append(Cell.text(r[3], STYLE['rule']))
    cells.append(Cell.text(r[4], STYLE['result']))
    s1.append(cells)

b.add_sheet(SHEET1,
            header=['序号', '检查分类', '校验项', '检查规则', '检查过程', '校验结果'],
            rows=s1,
            cols=[(1, 1, 7), (2, 2, 16), (3, 3, 18), (4, 4, 30), (5, 5, 46), (6, 6, 52)],
            merges=merge1, freeze=True, tab=True)

# ---------------------------------------------------------------- Sheet2
s2 = []
merge2 = []
xl = 2
sum_rows = []
for mod, cats in groups:
    start = xl
    for cat, r0, r1, n in cats:
        f = "COUNTA('%s'!$D$%d:$D$%d)" % (SHEET1, r0, r1)
        s2.append([Cell.text(mod, STYLE['group']),
                   Cell.text(cat, STYLE['cat']),
                   Cell.formula(f, STYLE['xref_formula'], cached=n)])
        sum_rows.append(xl)
        xl += 1
    if xl - 1 > start:
        merge2.append('A%d:A%d' % (start, xl - 1))
s2.append([Cell.text('合计', STYLE['total']),
           Cell.text('—', STYLE['total']),
           Cell.formula('SUM(C%d:C%d)' % (sum_rows[0], sum_rows[-1]),
                        STYLE['num_formula'], cached=len(rows))])
b.add_sheet(SHEET2,
            header=['检查分类', '校验项', '校验规则条数'],
            rows=s2,
            cols=[(1, 1, 16), (2, 2, 20), (3, 3, 14)],
            merges=merge2, freeze=True)

# ---------------------------------------------------------------- Sheet3
n_cat = len(groups)
n_item = sum(len(g[1]) for g in groups)
notes = [
    ('数据来源', 'user 提供图（2026-12-03）· 校验规则表，逐条誊录；源文件 docs/校验规则清单.md'),
    ('导出日期', DATE),
    ('导出范围', '检查分类 / 校验项 / 检查规则 / 检查过程 / 校验结果 五列全量导出，共 %d 条' % len(rows)),
    ('层级关系', '检查分类（%d 类）→ 校验项（%d 类）→ 检查规则（%d 条）；清单表中检查分类与校验项为纵向合并单元格'
     % (n_cat, n_item, len(rows))),
    ('颜色约定', '「校验结果」列在源图中为红色判定说明，导出后整列保持红字；「检查过程」列以「•」开头的行为补充说明'),
    ('占位说明', '{企业名称} {品名} {金额} 等花括号内容为源图中的取数字段占位，未做展开'),
    ('维护提示', '源文件改完后重跑 scripts/export_check_rules_xlsx.py 即可；分组汇总页条数为公式，随清单表自动重算'),
]
s3 = [[Cell.text(k, STYLE['note']), Cell.text(v, STYLE['note'])] for k, v in notes]
b.add_sheet(SHEET3, header=None, rows=s3,
            cols=[(1, 1, 14), (2, 2, 92)], freeze=False)

ok = b.save(OUT)
if not ok:
    print('❌ 打包失败')
    sys.exit(1)
print('✅ 输出：%s（%.1f KB）' % (OUT, os.path.getsize(OUT) / 1024))
