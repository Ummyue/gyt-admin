#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
系统使用 KPI 提案 → 独立成页 HTML + Word 导出器

用法:
    python3 scripts/export_kpi.py

产出:
    docs-kpi/kpi-proposal.html   独立成页、可投屏/打印的对外汇报稿（零外部依赖）
    docs-kpi/kpi-proposal.docx   同一份内容的 Word 版

说明:
    · 视觉规范复用 scripts/export_docs.py 的 CSS（与对外交付文档包同一套）
    · 独立成页：不带文档导航侧栏、不带内部来源说明
    · 平台名用中性名「大宗商品数字供应链平台」
"""
import argparse
import html
import os
import re
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import export_docs  # noqa: E402  复用 md_to_html / CSS
import export_word  # noqa: E402  复用 md_to_docx

SRC = os.path.join(ROOT, 'docs-kpi', 'kpi-proposal.md')
PLATFORM = '大宗商品数字供应链平台'
DOC_TITLE = '系统使用 KPI 提案'

# 独立成页的附加样式：居中正文 + 目录卡片 + 打印优化
EXTRA_CSS = """
body{background:var(--bg)}
main{margin:0 auto;max-width:980px;padding:36px 44px 80px}
.toc{background:#fff;border:1px solid var(--bd);border-radius:9px;padding:16px 20px 12px;margin:0 0 28px}
.toc-t{font-size:12px;color:var(--tx3);font-weight:600;letter-spacing:.5px;margin-bottom:8px}
.toc ol{margin:0;padding-left:0;list-style:none;columns:2;column-gap:28px}
.toc li{margin:3px 0;font-size:13.5px;break-inside:avoid}
.toc a{color:var(--tx2);text-decoration:none}
.toc a:hover{color:var(--pri)}
.meta{display:flex;flex-wrap:wrap;gap:8px 10px;margin:14px 0 0}
.meta span{background:#eff6ff;color:#1d4ed8;border-radius:10px;padding:2px 10px;font-size:12px}
table td{min-width:100px}
.hero h1{margin-bottom:4px}
.foot{margin-top:44px}
@media print{main{max-width:100%;padding:0}.toc{break-after:avoid}
h2,h3{break-after:avoid}table{break-inside:auto}tr{break-inside:avoid}}
"""


def esc(s):
    return html.escape(s, quote=False)


def strip_h1(md):
    """去掉正文首个 H1 —— 标题已由 hero 承载，避免页面上出现两个一级标题。"""
    out, dropped = [], False
    for ln in md.split('\n'):
        if not dropped and re.match(r'^#\s+\S', ln):
            dropped = True
            continue
        out.append(ln)
    return '\n'.join(out)


def build_toc(md):
    """从 md 的二级标题生成两栏目录。"""
    items = []
    for ln in md.split('\n'):
        m = re.match(r'^##\s+(.*)', ln)
        if m:
            t = re.sub(r'[*`]', '', m.group(1)).strip()
            tid = re.sub(r'[^\w\u4e00-\u9fff-]', '', t)[:40]
            items.append('<li><a href="#%s">%s</a></li>' % (tid, esc(t)))
    if not items:
        return ''
    return ('<div class="toc"><div class="toc-t">目录</div><ol>%s</ol></div>'
            % ''.join(items))


def build_html(md):
    today = date.today().isoformat()
    hero = """
<div class="hero">
  <h1>%s</h1>
  <p class="sub">%s</p>
  <p>从《操作手册》推导指标 · 三类指标分层 · 5 个可直接取数的首批指标</p>
  <div class="meta">
    <span>汇报对象：业主管理层</span>
    <span>生成日期：%s</span>
    <span>适用范围：系统操作与业务使用</span>
  </div>
</div>
""" % (esc(DOC_TITLE), esc(PLATFORM), today)

    body = export_docs.md_to_html(strip_h1(md), shift=0)
    foot = ('<div class="foot">%s · %s<br>生成日期：%s</div>'
            % (esc(PLATFORM), esc(DOC_TITLE), today))

    return """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s · %s</title>
<style>%s
%s</style></head><body>
<main>%s%s%s
%s
</main></body></html>""" % (esc(DOC_TITLE), esc(PLATFORM), export_docs.CSS, EXTRA_CSS,
                            hero, build_toc(md), body, foot)


def build_docx(md, path):
    """Word 版：正文同源，标题只出现一次（head 提供标题，源稿 H1 去掉）。"""
    head = '# %s · %s\n\n> 汇报对象：业主管理层 ｜ 生成日期：%s\n\n---\n\n' % (
        PLATFORM, DOC_TITLE, date.today().isoformat())
    return export_word.md_to_docx(head + strip_h1(md), path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=SRC)
    ap.add_argument('--out-dir', default=os.path.join(ROOT, 'docs-kpi'))
    ap.add_argument('--no-docx', action='store_true')
    a = ap.parse_args()

    if not os.path.exists(a.src):
        print('❌ 找不到源稿：%s' % a.src)
        return 1
    md = open(a.src, encoding='utf-8').read()
    out = os.path.abspath(a.out_dir)
    os.makedirs(out, exist_ok=True)

    hp = os.path.join(out, 'kpi-proposal.html')
    with open(hp, 'w', encoding='utf-8') as f:
        f.write(build_html(md))
    print('✅ HTML：%s（%.1f KB，自包含可投屏/打印）'
          % (hp, os.path.getsize(hp) / 1024))

    if not a.no_docx:
        dp = os.path.join(out, 'kpi-proposal.docx')
        try:
            build_docx(md, dp)
            print('✅ Word：%s（%.1f KB）' % (dp, os.path.getsize(dp) / 1024))
        except ImportError:
            print('⚠️ 缺 python-docx，跳过 Word 导出')
    return 0


if __name__ == '__main__':
    sys.exit(main() or 0)
