#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《系统使用与运维标准》一致性验证

用法:
    python3 scripts/verify_standard.py

校验三类：
    A. 文档自身：中性平台名、无内部标记、独立成页、结构完整、渲染无错
    B. 与原型一致：附录里每条菜单路径在权限树中真实存在；角色名与内置角色一致
    C. 不编造：时限与标准均为建议值，不出现运行统计类数字
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'docs-usage-standard', 'usage-ops-standard.md')
HTML = os.path.join(ROOT, 'docs-usage-standard', 'usage-ops-standard.html')
TREE = os.path.join(ROOT, 'shared', 'js', 'permission-tree.js')
ROLES_PAGE = os.path.join(ROOT, 'pages', 'account-role-permission.html')

PLATFORM = '大宗商品数字供应链平台'
BANNED = ['豫港通', '待补充', '待裁决', '待确认', '⚠️', '✅', '🔷']

SECTIONS = ['这份标准怎么用', '角色与职责对照', '运维侧日常作业标准',
             '业务侧日常作业标准', '配置变更标准', '故障与异常上报',
             '需业主确认', '作业项与平台功能对照']

ROLES = ['系统管理员', '企业管理员', '业务操作员', '财务专员', '只读查看员']

# 附录里出现的、不属于菜单名的说明性词，校验时跳过
NOT_MENU = {'部署侧执行，平台无对应菜单', '各业务列表', '部署侧记录'}


def read(p):
    return open(p, encoding='utf-8').read() if os.path.exists(p) else ''


def menu_labels():
    t = read(TREE)
    if not t:
        return set()
    s = t[t.index('['):t.rindex(']') + 1]
    d = json.loads(s)
    labels = set()
    for g in d:
        labels.add(g.get('label', ''))
        for sm in g.get('subMenus', []):
            labels.add(sm.get('label', ''))
            for c in sm.get('children', []):
                labels.add(c.get('label', ''))
    return {x for x in labels if x}


def appendix_rows(md):
    """取附录表：每行的『作业项 | 对应菜单路径』。"""
    sec = md.split('## 附录')[-1]
    rows = []
    for ln in sec.split('\n'):
        if ln.strip().startswith('|') and not re.match(r'^\s*\|[\s:|-]+\|\s*$', ln):
            cells = [c.strip() for c in re.split(r'(?<!\\)\|', ln.strip().strip('|'))]
            if len(cells) >= 3 and cells[0] not in ('章节', '---'):
                rows.append(cells)
    return rows


def main():
    md = read(SRC)
    html = read(HTML)
    fails, checks = [], 0

    def ck(cond, label, detail=''):
        nonlocal checks
        checks += 1
        if not cond:
            fails.append(label)
            if detail:
                print('  ✗ %s  — %s' % (label, detail))

    # ---------- A. 文档自身 ----------
    ck(bool(md), '源稿存在')
    ck(bool(html), 'HTML 存在')
    ck(PLATFORM in html, '用中性平台名')
    ck('豫港通' not in md and '豫港通' not in html, '无「豫港通」项目名')
    for b in BANNED:
        ck(b not in md, '源稿无内部标记 %s' % b)
        ck(b not in html, 'HTML 无内部标记 %s' % b)
    ck(html.count('<h1') == 1, 'HTML 只有 1 个一级标题')
    ck('<nav' not in html, '独立成页：无导航侧栏')
    ck(not re.search(r'(src|href)="https?://', html), '自包含：无外链')
    for s in SECTIONS:
        ck(s in md, '章节存在：%s' % s)

    ids = set(re.findall(r'<h2 id="([^"]+)"', html))
    hrefs = re.findall(r'<li><a href="#([^"]+)"', html)
    ck(len(hrefs) >= 8, '目录条目 >= 8')
    ck(all(x in ids for x in hrefs), '目录锚点全部命中')

    # 章节完整性：运维侧 8 项 / 业务侧 10 项
    for sec, n in (('## 三、运维侧日常作业标准', 8), ('## 四、业务侧日常作业标准', 10)):
        blk = md.split(sec)[1].split('\n## ')[0]
        rows = [l for l in blk.split('\n')
                if re.match(r'^\|\s*\d+\s*\|', l.strip())]
        ck(len(rows) == n, '%s 有 %d 条作业项（实际 %d）' % (sec, n, len(rows)))

    # 每条作业项四要素齐备：作业项 / 频率 / 合格标准 / 时限 / 留痕
    for sec in ('## 三、运维侧日常作业标准', '## 四、业务侧日常作业标准'):
        blk = md.split(sec)[1].split('\n## ')[0]
        for ln in blk.split('\n'):
            if re.match(r'^\|\s*\d+\s*\|', ln.strip()):
                cells = [c.strip() for c in re.split(r'(?<!\\)\|', ln.strip().strip('|'))]
                ck(len(cells) == 7, '作业项 7 列齐备：%s' % cells[1][:12])
                ck(bool(cells[2]) and bool(cells[3]) and bool(cells[4]) and bool(cells[5]),
                   '作业项四要素齐备：%s' % cells[1][:12])

    # ---------- B. 与原型一致 ----------
    labels = menu_labels()
    ck(len(labels) > 30, '权限树菜单已载入（%d 项）' % len(labels))
    rows = appendix_rows(md)
    ck(len(rows) >= 16, '附录映射行 >= 16（实际 %d）' % len(rows))
    mapped = 0
    for r in rows:
        path = r[-1]
        if path in NOT_MENU:
            continue
        for token in re.split(r'[/、]', path):
            token = token.strip()
            if not token or token in NOT_MENU:
                continue
            ck(token in labels, '附录菜单路径真实存在：%s' % token)
            mapped += 1
    ck(mapped >= 30, '附录已映射 %d 个真实菜单节点' % mapped)

    rp = read(ROLES_PAGE)
    for r in ROLES:
        ck("name: '%s'" % r in rp, '角色与原型内置角色一致：%s' % r)

    # ---------- C. 不编造 ----------
    ck('建议' in md, '时限标注为建议值')
    ck('第三章' in md and '建议时限' in md, '运维侧时限列为建议时限')
    for bad in ('提升了', '效率提高', '日活', '单据量达', '共处理'):
        ck(bad not in md, '无编造类表述：%s' % bad)

    # ---------- 渲染检查 ----------
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={'width': 1280, 'height': 1000})
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto('file://' + HTML, wait_until='load')
            pg.wait_for_timeout(250)
            r = pg.evaluate("""() => {
              let ov = 0;
              document.querySelectorAll('table').forEach(t => {
                if (t.scrollWidth > t.clientWidth + 4) ov++;
              });
              return {ov, tables: document.querySelectorAll('table').length,
                      h1: document.querySelectorAll('h1').length,
                      nav: document.querySelectorAll('nav').length,
                      sw: document.documentElement.scrollWidth,
                      cw: document.documentElement.clientWidth};
            }""")
            ck(not errs, '渲染无 JS 错误：%s' % errs)
            ck(r['ov'] == 0, '表格无横向溢出（%d 个溢出）' % r['ov'])
            ck(r['h1'] == 1, '渲染后 1 个一级标题')
            ck(r['nav'] == 0, '渲染后无导航侧栏')
            ck(r['sw'] <= r['cw'] + 1, '页面无横向滚动')

            # ---------- tab 结构 ----------
            t = pg.evaluate("""() => {
              const tabs=[...document.querySelectorAll('.tab')];
              const panels=[...document.querySelectorAll('.panel')];
              return {
                labels: tabs.map(b=>b.textContent.trim()),
                tabCount: tabs.length, panelCount: panels.length,
                visible: panels.filter(p=>p.offsetParent!==null).length,
                selected: tabs.filter(b=>b.getAttribute('aria-selected')==='true').length,
                roles: tabs.every(b=>b.getAttribute('role')==='tab'),
                panelsRole: panels.every(p=>p.getAttribute('role')==='tabpanel'),
                remRows: document.querySelectorAll('#tabpanel-1 table')[0].querySelectorAll('tbody tr').length,
                remFirst: [...(document.querySelectorAll('#tabpanel-1 tbody tr')[0]||{children:[]}).children]
                          .map(c=>c.textContent.trim()),
              };
            }""")
            ck(t['tabCount'] == 3, '共 3 个 tab', str(t['tabCount']))
            ck(t['panelCount'] == 3, '共 3 个面板', str(t['panelCount']))
            ck(t['labels'] == ['使用与运维标准', '整改清单', '审批责任人说明'],
               'tab 标签正确', str(t['labels']))
            ck(t['visible'] == 1, '初始只显示 1 个面板', str(t['visible']))
            ck(t['selected'] == 1, '初始选中 1 个 tab', str(t['selected']))
            ck(t['roles'] and t['panelsRole'], 'tab/tabpanel 无障碍角色齐备')
            # 点击第 2 个 tab → 面板切换
            pg.click('.tab >> nth=1')
            pg.wait_for_timeout(300)
            sw = pg.evaluate("""() => {
              const panels=[...document.querySelectorAll('.panel')];
              const tabs=[...document.querySelectorAll('.tab')];
              return {visible: panels.filter(p=>p.offsetParent!==null).map(p=>p.id),
                      on: tabs.find(b=>b.classList.contains('on')).textContent.trim(),
                      remRows: document.querySelectorAll('#tabpanel-1 table')[0].querySelectorAll('tbody tr').length};
            }""")
            ck(sw['visible'] == ['tabpanel-1'], '切到第 2 个 tab 后仅显示整改清单面板', str(sw['visible']))
            ck(sw['on'] == '整改清单', '第 2 个 tab 呈选中态', str(sw['on']))
            ck(sw['remRows'] == 9, '整改事项 9 行', str(sw['remRows']))

            # 整改清单 9 项与源 md 逐条一致
            src_md = open(os.path.join(ROOT, 'docs-usage-standard', 'remediation-list.md'),
                          encoding='utf-8').read()
            items = []
            for ln in src_md.split('\n'):
                ln = ln.strip()
                if not ln.startswith('|'):
                    continue
                cs = [c.strip() for c in re.split(r'(?<!\\)\|', ln.strip().strip('|'))]
                if len(cs) == 3 and cs[0] not in ('#',) and not set(cs[0]) <= set('-: '):
                    items.append(cs)
            ck(len(items) == 9, '源 md 整改事项 9 条', str(len(items)))
            got = pg.evaluate("""() => {
              return [...document.querySelectorAll('#tabpanel-1 table')[0].querySelectorAll('tbody tr')]
                .map(tr=>[...tr.children].map(td=>td.textContent.trim()));
            }""")
            ck(got == items, '整改清单 9 条与源 md 逐条一致', str([(a, b) for a, b in zip(items, got) if a != b][:2]))
            # ---------- 第三个 tab：审批责任人说明 ----------
            pg.click('.tab >> nth=2')
            pg.wait_for_timeout(300)
            t3 = pg.evaluate("""() => {
              const P = document.querySelector('#tabpanel-2');
              if (!P) return null;
              return {
                vis: [...document.querySelectorAll('.panel')].filter(p=>p.offsetParent!==null).map(p=>p.id),
                on: [...document.querySelectorAll('.tab')].find(b=>b.classList.contains('on')).textContent.trim(),
                flows: P.querySelectorAll('.af').length,
                nodes: P.querySelectorAll('.chain > .nd').length,
                multi: P.querySelectorAll('.nd.multi').length,
                cond: P.querySelectorAll('.nd.cond').length,
                apRows: P.querySelectorAll('.ap-tb tbody tr').length,
                dfRows: P.querySelectorAll('.df-tb tbody tr').length,
                dfCols: P.querySelectorAll('.df-tb thead th').length,
                mdRows: P.querySelectorAll('.md-tb tbody tr').length,
                mdCols: P.querySelectorAll('.md-tb thead th').length,
                notify: P.querySelectorAll('.tg.notify').length,
                flowNames: [...P.querySelectorAll('.af-t')].map(e=>e.textContent.trim()),
              };
            }""")
            ck(t3 is not None, '第三个 tab 面板存在')
            if t3:
                ck(t3['vis'] == ['tabpanel-2'], '切到第 3 个 tab 后仅显示审批责任人说明面板', str(t3['vis']))
                ck(t3['on'] == '审批责任人说明', '第 3 个 tab 呈选中态', str(t3['on']))
                ck(t3['flows'] == 15, '审批流程图 15 项', str(t3['flows']))
                ck(t3['dfRows'] == 15, '流程说明与编排核对 15 行', str(t3['dfRows']))
                ck(t3['dfCols'] == 3, '核对表 3 列（流程名称/实际编排/核对结论）', str(t3['dfCols']))
                ck(t3['apRows'] == 13, '审批人与知会人对照 13 行', str(t3['apRows']))
                ck(t3['notify'] == 10, '审批通知知会 10 处', str(t3['notify']))
                # 与源数据逐条一致（源文件 = 与生产环境逐字等价的规范化串）
                sys.path.insert(0, os.path.join(ROOT, 'scripts'))
                from build_approval_flows import parse as _parse
                _d = _parse(os.path.join(ROOT, 'docs-usage-standard', 'approval-flows.txt'))
                _expect = [f['name'] + ('' if f['status'] == 'ENABLED' else '已停用') for f in _d]
                ck(t3['flowNames'] == _expect,
                   '流程名称与源数据一致（含停用标记）', str(t3['flowNames']))
                ck(t3['nodes'] == sum(len(f['nodes']) for f in _d),
                   '节点总数与源数据一致（%d）' % sum(len(f['nodes']) for f in _d), str(t3['nodes']))
                ck(t3['notify'] == sum(1 for f in _d for n in f['nodes'] if n['notify']),
                   '审批通知知会数与源数据一致')
                ck(t3['apRows'] == len({a for f in _d for n in f['nodes']
                                       for a in n['approvers'] + n['notify']}),
                   '审批人与知会人人数与源数据一致')
                ck(t3['dfRows'] == len(_d), '核对行数与源数据一致')
                ck(t3['mdRows'] == len({f['module'] for f in _d}),
                   '应用模块表行数与源数据一致')
                ck(t3['mdCols'] == 5, '应用模块表 5 列', str(t3['mdCols']))
                ck(t3['multi'] == sum(1 for f in _d for n in f['nodes'] if len(n['approvers']) > 1),
                   '会签节点数与源数据一致')
            ck(not errs, '审批责任人说明 tab 无 JS 错误：%s' % errs)
            ck(not errs, 'tab 切换后仍无 JS 错误：%s' % errs)
            b.close()
    except ImportError:
        print('⚠️ 缺 playwright，跳过渲染检查')

    print('检查 %d 项，失败 %d 项' % (checks, len(fails)))
    for f in fails:
        print('  ✗ %s' % f)
    if not fails:
        print('✅ 全部通过')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
