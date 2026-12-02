#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验规则清单 xlsx 产物校验（XML 级；本机 openpyxl/pandas 不可用时的兜底）。

校验：
  1. 包结构：workbook / rels / [Content_Types] / worksheets 四方一致
  2. 样式索引不越界；合并区被覆盖单元格齐全
  3. sharedStrings count/uniqueCount 与实际引用一致
  4. 公式引用的工作表存在、公式无前导等号
  5. 业务内容：Sheet1 21 条与源 md 逐条一致（5 列全量比对）
  6. Sheet2 公式与分组汇总正确
"""
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from export_check_rules_xlsx import parse_md  # noqa: E402

XLSX = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'docs', '校验规则清单.xlsx')
SRC_MD = os.path.join(ROOT, 'docs', '校验规则清单.md')
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
RNS = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'

PASS, FAIL = [], []


def ck(cond, label, detail=''):
    (PASS if cond else FAIL).append(label)
    print('%s %s%s' % ('✅' if cond else '❌', label, ('  — ' + detail) if detail and not cond else ''))


z = zipfile.ZipFile(XLSX)
names = set(z.namelist())

for need in ('[Content_Types].xml', '_rels/.rels', 'xl/workbook.xml',
             'xl/_rels/workbook.xml.rels', 'xl/styles.xml', 'xl/sharedStrings.xml'):
    ck(need in names, '包内含 %s' % need)
for n in ('sheet1', 'sheet2', 'sheet3'):
    ck('xl/worksheets/%s.xml' % n in names, '包内含 xl/worksheets/%s.xml' % n)

wb = ET.fromstring(z.read('xl/workbook.xml'))
sheets = wb.find(NS + 'sheets').findall(NS + 'sheet')
sheet_names = [s.get('name') for s in sheets]
ck(sheet_names == ['校验规则清单', '分组汇总', '说明'], '工作表名与顺序正确', str(sheet_names))

rels = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
rel_map = {r.get('Id'): r.get('Target') for r in rels}
for s in sheets:
    rid = s.get(RNS + 'id')
    ck(rid in rel_map, 'sheet「%s」的 rId 有映射' % s.get('name'))
    ck('xl/' + rel_map.get(rid, '') in names,
       'sheet「%s」映射到实际文件' % s.get('name'))

ct = z.read('[Content_Types].xml').decode('utf-8')
for n in ('sheet1', 'sheet2', 'sheet3'):
    ck('/xl/worksheets/%s.xml' % n in ct, '[Content_Types] 含 %s.xml' % n)

styles = ET.fromstring(z.read('xl/styles.xml'))
cellxfs = styles.find(NS + 'cellXfs').findall(NS + 'xf')
n_xf = len(cellxfs)
ck(styles.find(NS + 'cellXfs').get('count') == str(n_xf), 'cellXfs count 与实际一致')
bad_s = []
for n in ('sheet1', 'sheet2', 'sheet3'):
    x = ET.fromstring(z.read('xl/worksheets/%s.xml' % n))
    for c in x.iter(NS + 'c'):
        if c.get('s') is not None and int(c.get('s')) >= n_xf:
            bad_s.append((n, c.get('r'), c.get('s')))
ck(not bad_s, '所有单元格样式索引在范围内', str(bad_s[:5]))

sst = ET.fromstring(z.read('xl/sharedStrings.xml'))
sis = sst.findall(NS + 'si')
ck(int(sst.get('uniqueCount')) == len(sis), 'uniqueCount == <si> 数量')
refs = 0
for n in ('sheet1', 'sheet2', 'sheet3'):
    x = ET.fromstring(z.read('xl/worksheets/%s.xml' % n))
    refs += len([c for c in x.iter(NS + 'c') if c.get('t') == 's'])
ck(int(sst.get('count')) == refs, 'sharedStrings count == 实际 t="s" 引用数',
   '%s vs %s' % (sst.get('count'), refs))

for n in ('sheet1', 'sheet2', 'sheet3'):
    x = ET.fromstring(z.read('xl/worksheets/%s.xml' % n))
    for f in x.iter(NS + 'f'):
        for q in re.findall(r"'([^']+)'!", f.text or ''):
            ck(q in sheet_names, '公式引用的工作表存在：%s' % q)
        ck(f.text and not f.text.startswith('='), '公式无前导等号', f.text or '')


def cellmap(n):
    x = ET.fromstring(z.read('xl/worksheets/sheet%d.xml' % n))
    out = {}
    for c in x.iter(NS + 'c'):
        v = c.find(NS + 'v')
        val = None
        if v is not None and v.text is not None:
            if c.get('t') == 's':
                val = ''.join(t.text or '' for t in sis[int(v.text)].iter(NS + 't'))
            else:
                val = v.text
        out[c.get('r')] = val
    return out


src = parse_md(SRC_MD)
ck(len(src) == 21, '源 md 21 条', str(len(src)))
m1 = cellmap(1)

# 检查分类 / 校验项 按层级回填合并区
x1 = ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
mc = x1.find(NS + 'mergeCells')
merges = [m.get('ref') for m in mc.findall(NS + 'mergeCell')]
fill = {}
for ref in merges:
    a, b = ref.split(':')
    ca = re.match(r'([A-Z]+)(\d+)', a).groups()
    cb = re.match(r'([A-Z]+)(\d+)', b).groups()
    for rr in range(int(ca[1]), int(cb[1]) + 1):
        for cc in range(ord(ca[0]) - 64, ord(cb[0]) - 64 + 1):
            fill['%s%d' % (chr(64 + cc), rr)] = '%s%s' % (ca[0], ca[1])

bad = []
for i, r in enumerate(src):
    xl = i + 2
    got = []
    for col in 'BCDEF':
        k = '%s%d' % (col, xl)
        v = m1.get(k)
        if v in (None, '') and k in fill:
            v = m1.get(fill[k])
        got.append(v)
    exp = [r[0], r[1], r[2], r[3], r[4]]
    if got != exp:
        bad.append((xl, exp, got))
ck(not bad, 'Sheet1 21 条 × 5 列与源 md 逐条一致', str(bad[:2]))
ck(len(merges) == 5, 'Sheet1 合并区 5 个（检查分类2 + 校验项3）', str(len(merges)))
covered_ok = True
for ref in merges:
    a, b = ref.split(':')
    ca = re.match(r'([A-Z]+)(\d+)', a).groups()
    cb = re.match(r'([A-Z]+)(\d+)', b).groups()
    for rr in range(int(ca[1]), int(cb[1]) + 1):
        for cc in range(ord(ca[0]) - 64, ord(cb[0]) - 64 + 1):
            if '%s%d' % (chr(64 + cc), rr) not in m1:
                covered_ok = False
ck(covered_ok, '合并区被覆盖单元格齐全')

m2 = cellmap(2)
f_map = {}
x2 = ET.fromstring(z.read('xl/worksheets/sheet2.xml'))
for c in x2.iter(NS + 'c'):
    f = c.find(NS + 'f')
    if f is not None:
        f_map[c.get('r')] = f.text
ck(len(f_map) == 9, 'Sheet2 公式 9 个（8 组 + 1 合计）', str(len(f_map)))
exp_f = {'C2': "COUNTA('校验规则清单'!$D$2:$D$3)",
         'C5': "COUNTA('校验规则清单'!$D$6:$D$6)",
         'C6': "COUNTA('校验规则清单'!$D$7:$D$14)",
         'C8': "COUNTA('校验规则清单'!$D$16:$D$21)",
         'C9': "COUNTA('校验规则清单'!$D$22:$D$22)",
         'C10': 'SUM(C2:C9)'}
for k, want in exp_f.items():
    ck(f_map.get(k) == want, 'Sheet2 %s 公式正确' % k, '%s' % f_map.get(k))
ck(m2.get('C10') == '21', 'Sheet2 合计缓存值 = 21', '%s' % m2.get('C10'))
# 「校验结果」列用红字样式 23
styles_f = {}
for c in ET.fromstring(z.read('xl/worksheets/sheet1.xml')).iter(NS + 'c'):
    styles_f[c.get('r')] = c.get('s')
ck(all(styles_f.get('F%d' % i) == '23' for i in range(2, 23)),
   'F 列（校验结果）21 行全部用红字样式 23')

print('\n通过 %d/%d' % (len(PASS), len(PASS) + len(FAIL)))
if FAIL:
    print('未通过：')
    for f in FAIL:
        print('  -', f)
    sys.exit(1)
print('全部通过')
