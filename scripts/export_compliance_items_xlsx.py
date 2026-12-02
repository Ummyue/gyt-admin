#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""导出「十不准及四流一致性校验」三列（业务模块/检查分类/检查规则）为 xlsx。

数据源：pages/report-compliance-detail.html 的 .forbidden-table（按 rowspan 还原
业务模块 → 检查分类 → 检查规则 三级对应）。

产出：docs/十不准及四流一致性校验检查项清单.xlsx
  Sheet1 十不准检查项清单 —— 三级对应（业务模块/检查分类纵向合并单元格）
  Sheet2 分组汇总         —— 各检查分类项数（COUNTA 跨表引用公式）+ 合计（SUM）
  Sheet3 说明             —— 数据来源与口径

实现：按 minimax-xlsx CREATE 规范 XML 直写（不用 openpyxl）；派生值一律 Excel 公式。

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
SKILL = os.path.expanduser('~/.minimax/skills/minimax-xlsx')
SRC_PAGE = os.path.join(ROOT, 'pages', 'report-compliance-detail.html')
OUT = os.path.join(ROOT, 'docs', '十不准及四流一致性校验检查项清单.xlsx')
WORK = '/tmp/kpi_xlsx_work'
PLATFORM = '大宗商品数字供应链平台'
DATE = '2026-12-03'

SHEET1, SHEET2, SHEET3 = '十不准检查项清单', '分组汇总', '说明'


def esc(s):
    return (s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
             .replace('"', '&quot;'))


# ---------------------------------------------------------------- 1. 抽取三列
def extract_rows():
    page_html = open(SRC_PAGE, encoding='utf-8').read()
    i = page_html.index('<table class="forbidden-table">')
    blk = page_html[i:page_html.index('</table>', i)]
    out = []
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>', blk, re.S):
        cells = re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)
        # 去标签 → 反转义实体（&gt; &lt; &amp; &nbsp; 等）
        txts = [html_mod.unescape(re.sub(r'<[^>]+>', '', c)).strip() for c in cells]
        if len(txts) == 5:      # 业务模块(rowspan) + 分类 + 规则 + ...
            out.append((txts[0], txts[1], txts[2]))
        elif len(txts) == 4:    # 分类 + 规则 + ...
            out.append((None, txts[0], txts[1]))
        elif len(txts) == 3:    # 规则 + ...
            out.append((None, None, txts[0]))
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

# ---------------------------------------------------------------- 2. 字符串表
strings, idx_of = [], {}
ref_count = 0


def S(s):
    if s not in idx_of:
        idx_of[s] = len(strings)
        strings.append(s)
    return idx_of[s]


def sref(s):
    global ref_count
    ref_count += 1
    return S(s)


# ---------------------------------------------------------------- 3. Sheet1
s1 = []
cells = ''.join('<c r="%s1" t="s" s="13"><v>%d</v></c>' % (c, sref(t))
                for c, t in zip('ABCD', ['序号', '业务模块', '检查分类', '检查规则']))
s1.append('<row r="1" ht="24" customHeight="1">%s</row>' % cells)

merge1 = []
for mod, cats in groups:
    if cats[-1][2] > cats[0][1]:
        merge1.append('B%d:B%d' % (cats[0][1], cats[-1][2]))
    for cat, r0, r1, _ in cats:
        if r1 > r0:
            merge1.append('C%d:C%d' % (r0, r1))

for i, (mod, cat, rule) in enumerate(rows):
    r = i + 2
    b = ['<c r="A%d" s="15"><v>%d</v></c>' % (r, i + 1)]
    if any(g[0] == mod and g[1][0][1] == r for g in groups):
        b.append('<c r="B%d" t="s" s="16"><v>%d</v></c>' % (r, sref(mod)))
    else:
        b.append('<c r="B%d" s="16"/>' % r)
    if any(c0[0] == cat and c0[1] == r for g in groups for c0 in g[1]):
        b.append('<c r="C%d" t="s" s="17"><v>%d</v></c>' % (r, sref(cat)))
    else:
        b.append('<c r="C%d" s="17"/>' % r)
    b.append('<c r="D%d" t="s" s="18"><v>%d</v></c>' % (r, sref(rule)))
    s1.append('<row r="%d" ht="20" customHeight="1">%s</row>' % (r, ''.join(b)))

sheet1 = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
  xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheetViews><sheetView tabSelected="1" workbookViewId="0">
    <pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>
  </sheetView></sheetViews>
  <sheetFormatPr defaultRowHeight="15" x14ac:dyDescent="0.25"
    xmlns:x14ac="http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac"/>
  <cols>
    <col min="1" max="1" width="7" customWidth="1"/>
    <col min="2" max="2" width="16" customWidth="1"/>
    <col min="3" max="3" width="20" customWidth="1"/>
    <col min="4" max="4" width="48" customWidth="1"/>
  </cols>
  <sheetData>%s</sheetData>
  <mergeCells count="%d">%s</mergeCells>
  <pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>
</worksheet>""" % (''.join(s1), len(merge1),
                   ''.join('<mergeCell ref="%s"/>' % m for m in merge1))

# ---------------------------------------------------------------- 4. Sheet2
s2 = []
cells = ''.join('<c r="%s1" t="s" s="13"><v>%d</v></c>' % (c, sref(t))
                for c, t in zip('ABC', ['业务模块', '检查分类', '检查项数']))
s2.append('<row r="1" ht="24" customHeight="1">%s</row>' % cells)

merge2 = []
r = 2
sum_rows = []
for mod, cats in groups:
    mod_start = r
    for cat, r0, r1, n in cats:
        f = "COUNTA('%s'!$D$%d:$D$%d)" % (SHEET1, r0, r1)
        b = ['<c r="A%d" t="s" s="16"><v>%d</v></c>' % (r, sref(mod)),
             '<c r="B%d" t="s" s="17"><v>%d</v></c>' % (r, sref(cat)),
             '<c r="C%d" s="20"><f>%s</f><v>%d</v></c>' % (r, f, n)]
        s2.append('<row r="%d" ht="20" customHeight="1">%s</row>' % (r, ''.join(b)))
        sum_rows.append(r)
        r += 1
    if r - 1 > mod_start:
        merge2.append('A%d:A%d' % (mod_start, r - 1))

s2.append('<row r="%d" ht="22" customHeight="1">'
          '<c r="A%d" t="s" s="22"><v>%d</v></c>'
          '<c r="B%d" t="s" s="22"><v>%d</v></c>'
          '<c r="C%d" s="19"><f>SUM(C%d:C%d)</f><v>%d</v></c>'
          '</row>' % (r, r, sref('合计'), r, sref('—'), r, sum_rows[0], sum_rows[-1], len(rows)))

sheet2 = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
  xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheetViews><sheetView workbookViewId="0">
    <pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>
  </sheetView></sheetViews>
  <sheetFormatPr defaultRowHeight="15" x14ac:dyDescent="0.25"
    xmlns:x14ac="http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac"/>
  <cols>
    <col min="1" max="1" width="16" customWidth="1"/>
    <col min="2" max="2" width="22" customWidth="1"/>
    <col min="3" max="3" width="12" customWidth="1"/>
  </cols>
  <sheetData>%s</sheetData>
  <mergeCells count="%d">%s</mergeCells>
  <pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>
</worksheet>""" % (''.join(s2), len(merge2),
                   ''.join('<mergeCell ref="%s"/>' % m for m in merge2))

# ---------------------------------------------------------------- 5. Sheet3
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
s3 = []
for i, (k, v) in enumerate(notes, 1):
    s3.append('<row r="%d"><c r="A%d" t="s" s="21"><v>%d</v></c>'
              '<c r="B%d" t="s" s="21"><v>%d</v></c></row>'
              % (i, i, sref(k), i, sref(v)))
sheet3 = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
  xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheetViews><sheetView workbookViewId="0"/></sheetViews>
  <sheetFormatPr defaultRowHeight="15" x14ac:dyDescent="0.25"
    xmlns:x14ac="http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac"/>
  <cols>
    <col min="1" max="1" width="16" customWidth="1"/>
    <col min="2" max="2" width="86" customWidth="1"/>
  </cols>
  <sheetData>%s</sheetData>
  <pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>
</worksheet>""" % ''.join(s3)

# ---------------------------------------------------------------- 6. 打包
sst = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
       '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
       'count="%d" uniqueCount="%d">%s</sst>'
       % (ref_count, len(strings),
          ''.join('<si><t%s>%s</t></si>'
                  % (' xml:space="preserve"' if s != s.strip() else '', esc(s))
                  for s in strings)))

BASE = os.path.join(SKILL, 'templates', 'minimal_xlsx')
if os.path.exists(WORK):
    shutil.rmtree(WORK)
shutil.copytree(BASE, WORK)

st = open(os.path.join(WORK, 'xl', 'styles.xml'), encoding='utf-8').read()
st = st.replace('<fills count="3">', '<fills count="5">').replace('</fills>', """    <!-- 3: 表头底色 -->
    <fill><patternFill patternType="solid">
      <fgColor rgb="FFF3F4F6"/><bgColor indexed="64"/>
    </patternFill></fill>
    <!-- 4: 业务模块分组底色 -->
    <fill><patternFill patternType="solid">
      <fgColor rgb="FFFAFBFF"/><bgColor indexed="64"/>
    </patternFill></fill>
  </fills>""")
st = st.replace('<borders count="1">', '<borders count="2">').replace('</borders>', """    <!-- 1: 细线四边框 -->
    <border>
      <left style="thin"><color rgb="FFD1D5DB"/></left>
      <right style="thin"><color rgb="FFD1D5DB"/></right>
      <top style="thin"><color rgb="FFD1D5DB"/></top>
      <bottom style="thin"><color rgb="FFD1D5DB"/></bottom>
      <diagonal/>
    </border>
  </borders>""")
st = st.replace('  </cellXfs>', """    <!-- 13: 表头（粗体 + 浅灰底 + 边框 + 居中换行） -->
    <xf numFmtId="0" fontId="4" fillId="3" borderId="1" xfId="0"
        applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">
      <alignment horizontal="center" vertical="center" wrapText="1"/>
    </xf>
    <!-- 14: 正文文本 + 边框 -->
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0"
        applyBorder="1" applyAlignment="1">
      <alignment horizontal="left" vertical="center" wrapText="1"/>
    </xf>
    <!-- 15: 序号 + 边框 + 居中 -->
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0"
        applyBorder="1" applyAlignment="1">
      <alignment horizontal="center" vertical="center"/>
    </xf>
    <!-- 16: 业务模块（合并单元格 + 淡蓝底 + 边框 + 居中） -->
    <xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0"
        applyFill="1" applyBorder="1" applyAlignment="1">
      <alignment horizontal="center" vertical="center" wrapText="1"/>
    </xf>
    <!-- 17: 检查分类（合并单元格 + 边框 + 居中） -->
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0"
        applyBorder="1" applyAlignment="1">
      <alignment horizontal="center" vertical="center" wrapText="1"/>
    </xf>
    <!-- 18: 检查规则 + 边框 + 顶端对齐换行 -->
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0"
        applyBorder="1" applyAlignment="1">
      <alignment horizontal="left" vertical="top" wrapText="1"/>
    </xf>
    <!-- 19: 合计公式（黑字 + #,##0 + 边框 + 居中） -->
    <xf numFmtId="167" fontId="2" fillId="0" borderId="1" xfId="0"
        applyFont="1" applyNumberFormat="1" applyBorder="1" applyAlignment="1">
      <alignment horizontal="center" vertical="center"/>
    </xf>
    <!-- 20: 跨表引用公式（绿字 + #,##0 + 边框 + 居中） -->
    <xf numFmtId="167" fontId="3" fillId="0" borderId="1" xfId="0"
        applyFont="1" applyNumberFormat="1" applyBorder="1" applyAlignment="1">
      <alignment horizontal="center" vertical="center"/>
    </xf>
    <!-- 21: 说明正文（无边框 + 顶端换行） -->
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"
        applyAlignment="1">
      <alignment horizontal="left" vertical="top" wrapText="1"/>
    </xf>
    <!-- 22: 合计行标签（粗体 + 浅灰底 + 边框） -->
    <xf numFmtId="0" fontId="4" fillId="3" borderId="1" xfId="0"
        applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">
      <alignment horizontal="center" vertical="center"/>
    </xf>
  </cellXfs>""").replace('<cellXfs count="13">', '<cellXfs count="23">')
open(os.path.join(WORK, 'xl', 'styles.xml'), 'w', encoding='utf-8').write(st)

wb = open(os.path.join(WORK, 'xl', 'workbook.xml'), encoding='utf-8').read()
wb = wb.replace('<sheet name="Sheet1" sheetId="1" r:id="rId1"/>',
                '<sheet name="%s" sheetId="1" r:id="rId1"/>'
                '<sheet name="%s" sheetId="2" r:id="rId4"/>'
                '<sheet name="%s" sheetId="3" r:id="rId5"/>' % (SHEET1, SHEET2, SHEET3))
open(os.path.join(WORK, 'xl', 'workbook.xml'), 'w', encoding='utf-8').write(wb)

rels = open(os.path.join(WORK, 'xl', '_rels', 'workbook.xml.rels'), encoding='utf-8').read()
rels = rels.replace('</Relationships>', """  <Relationship Id="rId4"
    Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"
    Target="worksheets/sheet2.xml"/>
  <Relationship Id="rId5"
    Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet"
    Target="worksheets/sheet3.xml"/>
</Relationships>""")
open(os.path.join(WORK, 'xl', '_rels', 'workbook.xml.rels'), 'w', encoding='utf-8').write(rels)

ct = open(os.path.join(WORK, '[Content_Types].xml'), encoding='utf-8').read()
ct = ct.replace('</Types>', """  <Override PartName="/xl/worksheets/sheet2.xml"
    ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/worksheets/sheet3.xml"
    ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
</Types>""")
open(os.path.join(WORK, '[Content_Types].xml'), 'w', encoding='utf-8').write(ct)

open(os.path.join(WORK, 'xl', 'sharedStrings.xml'), 'w', encoding='utf-8').write(sst)
open(os.path.join(WORK, 'xl', 'worksheets', 'sheet1.xml'), 'w', encoding='utf-8').write(sheet1)
open(os.path.join(WORK, 'xl', 'worksheets', 'sheet2.xml'), 'w', encoding='utf-8').write(sheet2)
open(os.path.join(WORK, 'xl', 'worksheets', 'sheet3.xml'), 'w', encoding='utf-8').write(sheet3)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
if os.path.exists(OUT):
    os.remove(OUT)
r = subprocess.run([sys.executable, os.path.join(SKILL, 'scripts', 'xlsx_pack.py'),
                    WORK, OUT], capture_output=True, text=True)
print((r.stdout or r.stderr).strip())
if not os.path.exists(OUT):
    print('❌ 打包失败')
    sys.exit(1)
print('✅ 输出：%s（%.1f KB）' % (OUT, os.path.getsize(OUT) / 1024))
