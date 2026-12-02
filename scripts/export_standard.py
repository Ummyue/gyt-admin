#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
对外独立成页文档导出器（HTML + Word）

用法:
    python3 scripts/export_standard.py --src docs-usage-standard/usage-ops-standard.md \
        --out-dir docs-usage-standard --title "系统使用与运维标准（建议稿）"

产出:
    <out-dir>/<src 名>.html   独立成页、可投屏/打印、零外部依赖
    <out-dir>/<src 名>.docx   同源 Word 版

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

PLATFORM = '大宗商品数字供应链平台'

# 独立成页的附加样式：居中正文 + 目录卡片 + 打印优化
EXTRA_CSS = """
body{background:var(--bg)}
main{margin:0 auto;max-width:1180px;padding:36px 44px 80px}
.toc{background:#fff;border:1px solid var(--bd);border-radius:9px;padding:16px 20px 12px;margin:0 0 28px}
.toc-t{font-size:12px;color:var(--tx3);font-weight:600;letter-spacing:.5px;margin-bottom:8px}
.toc ol{margin:0;padding-left:0;list-style:none;columns:2;column-gap:28px}
.toc li{margin:3px 0;font-size:13.5px;break-inside:avoid}
.toc a{color:var(--tx2);text-decoration:none}
.toc a:hover{color:var(--pri)}
.meta{display:flex;flex-wrap:wrap;gap:8px 10px;margin:14px 0 0}
.meta span{background:#eff6ff;color:#1d4ed8;border-radius:10px;padding:2px 10px;font-size:12px}
table td{min-width:100px}
table td:first-child{min-width:44px}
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
            tid = re.sub(r'[^\w一-鿿-]', '', t)[:40]
            items.append('<li><a href="#%s">%s</a></li>' % (tid, esc(t)))
    if not items:
        return ''
    return ('<div class="toc"><div class="toc-t">目录</div><ol>%s</ol></div>'
            % ''.join(items))


def build_html(md, title, subtitle, chips):
    today = date.today().isoformat()
    chip_html = ''.join('<span>%s</span>' % esc(c) for c in chips)
    hero = """
<div class="hero">
  <h1>%s</h1>
  <p class="sub">%s</p>
  <p>%s</p>
  <div class="meta">%s</div>
</div>
""" % (esc(title), esc(PLATFORM), esc(subtitle), chip_html)

    body = export_docs.md_to_html(strip_h1(md), shift=0)
    foot = ('<div class="foot">%s · %s<br>生成日期：%s</div>'
            % (esc(PLATFORM), esc(title), today))

    return """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s · %s</title>
<style>%s
%s</style></head><body>
<main>%s%s%s
%s
</main></body></html>""" % (esc(title), esc(PLATFORM), export_docs.CSS, EXTRA_CSS,
                            hero, build_toc(md), body, foot)


def build_docx(md, path, title):
    """Word 版：正文同源，标题只出现一次（head 提供标题，源稿 H1 去掉）。"""
    head = '# %s · %s\n\n> 生成日期：%s\n\n---\n\n' % (
        PLATFORM, title, date.today().isoformat())
    return export_word.md_to_docx(head + strip_h1(md), path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--out-dir', required=True)
    ap.add_argument('--title', required=True)
    ap.add_argument('--subtitle', default='')
    ap.add_argument('--chip', action='append', default=[],
                    help='副标题下方的标签，可重复')
    a = ap.parse_args()

    src = os.path.abspath(a.src)
    if not os.path.exists(src):
        print('❌ 找不到源稿：%s' % src)
        return 1
    md = open(src, encoding='utf-8').read()
    out = os.path.abspath(a.out_dir)
    os.makedirs(out, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src))[0]

    hp = os.path.join(out, stem + '.html')
    with open(hp, 'w', encoding='utf-8') as f:
        f.write(build_html(md, a.title, a.subtitle, a.chip))
    print('✅ HTML：%s（%.1f KB，自包含可投屏/打印）'
          % (hp, os.path.getsize(hp) / 1024))

    dp = os.path.join(out, stem + '.docx')
    try:
        build_docx(md, dp, a.title)
        print('✅ Word：%s（%.1f KB）' % (dp, os.path.getsize(dp) / 1024))
    except ImportError:
        print('⚠️ 缺 python-docx，跳过 Word 导出')
    return 0


if __name__ == '__main__':
    sys.exit(main() or 0)
