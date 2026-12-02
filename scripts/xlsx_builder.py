#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最小 xlsx 构建器（XML 直写，不用 openpyxl）。

按 minimax-xlsx CREATE 规范：
  · 派生值一律 Excel 公式（调用方在 cells 里给 `<f>`）
  · 样式槽位固定见 STYLE；新增样式只追加不修改
  · 合并区被覆盖的单元格补空单元格（更符合 OOXML 规范）

用法:
    b = Builder()
    b.add_sheet('名称', header=[...], rows=[[cell, ...], ...],
                cols=[(1,1,7)], merges=['B2:B5'])
    b.save('/path/out.xlsx')
"""
import os
import shutil
import subprocess

SKILL = os.path.expanduser('~/.minimax/skills/minimax-xlsx')
WORK = '/tmp/_xlsx_builder_work'

# 样式槽位（styles.xml 中 cellXfs 的下标）
STYLE = {
    'header': 13,        # 表头：粗体 + 浅灰底 + 边框 + 居中换行
    'text': 14,          # 正文文本 + 边框
    'seq': 15,           # 序号 + 边框 + 居中
    'group': 16,         # 分组列（合并）+ 淡蓝底 + 边框 + 居中
    'cat': 17,           # 分类列（合并）+ 边框 + 居中
    'rule': 18,          # 长文本 + 边框 + 顶端换行
    'num_formula': 19,   # 合计公式（黑字 + #,##0 + 边框 + 居中）
    'xref_formula': 20,  # 跨表引用公式（绿字 + #,##0 + 边框 + 居中）
    'note': 21,          # 说明正文（无边框 + 顶端换行）
    'total': 22,         # 合计行标签（粗体 + 浅灰底 + 边框）
    'result': 23,        # 判定结果列（红字 + 边框 + 顶端换行）
}

_STYLES_XML = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="4">
    <numFmt numFmtId="164" formatCode="$#,##0;($#,##0);&quot;-&quot;"/>
    <numFmt numFmtId="165" formatCode="0.0%"/>
    <numFmt numFmtId="166" formatCode="0.0x"/>
    <numFmt numFmtId="167" formatCode="#,##0"/>
  </numFmts>
  <fonts count="6">
    <font><sz val="11"/><name val="Calibri"/></font>
    <font><sz val="11"/><name val="Calibri"/><color rgb="000000FF"/></font>
    <font><sz val="11"/><name val="Calibri"/><color rgb="00000000"/></font>
    <font><sz val="11"/><name val="Calibri"/><color rgb="00008000"/></font>
    <font><b/><sz val="11"/><name val="Calibri"/><color rgb="00000000"/></font>
    <!-- 5: 判定结果红字 -->
    <font><sz val="11"/><name val="Calibri"/><color rgb="FFC00000"/></font>
  </fonts>
  <fills count="5">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="00FFFF00"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF3F4F6"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFAFBFF"/><bgColor indexed="64"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FFD1D5DB"/></left>
      <right style="thin"><color rgb="FFD1D5DB"/></right>
      <top style="thin"><color rgb="FFD1D5DB"/></top>
      <bottom style="thin"><color rgb="FFD1D5DB"/></bottom>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="24">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>
    <xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>
    <xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1"/>
    <xf numFmtId="0" fontId="4" fillId="0" borderId="0" xfId="0" applyFont="1"/>
    <xf numFmtId="164" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyNumberFormat="1"/>
    <xf numFmtId="164" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1" applyNumberFormat="1"/>
    <xf numFmtId="165" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyNumberFormat="1"/>
    <xf numFmtId="165" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1" applyNumberFormat="1"/>
    <xf numFmtId="167" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyNumberFormat="1"/>
    <xf numFmtId="167" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1" applyNumberFormat="1"/>
    <xf numFmtId="1" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyNumberFormat="1"/>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>
    <xf numFmtId="0" fontId="4" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="0" fillId="4" borderId="1" xfId="0" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="top" wrapText="1"/></xf>
    <xf numFmtId="167" fontId="2" fillId="0" borderId="1" xfId="0" applyFont="1" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="167" fontId="3" fillId="0" borderId="1" xfId="0" applyFont="1" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment horizontal="left" vertical="top" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="4" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="5" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="top" wrapText="1"/></xf>
  </cellXfs>
  <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


def esc(s):
    return (str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
             .replace('"', '&quot;'))


def col_letter(n):
    s = ''
    while n > 0:
        n, rem = divmod(n - 1, 26)
        s = chr(65 + rem) + s
    return s


class Cell(object):
    """单元格：文本 / 数字 / 公式。"""

    def __init__(self, kind, value, style, formula=None):
        self.kind = kind          # 's' | 'n' | 'f'
        self.value = value
        self.style = style
        self.formula = formula

    @staticmethod
    def text(v, style):
        return Cell('s', v, style)

    @staticmethod
    def number(v, style):
        return Cell('n', v, style)

    @staticmethod
    def formula(f, style, cached=None):
        return Cell('f', cached, style, formula=f)

    @staticmethod
    def blank(style):
        return Cell('n', None, style)


class Builder(object):
    def __init__(self):
        self.sheets = []      # [(name, xml)]
        self.strings = []
        self._idx = {}
        self.refs = 0

    def s(self, text):
        """登记共享字符串，返回下标。"""
        if text not in self._idx:
            self._idx[text] = len(self.strings)
            self.strings.append(text)
        return self._idx[text]

    def _c(self, ref, cell):
        if cell.kind == 's':
            self.refs += 1
            return '<c r="%s" t="s" s="%d"><v>%d</v></c>' % (ref, cell.style, self.s(cell.value))
        if cell.kind == 'f':
            v = '' if cell.value is None else '<v>%s</v>' % cell.value
            return '<c r="%s" s="%d"><f>%s</f>%s</c>' % (ref, cell.style, esc(cell.formula), v)
        if cell.value is None:
            return '<c r="%s" s="%d"/>' % (ref, cell.style)
        return '<c r="%s" s="%d"><v>%s</v></c>' % (ref, cell.style, cell.value)

    def add_sheet(self, name, header, rows, cols=None, merges=None,
                  row_heights=None, freeze=True, tab=False):
        """header: [文本]；rows: [[Cell, ...]]；cols: [(min,max,width)]。"""
        parts = []
        if header:
            cells = ''.join(
                self._c('%s1' % col_letter(i + 1), Cell.text(h, STYLE['header']))
                for i, h in enumerate(header))
            parts.append('<row r="1" ht="24" customHeight="1">%s</row>' % cells)
        for ri, row in enumerate(rows, start=2):
            cells = ''.join(self._c('%s%d' % (col_letter(ci + 1), ri), c)
                            for ci, c in enumerate(row))
            h = (row_heights or {}).get(ri)
            ht = ' ht="%d" customHeight="1"' % h if h else ''
            parts.append('<row r="%d"%s>%s</row>' % (ri, ht, cells))
        col_xml = ''
        if cols:
            items = ''.join('<col min="%d" max="%d" width="%s" customWidth="1"/>'
                            % (a, b, w) for a, b, w in cols)
            col_xml = '<cols>%s</cols>' % items
        merge_xml = ''
        if merges:
            merge_xml = '<mergeCells count="%d">%s</mergeCells>' % (
                len(merges), ''.join('<mergeCell ref="%s"/>' % m for m in merges))
        pane = ('<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
                if freeze else '')
        view = '<sheetView tabSelected="1" workbookViewId="0">%s</sheetView>' % pane if tab \
            else '<sheetView workbookViewId="0">%s</sheetView>' % pane
        xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
               '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
               'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
               '<sheetViews>%s</sheetViews>'
               '<sheetFormatPr defaultRowHeight="15" x14ac:dyDescent="0.25" '
               'xmlns:x14ac="http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac"/>'
               '%s<sheetData>%s</sheetData>%s'
               '<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>'
               '</worksheet>' % (view, col_xml, ''.join(parts), merge_xml))
        self.sheets.append((name, xml))

    def save(self, path):
        if os.path.exists(WORK):
            shutil.rmtree(WORK)
        shutil.copytree(os.path.join(SKILL, 'templates', 'minimal_xlsx'), WORK)

        sst = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
               '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
               'count="%d" uniqueCount="%d">%s</sst>'
               % (self.refs, len(self.strings),
                  ''.join('<si><t%s>%s</t></si>'
                          % (' xml:space="preserve"' if s != s.strip() else '', esc(s))
                          for s in self.strings)))
        open(os.path.join(WORK, 'xl', 'sharedStrings.xml'), 'w', encoding='utf-8').write(sst)
        open(os.path.join(WORK, 'xl', 'styles.xml'), 'w', encoding='utf-8').write(_STYLES_XML)

        sheet_tags, rel_tags, ct_tags = [], [], []
        for i, (name, xml) in enumerate(self.sheets, start=1):
            open(os.path.join(WORK, 'xl', 'worksheets', 'sheet%d.xml' % i), 'w',
                 encoding='utf-8').write(xml)
            rid = 'rId1' if i == 1 else 'rId%d' % (i + 2)   # rId2/rId3 留给 styles/sharedStrings
            sheet_tags.append('<sheet name="%s" sheetId="%d" r:id="%s"/>' % (esc(name), i, rid))
            rel_tags.append('  <Relationship Id="%s" '
                            'Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                            'relationships/worksheet" Target="worksheets/sheet%d.xml"/>' % (rid, i))
            ct_tags.append('  <Override PartName="/xl/worksheets/sheet%d.xml" '
                           'ContentType="application/vnd.openxmlformats-officedocument.'
                           'spreadsheetml.worksheet+xml"/>' % i)

        wb = open(os.path.join(WORK, 'xl', 'workbook.xml'), encoding='utf-8').read()
        wb = wb.replace('<sheet name="Sheet1" sheetId="1" r:id="rId1"/>', ''.join(sheet_tags))
        open(os.path.join(WORK, 'xl', 'workbook.xml'), 'w', encoding='utf-8').write(wb)

        rels = open(os.path.join(WORK, 'xl', '_rels', 'workbook.xml.rels'), encoding='utf-8').read()
        rels = rels.replace('</Relationships>', '\n'.join(rel_tags) + '\n</Relationships>')
        open(os.path.join(WORK, 'xl', '_rels', 'workbook.xml.rels'), 'w', encoding='utf-8').write(rels)

        ct = open(os.path.join(WORK, '[Content_Types].xml'), encoding='utf-8').read()
        ct = ct.replace('</Types>', '\n'.join(ct_tags) + '\n</Types>')
        open(os.path.join(WORK, '[Content_Types].xml'), 'w', encoding='utf-8').write(ct)

        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path):
            os.remove(path)
        r = subprocess.run(['python3', os.path.join(SKILL, 'scripts', 'xlsx_pack.py'), WORK, path],
                           capture_output=True, text=True)
        print((r.stdout or r.stderr).strip())
        return os.path.exists(path)
