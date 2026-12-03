#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
对外独立成页文档导出器（HTML + Word），支持多 tab

用法:
    python3 scripts/export_standard.py --src docs-usage-standard/usage-ops-standard.md \
        --out-dir docs-usage-standard --title "系统使用与运维标准（建议稿）" \
        --tab-label "使用与运维标准" \
        --tab "整改清单=docs-usage-standard/remediation-list.md"

产出:
    <out-dir>/<src 名>.html   独立成页、可投屏/打印、零外部依赖
    <out-dir>/<src 名>.docx   同源 Word 版（--no-docx 可跳过）

说明:
    · 视觉规范复用 scripts/export_docs.py 的 CSS（与对外交付文档包同一套）
    · 独立成页：不带文档导航侧栏、不带内部来源说明
    · 平台名用中性名「大宗商品数字供应链平台」
    · 多 tab：--src 为第一个 tab，其余用 --tab "标签=路径" 追加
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

# 独立成页的附加样式：居中正文 + 目录卡片 + tab 条 + 打印优化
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

/* tab 条 */
.tabs{display:flex;gap:2px;border-bottom:1px solid var(--bd);margin:0 0 26px;flex-wrap:wrap}
.tab{appearance:none;border:0;background:transparent;font:inherit;font-size:14.5px;color:var(--tx2);
  padding:10px 20px;cursor:pointer;border-bottom:2px solid transparent;margin-bottom:-1px;
  border-radius:7px 7px 0 0;transition:color .15s,background .15s}
.tab:hover{color:var(--pri);background:#eff6ff}
.tab.on{color:var(--pri);font-weight:600;border-bottom-color:var(--pri);background:#fff}
.tab:focus-visible{outline:2px solid var(--pri);outline-offset:-3px}
.panel{display:none}
.panel.on{display:block}

@media print{main{max-width:100%;padding:0}.toc{break-after:avoid}
h2,h3{break-after:avoid}table{break-inside:auto}tr{break-inside:avoid}
.tabs{display:none}.panel{display:block!important}.panel+.panel{break-before:page}}
"""

TAB_JS = """
(function(){
  var bar=document.querySelector('.tabs'); if(!bar) return;
  var btns=[].slice.call(bar.querySelectorAll('.tab'));
  var panels=[].slice.call(document.querySelectorAll('.panel'));
  function show(i){
    btns.forEach(function(b,k){
      b.classList.toggle('on',k===i);
      b.setAttribute('aria-selected',k===i?'true':'false');
      b.tabIndex=k===i?0:-1;
    });
    panels.forEach(function(p,k){ p.classList.toggle('on',k===i); });
  }
  btns.forEach(function(b,i){
    b.addEventListener('click',function(){ show(i); });
    b.addEventListener('keydown',function(e){
      var n=null;
      if(e.key==='ArrowRight') n=(i+1)%btns.length;
      else if(e.key==='ArrowLeft') n=(i-1+btns.length)%btns.length;
      else if(e.key==='Home') n=0;
      else if(e.key==='End') n=btns.length-1;
      if(n!==null){ e.preventDefault(); show(n); btns[n].focus(); }
    });
  });
  show(0);
})();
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
    # 条目少时用单栏，避免 3 项分两栏显得空
    cols = 'columns:1' if len(items) <= 4 else 'columns:2'
    return ('<div class="toc"><div class="toc-t">目录</div>'
            '<ol style="%s">%s</ol></div>' % (cols, ''.join(items)))


def build_html(tabs, title, subtitle, chips):
    """tabs: [(标签, md 或 None, 原始 HTML 或 None)]"""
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

    btn_html, panel_html = [], []
    for i, (label, md, raw) in enumerate(tabs):
        btn_html.append(
            '<button type="button" class="tab%s" role="tab" id="tabbtn-%d" '
            'aria-controls="tabpanel-%d" aria-selected="%s" tabindex="%d" data-panel="%d">%s</button>'
            % (' on' if i == 0 else '', i, i, 'true' if i == 0 else 'false',
               0 if i == 0 else -1, i, esc(label)))
        if raw is not None:
            body = raw
        else:
            body = build_toc(md) + export_docs.md_to_html(strip_h1(md), shift=0)
        panel_html.append(
            '<section class="panel%s" id="tabpanel-%d" role="tabpanel" '
            'aria-labelledby="tabbtn-%d">%s</section>'
            % (' on' if i == 0 else '', i, i, body))

    tabs_bar = ('<div class="tabs" role="tablist" aria-label="文档分区">%s</div>'
                % ''.join(btn_html)) if len(tabs) > 1 else ''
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
</main>
<script>%s</script></body></html>""" % (esc(title), esc(PLATFORM), export_docs.CSS, EXTRA_CSS,
                            hero, tabs_bar, ''.join(panel_html), foot, TAB_JS)


def build_docx(md, path, title):
    """Word 版：正文同源，标题只出现一次（head 提供标题，源稿 H1 去掉）。"""
    head = '# %s · %s\n\n> 生成日期：%s\n\n---\n\n' % (
        PLATFORM, title, date.today().isoformat())
    return export_word.md_to_docx(head + strip_h1(md), path)


def parse_tab(spec):
    """--tab "标签=路径" → (标签, 绝对路径)"""
    if '=' not in spec:
        print('❌ --tab 格式应为「标签=路径」：%s' % spec)
        return None
    label, path = spec.split('=', 1)
    label = label.strip()
    path = os.path.abspath(path)
    if not os.path.exists(path):
        print('❌ 找不到 tab 源稿：%s' % path)
        return None
    return (label, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--out-dir', required=True)
    ap.add_argument('--title', required=True)
    ap.add_argument('--subtitle', default='')
    ap.add_argument('--chip', action='append', default=[],
                    help='副标题下方的标签，可重复')
    ap.add_argument('--tab-label', default='使用与运维标准',
                    help='第一个 tab 的标签（--src 对应）')
    ap.add_argument('--tab', action='append', default=[],
                    help='追加 tab（markdown 源稿），格式「标签=路径」，可重复')
    ap.add_argument('--tab-html', action='append', default=[],
                    help='追加 tab（原始 HTML 片段），格式「标签=路径」，可重复')
    ap.add_argument('--no-docx', action='store_true')
    a = ap.parse_args()

    src = os.path.abspath(a.src)
    if not os.path.exists(src):
        print('❌ 找不到源稿：%s' % src)
        return 1
    out = os.path.abspath(a.out_dir)
    os.makedirs(out, exist_ok=True)
    stem = os.path.splitext(os.path.basename(src))[0]

    tabs = [(a.tab_label, open(src, encoding='utf-8').read(), None)]
    for spec in a.tab:
        t = parse_tab(spec)
        if not t:
            return 1
        label, path = t
        tabs.append((label, open(path, encoding='utf-8').read(), None))
    for spec in a.tab_html:
        t = parse_tab(spec)
        if not t:
            return 1
        label, path = t
        tabs.append((label, None, open(path, encoding='utf-8').read()))

    hp = os.path.join(out, stem + '.html')
    with open(hp, 'w', encoding='utf-8') as f:
        f.write(build_html(tabs, a.title, a.subtitle, a.chip))
    print('✅ HTML：%s（%.1f KB，%d 个 tab）'
          % (hp, os.path.getsize(hp) / 1024, len(tabs)))

    if a.no_docx:
        print('⏭ 跳过 Word 导出（--no-docx）')
        return 0
    dp = os.path.join(out, stem + '.docx')
    try:
        build_docx(tabs[0][1], dp, a.title)
        print('✅ Word：%s（%.1f KB）' % (dp, os.path.getsize(dp) / 1024))
    except ImportError:
        print('⚠️ 缺 python-docx，跳过 Word 导出')
    return 0


if __name__ == '__main__':
    sys.exit(main() or 0)
