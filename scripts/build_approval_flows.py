#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""由审批流程节点数据生成「审批责任人说明」面板 HTML。

数据源：docs-usage-standard/approval-flows.txt
  每行 = 一个流程模板的规范化串（与生产环境 approval/template/detailById 逐字等价）：
  流程名称|应用模块|状态|节点数|流程说明|节点链
  节点链 = seq~名称~类型~审批人~提醒时限~渠道~条件~节点说明~审批通知知会人id;...

产出：docs-usage-standard/approval-flows.html —— 独立 HTML 片段（自带 <style>），
      由 scripts/export_standard.py 以 --tab-html 注入主文档。

用法:
    python3 scripts/build_approval_flows.py
"""
import html
import io
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'docs-usage-standard', 'approval-flows.txt')
OUT = os.path.join(ROOT, 'docs-usage-standard', 'approval-flows.html')

CH_LABEL = {'INBOX': '站内信', 'SMS': '短信'}
STATUS_LABEL = {'ENABLED': '启用', 'DISABLED': '已停用', 'DRAFT': '草稿'}

# 审批通知知会人 id → 姓名（取自编排页「审批节点属性 → 审批通知」弹窗）
NOTIFY_NAMES = {
    '6e6b08275b740b7ed2ec0abb448f5168': '张影',
    '8119a78717bbe9abf096e80b28df2873': '王雨桐',
    '0d5197c9347dfb501953200e625d7c74': '王颖',
}

# 各应用模块的职责说明（按系统内该模块实际承载的业务与流程整理）
MODULE_DESC = {
    '项目准入': '项目立项申请的合规审查与分级审批',
    '客户准入': '企业 / 客户档案的准入核验与审批',
    '框架合同': '框架采购 / 销售合同的签订审批',
    '单批次合同': '单批次销售合同的签订审批',
    '补充协议': '补充协议的签订审批',
    '放货管理': '仓储放货指令的审批',
    '货转管理': '货权转移单的审批',
    '付款管理': '付款申请的审批',
    '退款管理': '退款申请的审批',
    '回款管理': '回款登记与认领；已认领金额 / 可认领余额分开核算，认领需经审批以防重复认领',
    '追保函管理': '线下追保函的审批',
    '采购结算': '采购结算单的审批',
    '销售结算': '销售结算单的审批',
}

# 「流程说明」里的角色措辞与「流程设计」里的节点名常有同义不同写，这里做归一
ROLE_ALIAS = [
    ('财务分管', '财务分管副总'),
    ('金融部门', '金融部'),
    ('财务部', '财务'),
    ('风控部', '风控'),
    ('分管', '分管副总'),
]


def esc(s):
    return html.escape(str(s), quote=False)


def role_of(node_name):
    """从节点名取角色：业务部审批→业务部；分管副总→分管副总；审批→（未标注）"""
    n = re.sub(r'审批$', '', node_name)
    return n if n and n != node_name else ''


def norm_role(s):
    s = (s or '').strip()
    for a, b in ROLE_ALIAS:
        if s == a:
            return b
    return s


def channel_text(ch):
    if not ch:
        return ''
    parts = [CH_LABEL.get(x.strip(), x.strip()) for x in ch.split(',') if x.strip()]
    return ' · '.join(parts)


def parse(path):
    flows = []
    for ln in io.open(path, encoding='utf-8').read().split('\n'):
        ln = ln.strip()
        if not ln:
            continue
        parts = ln.split('|')
        name, module, status, node_count, desc, chain = parts[0], parts[1], parts[2], int(parts[3]), parts[4], parts[5]
        nodes = []
        for seg in chain.split(';'):
            f = seg.split('~')
            nodes.append({
                'seq': int(f[0]), 'name': f[1], 'type': int(f[2]),
                'approvers': [x for x in f[3].split(',') if x],
                'remind': int(f[4]) if f[4] else None,
                'ch': f[5], 'cond': f[6], 'desc': f[7],
                'notify': [NOTIFY_NAMES[i] for i in f[8].split(',') if i in NOTIFY_NAMES],
            })
        flows.append({'name': name, 'module': module, 'status': status,
                      'nodeCount': node_count, 'desc': desc, 'nodes': nodes})
    return flows


def build_flow(f):
    appr = []
    for n in sorted(f['nodes'], key=lambda x: x['seq']):
        tags = []
        names = n['approvers']
        if names:
            tags.append('<span class="tg who">%s</span>' % esc('、'.join(names)))
            if len(names) > 1:
                tags.append('<span class="tg sign">会签 %d 人</span>' % len(names))
        if n['remind']:
            tags.append('<span class="tg rem">满 %d 小时提醒</span>' % n['remind'])
        ch = channel_text(n['ch'])
        if ch:
            tags.append('<span class="tg ch">%s</span>' % esc(ch))
        if n['cond']:
            tags.append('<span class="tg cond">条件：%s</span>' % esc(n['cond']))
        if n['notify']:
            tags.append('<span class="tg notify">审批通知知会：%s</span>' % esc('、'.join(n['notify'])))
        cls = 'nd'
        if n['type'] == 1:
            cls += ' start'
        elif n['type'] == 3:
            cls += ' end'
        if len(names) > 1:
            cls += ' multi'
        if n['cond']:
            cls += ' cond'
        if n['notify']:
            cls += ' hasnotify'
        ix = '起' if n['type'] == 1 else ('结' if n['type'] == 3 else str(n['seq'] - 1))
        meta = ('<div class="mt">%s</div>' % ''.join(tags)) if tags else ''
        desc = ('<div class="nd-desc">%s</div>' % esc(n['desc'])) if n['desc'] else ''
        appr.append('<li class="%s"><span class="ix">%s</span>'
                    '<div class="bd"><div class="nm">%s</div>%s%s</div></li>'
                    % (cls, esc(ix), esc(n['name']), desc, meta))

    st = f['status']
    st_html = ('<span class="st st-%s">%s</span>' % (st.lower(), STATUS_LABEL.get(st, st))
               if st != 'ENABLED' else '')
    head = ('<div class="af-hd"><div class="af-t">%s%s</div>'
            '<div class="af-m">应用模块：%s · %d 个节点</div></div>'
            % (esc(f['name']), st_html, esc(f['module']), f['nodeCount']))
    return ('<section class="af">%s<ol class="chain">%s</ol></section>' % (head, ''.join(appr)))


def approver_table(flows):
    """人员 × 角色（审批 / 知会）× 承担的节点 × 参与的流程"""
    info = {}
    for f in flows:
        for n in f['nodes']:
            for a in n['approvers']:
                d = info.setdefault(a, {'role': '审批', 'nodes': {}, 'flows': []})
                d['nodes'].setdefault(n['name'], set()).add(f['name'])
                if f['name'] not in d['flows']:
                    d['flows'].append(f['name'])
            for a in n['notify']:
                d = info.setdefault(a, {'role': '审批通知知会', 'nodes': {}, 'flows': []})
                d['nodes'].setdefault('办结前审批通知（%s）' % n['name'], set()).add(f['name'])
                if f['name'] not in d['flows']:
                    d['flows'].append(f['name'])
    rows = []
    for a in sorted(info, key=lambda x: (-len(info[x]['flows']), x)):
        d = info[a]
        rows.append('<tr><td class="ap-name">%s</td><td class="ap-role">%s</td><td>%s</td>'
                    '<td class="num">%d</td><td>%s</td></tr>'
                    % (esc(a), esc(d['role']), esc(' / '.join(sorted(d['nodes']))),
                       len(d['flows']), esc('、'.join(d['flows']))))
    return ('<table class="ap-tb"><thead><tr><th style="width:11%%">人员</th>'
            '<th style="width:13%%">角色</th><th style="width:24%%">承担的节点</th>'
            '<th style="width:8%%">流程数</th><th>参与的审批流程</th></tr></thead>'
            '<tbody>%s</tbody></table>' % ''.join(rows))


def parse_role_chain(desc):
    """从流程说明里解析「角色 → 角色 → ...」；不是角色链则返回 None。"""
    mo = re.search(r'[（(]([^）)]*)[）)]', desc or '')
    if not mo:
        return None
    inner = mo.group(1)
    if '→' not in inner:
        return None
    inner = re.sub(r'^\d+\s*级串行[：:]\s*', '', inner)
    inner = re.sub(r'^提交节点\s*\+\s*', '', inner)
    items = [x.strip() for x in inner.split('→') if x.strip()]
    items = [x for x in items if not x.startswith('提交')]
    return [norm_role(x) for x in items]


def diff_table(flows):
    """系统内「流程说明」与实际编排的核对（只输出核对结论一列）"""
    all_modules = {f['module'] for f in flows}
    rows = []
    for f in flows:
        desc = f['desc']
        nodes = [n for n in sorted(f['nodes'], key=lambda x: x['seq']) if n['type'] == 2]
        actual_roles = [role_of(n['name']) or n['name'] for n in nodes]
        notes = []
        if not desc.strip():
            notes.append('系统内未填写流程说明')
        else:
            mm = re.match(r'^\s*([^：:（(]+)[：:]', desc)
            # 只有当说明前缀本身就是另一个「应用模块」名时，才算沿用了别的模块文案
            if mm and mm.group(1).strip() in all_modules \
                    and mm.group(1).strip() != f['module']:
                notes.append('系统说明沿用了其他模块的文案（以「%s」开头），本流程归属模块为「%s」'
                             % (mm.group(1).strip(), f['module']))
            m = re.search(r'(\d+)\s*级', desc)
            if m and int(m.group(1)) != len(nodes):
                notes.append('系统说明写「%d 级」，实际编排为 %d 级' % (int(m.group(1)), len(nodes)))
            listed = parse_role_chain(desc)
            if listed:
                act = set(norm_role(x) for x in actual_roles)
                miss = [x for x in listed if x not in act]
                extra = [x for x in actual_roles if norm_role(x) not in listed]
                if miss:
                    notes.append('系统说明含「%s」，编排中无该节点' % '、'.join(miss))
                if extra:
                    notes.append('编排含「%s」，系统说明未列' % '、'.join(extra))
        for n in nodes:
            if ('部门' in n['name'] and '审批' not in n['name']) or '新审批节点' in n['name']:
                notes.append('节点名「%s」未标明具体岗位' % n['name'])
                break
        if nodes and not nodes[-1]['notify']:
            notes.append('末位审批节点未配置「审批通知」（办结前不向知会人推送结果通知）')
        if f['status'] != 'ENABLED':
            notes.append('该流程当前为%s，不在运行' % STATUS_LABEL.get(f['status'], f['status']))
        concl = '与系统内说明一致' if not notes else '与系统内说明不一致：' + '；'.join(notes)
        rows.append('<tr><td>%s</td><td>%s</td><td class="df">%s</td></tr>'
                    % (esc(f['name']), ' → '.join(actual_roles), esc(concl)))
    return ('<table class="df-tb"><thead><tr><th style="width:16%%">流程名称</th>'
            '<th style="width:30%%">实际编排</th><th>核对结论</th></tr></thead>'
            '<tbody>%s</tbody></table>' % ''.join(rows))


def module_table(flows):
    """应用模块 → 覆盖的审批流程 / 在用情况 / 模块说明"""
    mods = {}
    for f in flows:
        mods.setdefault(f['module'], []).append(f)
    rows = []
    for module in sorted(mods):
        fs = mods[module]
        live = [f['name'] for f in fs if f['status'] == 'ENABLED']
        off = [f['name'] for f in fs if f['status'] != 'ENABLED']
        lv = '、'.join(live) if live else '—'
        ov = '、'.join(off) if off else '—'
        steps = ' / '.join(
            '%s %d 级' % (f['name'].split('（')[0], len([n for n in f['nodes'] if n['type'] == 2]))
            for f in fs)
        rows.append('<tr><td class="ap-name">%s</td><td>%s</td><td>%s</td><td>%s</td>'
                    '<td>%s</td></tr>'
                    % (esc(module), esc(lv), esc(ov), esc(steps),
                       esc(MODULE_DESC.get(module, ''))))
    return ('<table class="md-tb"><thead><tr><th style="width:13%%">应用模块</th>'
            '<th style="width:30%%">在用流程</th><th style="width:18%%">停用 / 临时流程</th>'
            '<th style="width:17%%">审批环节</th><th>模块说明</th></tr></thead>'
            '<tbody>%s</tbody></table>' % ''.join(rows))


CSS = """
.af{background:#fff;border:1px solid var(--bd);border-radius:9px;padding:16px 18px 18px;margin:0 0 16px}
.af-hd{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;padding-bottom:10px;border-bottom:1px solid var(--bd);margin-bottom:14px}
.af-t{font-size:16px;font-weight:600;color:#111827}
.af-m{font-size:12px;color:var(--tx3)}
.st{font-size:11px;border-radius:9px;padding:1px 8px;line-height:1.6;margin-left:6px}
.st-disabled{background:#f1f5f9;color:#64748b}
.st-draft{background:#fef3c7;color:#b45309}
.chain{list-style:none;margin:0;padding:0 0 0 6px}
.chain .nd{position:relative;padding:0 0 14px 30px}
.chain .nd:last-child{padding-bottom:0}
.chain .nd::before{content:"";position:absolute;left:9px;top:16px;bottom:-2px;width:2px;background:#e5e7eb}
.chain .nd:last-child::before{display:none}
.chain .ix{position:absolute;left:0;top:0;width:20px;height:20px;border-radius:50%;
  background:#eff6ff;color:#1d4ed8;font-size:11px;font-weight:600;line-height:20px;text-align:center}
.chain .start .ix{background:#e0e7ff;color:#4338ca}
.chain .end .ix{background:#dcfce7;color:#15803d}
.chain .bd{background:#fbfcfe;border:1px solid var(--bd);border-radius:7px;padding:9px 12px}
.chain .nm{font-size:13.5px;font-weight:600;color:var(--tx)}
.chain .nd.multi .bd{border-left:3px solid #d97706}
.chain .nd.cond .bd{border-left:3px solid #dc2626}
.chain .nd.hasnotify .bd{border-left:3px solid #0f766e}
.chain .nd-desc{font-size:12px;color:var(--tx3);margin-top:3px}
.chain .mt{margin-top:6px;display:flex;flex-wrap:wrap;gap:5px 6px}
.tg{font-size:11.5px;border-radius:9px;padding:1px 8px;line-height:1.6;white-space:nowrap}
.tg.who{background:#eff6ff;color:#1d4ed8}
.tg.sign{background:#fef3c7;color:#b45309}
.tg.rem{background:#f1f5f9;color:#475569}
.tg.ch{background:#f5f3ff;color:#6d28d9}
.tg.cond{background:#fef2f2;color:#b91c1c}
.tg.notify{background:#ccfbf1;color:#0f766e}
.ap-tb,.df-tb,.md-tb{border-collapse:collapse;width:100%;font-size:13px;margin:10px 0 4px;display:table}
.ap-tb th,.df-tb th,.md-tb th{background:#f3f4f6;font-weight:600;text-align:left;border:1px solid var(--bd);padding:8px 11px;white-space:nowrap}
.ap-tb td,.df-tb td,.md-tb td{border:1px solid var(--bd);padding:8px 11px;vertical-align:top}
.ap-tb tbody tr:nth-child(even) td,.df-tb tbody tr:nth-child(even) td,.md-tb tbody tr:nth-child(even) td{background:#fcfcfd}
.ap-tb td.num{text-align:center}
.ap-name{font-weight:600}
.ap-role{color:#0f766e}
.df{color:#b45309}
h2{margin-top:30px}
"""


def main():
    flows = parse(SRC)
    live = sum(1 for f in flows if f['status'] == 'ENABLED')
    blocks = [
        '<style>%s</style>' % CSS,
        '<h2 id="一说明">一、说明</h2>',
        '<ul>',
        '<li><strong>数据来源</strong>：生产环境 · 审批管理 / 审批流程配置'
        '（approval/template/page + approval/template/detailById），读取时间 2026-12-03 14:2x。</li>',
        '<li><strong>覆盖范围</strong>：共 %d 项审批流程模板（在用 %d 项、停用 %d 项）；'
        '节点顺序取自系统编排顺序。</li>' % (len(flows), live, len(flows) - live),
        '<li><strong>节点类型</strong>：提交申请 → 审批节点 → 办结，审批节点为串行推进。</li>',
        '<li><strong>会签节点</strong>：同一节点下配置多名审批人的，在系统中显示为「会签 N 人」，需全部通过方可流转。</li>',
        '<li><strong>审批方式</strong>：串审（单人依次审批）/ 并审（并行会签）。</li>',
        '<li><strong>提醒时限</strong>：节点配置的未处理提醒时长；渠道为站内信 / 短信。未配置提醒的节点在图中不显示提醒标签。</li>',
        '<li><strong>进入条件</strong>：配置了条件的节点，条件不满足时该节点不进入'
        '（如付款 / 退款的董事长审批以金额 ≥ 20000 为条件）。</li>',
        '<li><strong>审批通知</strong>：节点审批结束（通过 / 驳回）后，向所选知会人推送通知，'
        '<strong>发生在「办结」之前</strong>；渠道为站内信（必选）/ 短信（可选）。'
        '图中标「审批通知知会」的即此环节。</li>',
        '<li>各流程当前在途 / 累计实例数与平均处理时长，以系统「审批管理 / 审批流程监控」实时数据为准，'
        '本说明不列举运行统计。</li>',
        '</ul>',
        '<h2 id="二应用模块与流程归属">二、应用模块与审批流程归属</h2>',
        '<p>下表按系统的应用模块归集：每个模块当前在用哪些审批流程、哪些已停用或为临时维护流程、'
        '以及该模块在系统内承担的业务。</p>',
        module_table(flows),
        '<h2 id="三审批流程图">三、审批流程图</h2>',
    ]
    for f in flows:
        blocks.append(build_flow(f))
    blocks.append('<h2 id="四审批人对照">四、审批人与知会人对照</h2>')
    blocks.append(approver_table(flows))
    blocks.append('<h2 id="五流程说明与编排核对">五、流程说明与编排核对</h2>')
    blocks.append('<p>下表把系统内填写的「流程说明」与「流程设计」的实际编排逐项对照，'
                  '只给出核对结论。两者不一致时，以编排为准（系统实际执行的是编排）。</p>')
    blocks.append(diff_table(flows))

    out = '\n'.join(blocks)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(out)
    print('✅ 输出：%s（%.1f KB，%d 项流程 / %d 个模块）'
          % (OUT, os.path.getsize(OUT) / 1024, len(flows),
             len({f['module'] for f in flows})))


if __name__ == '__main__':
    main()
