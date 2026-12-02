#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KPI 提案稿一致性验证

用法:
    python3 scripts/verify_kpi_proposal.py            # 校验本地文档
    python3 scripts/verify_kpi_proposal.py <url>      # 校验已上线页面（可选）

校验两类：
    A. 文档自身：中性平台名、无内部标记、HTML/DOCX 同源、结构完整
    B. 文档与原型一致：提案里写的每个系统状态字段，必须在原型源码里真实存在
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC_DIR = os.path.join(ROOT, 'docs-kpi')
MD = os.path.join(DOC_DIR, 'kpi-proposal.md')
HTML = os.path.join(DOC_DIR, 'kpi-proposal.html')

PLATFORM = '大宗商品数字供应链平台'
BANNED = ['豫港通', '待补充', '待裁决', '待确认', '⚠️', '✅', '🔷']

# 提案里引用的系统事实 → 原型里必须能找到的证据
FACTS = [
    ('业务线状态 6 态', [
        '执行中', '完结审批中', '完结审批驳回', '上游已完结', '下游已完结', '已完结'],
        ['pages/report-compliance.html']),
    ('材料完善度 5 项', [
        '双签合同', '发票', '货转单', '结算单', '付款单'],
        ['pages/changelog.html']),
    ('6 环节审批', [
        '合同', '货转', '付款', '退款', '结算单', '追保函'],
        ['pages/changelog.html']),
    ('采购侧 5 环节', [
        '合同签订', '货物运输', '资金流水', '结算单', '发票'],
        ['pages/business-line-detail.html']),
    ('销售侧 5 环节', [
        '合同签订', '货物运输', '回款', '结算单', '发票'],
        ['pages/business-line-detail.html']),
    ('合同双签 / 单签', ['双签', '单签'],
     ['pages/report-compliance.html', 'pages/business-line-detail.html']),
    ('预警 3 类', ['企业监控', '交易监控', '价格波动'], ['pages/warning-list.html']),
    ('预警 4 状态', ['待处理', '已跟进', '已处理', '超 7 日未处理'],
     ['pages/warning-list.html']),
    ('合规报告模块名', ['合规验证报告'], ['pages/report-compliance.html']),
    ('台账模块名', ['项目台账表'], ['shared/js/']),
]


def read(p):
    if not os.path.exists(p):
        return ''
    return open(p, encoding='utf-8').read()


def main():
    url = sys.argv[1] if len(sys.argv) > 1 else None
    md = read(MD)
    html = read(HTML)
    if url:
        import urllib.request
        html = urllib.request.urlopen(url, timeout=20).read().decode('utf-8', 'ignore')

    fails, checks = [], 0

    def ck(cond, label):
        nonlocal checks
        checks += 1
        if not cond:
            fails.append(label)

    # ---------- A. 文档自身 ----------
    ck(bool(md), '源稿存在')
    ck(bool(html), 'HTML 存在（或已上线可访问）')
    ck(PLATFORM in md, '源稿用中性平台名')
    ck('豫港通' not in md and '豫港通' not in html, '无「豫港通」项目名')
    for b in BANNED:
        ck(b not in md, '源稿无内部标记 %s' % b)
        if html:
            ck(b not in html, 'HTML 无内部标记 %s' % b)
    ck(html.count('<h1') == 1, 'HTML 只有 1 个一级标题')
    ck('<nav' not in html, 'HTML 无导航侧栏（独立成页）')
    ck(not re.search(r'(src|href)="https?://', html), 'HTML 无外链（自包含）')
    ck('生成日期' in html, 'HTML 有生成日期')

    # 目录锚点全部命中
    if html:
        ids = set(re.findall(r'<h2 id="([^"]+)"', html))
        hrefs = re.findall(r'<li><a href="#([^"]+)"', html)
        ck(len(hrefs) >= 9, '目录条目 >= 9')
        ck(all(x in ids for x in hrefs), '目录锚点全部命中')

    # 关键章节齐备
    for sec in ('提案背景', '三步推导', '三种类型', '指标卡', '取数点',
                '首批落地', '三级呈现', '落地节奏', '需业主决策'):
        ck(sec in md, '章节存在：%s' % sec)

    # 5 个首批指标都在
    for m in ('业务线完结率', '节点及时率', '双签合规率', '材料齐全率', '预警闭环率'):
        ck(m in md, '首批指标存在：%s' % m)

    # 目标值不得出现编造数字：指标卡里的目标值一律写「观察期结束后确定」
    for m in ('业务线完结率', '节点及时率', '双签合规率', '材料齐全率', '预警闭环率'):
        blk = md.split('指标名 | %s' % m, 1)
        if len(blk) > 1:
            seg = blk[1][:900]
            ck('观察期结束后确定' in seg, '%s 的目标值写为观察期后确定' % m)

    # ---------- B. 文档与原型一致 ----------
    for label, items, files in FACTS:
        for it in items:
            ck(it in md, '提案含系统事实：%s / %s' % (label, it))
            found = False
            for f in files:
                fp = os.path.join(ROOT, f)
                if os.path.isdir(fp):
                    txt = ''.join(read(os.path.join(r, x)) for r, _, fs in
                                  os.walk(fp) for x in fs if x.endswith(('.html', '.js')))
                else:
                    txt = read(fp)
                if it in txt:
                    found = True
                    break
            ck(found, '原型中存在：%s / %s' % (label, it))

    print('检查 %d 项，失败 %d 项' % (checks, len(fails)))
    for f in fails:
        print('  ✗ %s' % f)
    if not fails:
        print('✅ 全部通过')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
