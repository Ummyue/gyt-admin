#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""xlsx 产物 XML 级校验（本机 openpyxl/pandas 不可用时的兜底）。

校验：
  1. 包结构：workbook / rels / [Content_Types] / worksheets 四方一致
  2. 样式索引不越界；合并区引用合法且被覆盖单元格齐全
  3. sharedStrings count/uniqueCount 与实际引用一致
  4. 公式引用的工作表存在
  5. 业务内容核对：Sheet1 的三级对应与页面导出数据逐条一致
"""
import html as html_mod
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XLSX = sys.argv[1] if len(sys.argv) > 1 else \
    os.path.join(ROOT, 'docs', '十不准及四流一致性校验检查项清单.xlsx')
PAGE = os.path.join(ROOT, 'pages', 'report-compliance-detail.html')
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
RNS = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'

PASS, FAIL = [], []


def ck(cond, label, detail=''):
    (PASS if cond else FAIL).append(label)
    print('%s %s%s' % ('✅' if cond else '❌', label, ('  — ' + detail) if detail and not cond else ''))


z = zipfile.ZipFile(XLSX)
names = set(z.namelist())

# 1. 包结构
for need in ('[Content_Types].xml', '_rels/.rels', 'xl/workbook.xml',
             'xl/_rels/workbook.xml.rels', 'xl/styles.xml', 'xl/sharedStrings.xml'):
    ck(need in names, '包内含 %s' % need)
for n in ('xl/worksheets/sheet1.xml', 'xl/worksheets/sheet2.xml', 'xl/worksheets/sheet3.xml'):
    ck(n in names, '包内含 %s' % n)

wb = ET.fromstring(z.read('xl/workbook.xml'))
sheets = wb.find(NS + 'sheets').findall(NS + 'sheet')
sheet_names = [s.get('name') for s in sheets]
ck(sheet_names == ['十不准检查项清单', '分组汇总', '说明'],
   '工作表名与顺序正确', str(sheet_names))

rels = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
rel_map = {r.get('Id'): r.get('Target') for r in rels}
for s in sheets:
    rid = s.get(RNS + 'id')
    ck(rid in rel_map, 'sheet「%s」的 rId 有映射' % s.get('name'))
    tgt = 'xl/' + rel_map.get(rid, '')
    ck(tgt in names, 'sheet「%s」映射到实际文件 %s' % (s.get('name'), tgt))

ct = z.read('[Content_Types].xml').decode('utf-8')
for n in ('sheet1', 'sheet2', 'sheet3'):
    ck('/xl/worksheets/%s.xml' % n in ct, '[Content_Types] 含 %s.xml' % n)

# 2. 样式索引
styles = ET.fromstring(z.read('xl/styles.xml'))
cellxfs = styles.find(NS + 'cellXfs').findall(NS + 'xf')
n_xf = len(cellxfs)
ck(styles.find(NS + 'cellXfs').get('count') == str(n_xf), 'cellXfs count 与实际一致')
bad_s = []
for n in ('sheet1', 'sheet2', 'sheet3'):
    x = ET.fromstring(z.read('xl/worksheets/%s.xml' % n))
    for c in x.iter(NS + 'c'):
        s = c.get('s')
        if s is not None and int(s) >= n_xf:
            bad_s.append((n, c.get('r'), s))
ck(not bad_s, '所有单元格样式索引在范围内', str(bad_s[:5]))

# 3. sharedStrings
sst = ET.fromstring(z.read('xl/sharedStrings.xml'))
sis = sst.findall(NS + 'si')
uniq = int(sst.get('uniqueCount'))
cnt = int(sst.get('count'))
ck(uniq == len(sis), 'uniqueCount == <si> 数量', '%d vs %d' % (uniq, len(sis)))
refs = 0
for n in ('sheet1', 'sheet2', 'sheet3'):
    x = ET.fromstring(z.read('xl/worksheets/%s.xml' % n))
    refs += len([c for c in x.iter(NS + 'c') if c.get('t') == 's'])
ck(cnt == refs, 'sharedStrings count == 实际 t="s" 引用数', '%d vs %d' % (cnt, refs))

# 4. 公式引用的工作表
for n in ('sheet1', 'sheet2', 'sheet3'):
    x = ET.fromstring(z.read('xl/worksheets/%s.xml' % n))
    for f in x.iter(NS + 'f'):
        for q in re.findall(r"'([^']+)'!", f.text or ''):
            ck(q in sheet_names, '公式引用的工作表存在：%s' % q)
        ck(f.text and not f.text.startswith('='), '公式无前导等号', f.text or '')

# 5. 业务内容核对
def cellmap(sheet):
    x = ET.fromstring(z.read('xl/worksheets/sheet%d.xml' % sheet))
    out = {}
    for c in x.iter(NS + 'c'):
        v = c.find(NS + 'v')
        val = None
        if v is not None and v.text is not None:
            if c.get('t') == 's':
                val = ''.join(t.text or '' for t in sis[int(v.text)].iter(NS + 't'))
            else:
                val = v.text
        out[c.get('r')] = (val, c.find(NS + 'f'))
    return out


def col_letter(n):
    s = ''
    while n > 0:
        n, rem = divmod(n - 1, 26)
        s = chr(65 + rem) + s
    return s


def page_rows():
    ph = open(PAGE, encoding='utf-8').read()
    i = ph.index('<table class="forbidden-table">')
    blk = ph[i:ph.index('</table>', i)]
    out, mod, cat = [], '', ''
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>', blk, re.S):
        cs = re.findall(r'<td[^>]*>(.*?)</td>', r, re.S)
        ts = [html_mod.unescape(re.sub(r'<[^>]+>', '', c)).strip() for c in cs]
        if len(ts) == 5:
            mod, cat = ts[0], ts[1]
        elif len(ts) == 4:
            cat = ts[0]
        elif len(ts) == 3:
            pass
        else:
            continue
        out.append((mod, cat, ts[-3] if len(ts) >= 3 else ''))
    return out


m1 = cellmap(1)
src = page_rows()
ck(len(src) == 28, '源数据 28 行')
# D 列（检查规则）逐条比对
bad = []
for i, (mod, cat, rule) in enumerate(src):
    r = i + 2
    got = m1.get('D%d' % r, (None, None))[0]
    if got != rule:
        bad.append((r, rule, got))
ck(not bad, 'Sheet1 检查规则 28 条与页面渲染逐条一致', str(bad[:3]))
# B/C 分组首行
gb = [m1.get('B%d' % (i + 2), (None, None))[0] for i in range(28)]
gc = [m1.get('C%d' % (i + 2), (None, None))[0] for i in range(28)]
ck(gb[0] == '主体准入类' and gb[16] == '交易实质类' and gb[27] == '货权管控类',
   '业务模块分组首行正确', str([gb[0], gb[16], gb[27]]))
ck(gc[0] == '主责主业合规' and gc[4] == '空壳企业风险' and gc[8] == '关联关系风险'
   and gc[13] == '资质缺失风险' and gc[16] == '合同异常风险' and gc[24] == '价格公允性风险'
   and gc[25] == '交易真实性风险' and gc[27] == '货权转移风险',
   '检查分类分组首行正确', str(gc[:28]))

# 合并区
x1 = ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
mc = x1.find(NS + 'mergeCells')
merges = [m.get('ref') for m in mc.findall(NS + 'mergeCell')]
ck(len(merges) == 8, 'Sheet1 合并区 8 个（业务模块2 + 检查分类6）', str(len(merges)))
ck(all(ref in m1 for ref in merges for ref in
       ['%s%d' % (c, r) for c in 'BC' for r in range(int(ref.split(':')[0][1:]), int(ref.split(':')[1][1:]) + 1)]
       for ref in [ref]), '合并区被覆盖单元格齐全')

# Sheet2 公式
m2 = cellmap(2)
f_cells = [(k, v[1].text) for k, v in m2.items() if v[1] is not None]
ck(len(f_cells) == 9, 'Sheet2 公式 9 个（8 组 + 1 合计）', str(len(f_cells)))
exp = {'C2': 'COUNTA(\'十不准检查项清单\'!$D$2:$D$5)',
       'C5': 'COUNTA(\'十不准检查项清单\'!$D$15:$D$17)',
       'C9': 'COUNTA(\'十不准检查项清单\'!$D$29:$D$29)',
       'C10': 'SUM(C2:C9)'}
for k, want in exp.items():
    got = dict(f_cells).get(k)
    ck(got == want, 'Sheet2 %s 公式正确' % k, '%s' % got)

print('\n通过 %d/%d' % (len(PASS), len(PASS) + len(FAIL)))
if FAIL:
    print('未通过：')
    for f in FAIL:
        print('  -', f)
    sys.exit(1)
print('全部通过')
