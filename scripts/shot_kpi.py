#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KPI 提案稿 HTML 视觉自检：截图 + 结构断言"""
import os
import sys

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = 'file://' + os.path.join(ROOT, 'docs-kpi', 'kpi-proposal.html')
OUT = '/tmp/kpi_shot'
os.makedirs(OUT, exist_ok=True)

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 1280, 'height': 1000})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(SRC, wait_until='load')
    pg.wait_for_timeout(300)

    h = pg.evaluate("""() => {
      const bad = [];
      const t = document.body.innerText;
      ['豫港通','待补充','待裁决','待确认','⚠️','✅','🔷'].forEach(k => {
        if (t.includes(k)) bad.push(k);
      });
      const toc = document.querySelector('.toc');
      const tocLinks = toc ? toc.querySelectorAll('a').length : 0;
      let broken = 0;
      if (toc) toc.querySelectorAll('a').forEach(a => {
        if (!document.getElementById(a.getAttribute('href').slice(1))) broken++;
      });
      const tabs = document.querySelectorAll('table');
      let overflow = 0;
      tabs.forEach(t => { if (t.scrollWidth > t.clientWidth + 4) overflow++; });
      return {
        bad, tocLinks, broken, tables: tabs.length, overflow,
        h1: document.querySelectorAll('h1').length,
        h2: document.querySelectorAll('h2').length,
        h3: document.querySelectorAll('h3').length,
        nav: document.querySelectorAll('nav').length,
        heroBg: getComputedStyle(document.querySelector('.hero')).backgroundImage.slice(0, 40),
        bodyFont: getComputedStyle(document.body).fontSize,
        scrollW: document.documentElement.scrollWidth,
        clientW: document.documentElement.clientWidth,
      };
    }""")
    print('结构:', h)
    print('pageerror:', errs)
    pg.screenshot(path=OUT + '/full.png', full_page=True)
    pg.screenshot(path=OUT + '/top.png', clip={'x': 0, 'y': 0, 'width': 1280, 'height': 1000})
    # 目录 + 第一章
    pg.evaluate("document.querySelector('.toc').scrollIntoView()")
    pg.wait_for_timeout(200)
    pg.screenshot(path=OUT + '/mid.png')
    b.close()
print('截图 →', OUT)
