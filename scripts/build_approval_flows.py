#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""由审批流程节点数据生成「审批责任人说明」面板 HTML。

数据源：docs-usage-standard/approval-flows.json
  （取自生产环境 审批管理 / 审批流程配置：approval/template/page + detailById）

产出：docs-usage-standard/approval-flows.html —— 独立 HTML 片段（自带 <style>），
      由 scripts/export_standard.py 以 --tab-html 注入主文档。

用法:
    python3 scripts/build_approval_flows.py
"""
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'docs-usage-standard', 'approval-flows.json')
OUT = os.path.join(ROOT, 'docs-usage-standard', 'approval-flows.html')

CH_LABEL = {'INBOX': '站内信', 'SMS': '短信'}
STATUS_LABEL = {'ENABLED': '启用', 'DISABLED': '已停用', 'DRAFT': '草稿'}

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


def build_flow(f):
    appr = []
    for n in sorted(f['nodes'], key=lambda x: x['seq']):
        tags = []
        names = n.get('approvers') or []
        if names:
            tags.append('<span class="tg who">%s</span>' % esc('、'.join(names)))
            if len(names) > 1:
                tags.append('<span class="tg sign">会签 %d 人</span>' % len(names))
        if n.get('remind'):
            tags.append('<span class="tg rem">满 %d 小时提醒</span>' % n['remind'])
        ch = channel_text(n.get('ch'))
        if ch:
            tags.append('<span class="tg ch">%s</span>' % esc(ch))
        if n.get('cond'):
            tags.append('<span class="tg cond">条件：%s</span>' % esc(n['cond']))
        if n.get('notify'):
            tags.append('<span class="tg notify">审批通知知会：%s</span>'
                        % esc('、'.join(n['notify'])))
        cls = 'nd'
        if n.get('type') == 1:
            cls += ' start'
        elif n.get('type') == 3:
            cls += ' end'
        if len(names) > 1:
            cls += ' multi'
        if n.get('cond'):
            cls += ' cond'
        if n.get('notify'):
            cls += ' hasnotify'
        ix = '起' if n.get('type') == 1 else ('结' if n.get('type') == 3 else str(n['seq'] - 1))
        meta = ('<div class="mt">%s</div>' % ''.join(tags)) if tags else ''
        desc = ('<div class="nd-desc">%s</div>' % esc(n['desc'])) if n.get('desc') else ''
        appr.append(
            '<li class="%s"><span class="ix">%s</span>'
            '<div class="bd"><div class="nm">%s</div>%s%s</div></li>'
            % (cls, esc(ix), esc(n['name']), desc, meta))

    st = f.get('status', 'ENABLED')
    st_html = ('<span class="st st-%s">%s</span>' % (st.lower(), STATUS_LABEL.get(st, st))
               if st != 'ENABLED' else '')
    head = ('<div class="af-hd"><div class="af-t">%s%s</div>'
            '<div class="af-m">应用模块：%s · %d 个节点</div></div>'
            % (esc(f['name']), st_html, esc(f['module']), f['nodeCount']))
    return ('<section class="af">%s<ol class="chain">%s</ol></section>'
            % (head, ''.join(appr)))


def approver_table(flows):
    """人员 × 角色（审批 / 知会）× 承担的节点 × 参与的流程"""
    info = {}
    for f in flows:
        for n in f['nodes']:
            for a in (n.get('approvers') or []):
                d = info.setdefault(a, {'role': '审批', 'nodes': {}, 'flows': []})
                d['nodes'].setdefault(n['name'], set()).add(f['name'])
                if f['name'] not in d['flows']:
                    d['flows'].append(f['name'])
            for a in (n.get('notify') or []):
                d = info.setdefault(a, {'role': '审批通知知会', 'nodes': {}, 'flows': []})
                d['nodes'].setdefault('办结前审批通知（%s）' % n['name'], set()).add(f['name'])
                if f['name'] not in d['flows']:
                    d['flows'].append(f['name'])
    rows = []
    for a in sorted(info, key=lambda x: (-len(info[x]['flows']), x)):
        d = info[a]
        nodes = ' / '.join(sorted(d['nodes']))
        flows = '、'.join(d['flows'])
        rows.append('<tr><td class="ap-name">%s</td><td class="ap-role">%s</td><td>%s</td>'
                    '<td class="num">%d</td><td>%s</td></tr>'
                    % (esc(a), esc(d['role']), esc(nodes), len(d['flows']), esc(flows)))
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
    rows = []
    for f in flows:
        desc = f.get('desc') or ''
        nodes = [n for n in sorted(f['nodes'], key=lambda x: x['seq']) if n.get('type', 2) == 2]
        actual_roles = [role_of(n['name']) or n['name'] for n in nodes]
        notes = []
        m = re.search(r'(\d+)\s*级', desc)
        if m and int(m.group(1)) != len(nodes):
            notes.append('系统说明写「%d 级」，实际编排为 %d 级'
                         % (int(m.group(1)), len(nodes)))
        listed = parse_role_chain(desc)
        if listed:
            act = set(norm_role(x) for x in actual_roles)
            miss = [x for x in listed if x not in act]
            extra = [x for x in actual_roles if norm_role(x) not in listed]
            if miss:
                notes.append('系统说明含「%s」，编排中无该节点' % '、'.join(miss))
            if extra:
                notes.append('编排含「%s」，系统说明未列' % '、'.join(extra))
        # 补办结前的「审批通知」检查
        last = nodes[-1] if nodes else None
        if nodes and not (last or {}).get('notify'):
            notes.append('末位审批节点未配置「审批通知」（办结前不向知会人推送结果通知）')
        if f['name'] == '补充协议审批':
            notes.append('仅 1 级审批，与采购 / 销售订单合同所走的合同类审批链不一致，'
                         '应按合同类流程统一')
        if f.get('status') != 'ENABLED':
            notes.append('该流程当前为%s，不在运行' % STATUS_LABEL.get(f['status'], f['status']))
        concl = '与系统内说明一致' if not notes else '与系统内说明不一致：' + '；'.join(notes)
        rows.append('<tr><td>%s</td><td>%s</td><td class="df">%s</td></tr>'
                    % (esc(f['name']), ' → '.join(actual_roles), esc(concl)))
    return ('<table class="df-tb"><thead><tr><th style="width:16%%">流程名称</th>'
            '<th style="width:30%%">实际编排</th><th>核对结论</th></tr></thead>'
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
.ap-tb,.df-tb{border-collapse:collapse;width:100%;font-size:13px;margin:10px 0 4px;display:table}
.ap-tb th,.df-tb th{background:#f3f4f6;font-weight:600;text-align:left;border:1px solid var(--bd);padding:8px 11px;white-space:nowrap}
.ap-tb td,.df-tb td{border:1px solid var(--bd);padding:8px 11px;vertical-align:top}
.ap-tb tbody tr:nth-child(even) td,.df-tb tbody tr:nth-child(even) td{background:#fcfcfd}
.ap-tb td.num{text-align:center}
.ap-name{font-weight:600}
.ap-role{color:#0f766e}
.df{color:#b45309}
h2{margin-top:30px}
"""


def main():
    d = json.load(open(SRC, encoding='utf-8'))
    flows = d['flows']

    blocks = [
        '<style>%s</style>' % CSS,
        '<h2 id="一说明">一、说明</h2>',
        '<ul>',
        '<li><strong>数据来源</strong>：%s，读取时间 %s。</li>' % (esc(d['source']), esc(d['fetchedAt'])),
        '<li><strong>覆盖范围</strong>：共 %d 项审批流程（启用 %d 项、停用 %d 项）；节点顺序取自系统编排顺序。</li>'
        % (len(flows), sum(1 for f in flows if f['status'] == 'ENABLED'),
           sum(1 for f in flows if f['status'] != 'ENABLED')),
        '<li><strong>节点类型</strong>：提交申请 → 审批节点 → 办结，审批节点为串行推进。</li>',
        '<li><strong>会签节点</strong>：同一节点下配置多名审批人的，在系统中显示为「会签 N 人」，需全部通过方可流转。</li>',
        '<li><strong>审批方式</strong>：串审（单人依次审批）/ 并审（并行会签）。</li>',
        '<li><strong>提醒时限</strong>：节点配置的未处理提醒时长；渠道为站内信 / 短信。</li>',
        '<li><strong>进入条件</strong>：配置了条件的节点，条件不满足时该节点不进入（如付款 / 退款的董事长审批以金额 ≥ 20000 为条件）。</li>',
        '<li><strong>审批通知</strong>：节点审批结束（通过 / 驳回）后，向所选知会人推送通知，<strong>发生在「办结」之前</strong>；'
        '渠道为站内信（必选）/ 短信（可选）。图中标「审批通知知会」的即此环节。</li>',
        '<li>各流程当前在途 / 累计实例数与平均处理时长，以系统「审批管理 / 审批流程监控」实时数据为准，本说明不列举运行统计。</li>',
        '</ul>',
        '<h2 id="二审批流程图">二、审批流程图</h2>',
    ]
    for f in flows:
        blocks.append(build_flow(f))
    blocks.append('<h2 id="三审批人对照">三、审批人与知会人对照</h2>')
    blocks.append(approver_table(flows))
    blocks.append('<h2 id="四流程说明与编排核对">四、流程说明与编排核对</h2>')
    blocks.append('<p>下表把系统内填写的「流程说明」与「流程设计」的实际编排逐项对照，'
                  '只给出核对结论。两者不一致时，以编排为准（系统实际执行的是编排）。</p>')
    blocks.append(diff_table(flows))

    out = '\n'.join(blocks)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(out)
    print('✅ 输出：%s（%.1f KB，%d 项流程）' % (OUT, os.path.getsize(OUT) / 1024, len(flows)))


if __name__ == '__main__':
    main()
