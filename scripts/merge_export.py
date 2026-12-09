#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合并四层法律岗数据 + 详情字段，输出 CSV 与多 Sheet Excel。"""
import csv, json, os, re, datetime
from collections import Counter, OrderedDict

BASE = os.path.dirname(os.path.abspath(__file__))
RAW, OUT = os.path.join(BASE, 'raw'), os.path.join(BASE, 'out')
TODAY = datetime.date(2026, 12, 9)

COLS = ['层级', '分类', '岗位名称', '用人单位', '招考类型', '省', '市/区',
        '学历要求', '专业要求', '年龄要求', '工作年限', '招聘人数', '招聘对象',
        '岗位类别', '报名截止', '招聘状态', '其他条件/岗位职责',
        '咨询电话', '信息来源', '收录日期', '详情链接', '详情已抓取']

ILLEGAL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')

def sane(v):
    return ILLEGAL.sub('', v or '')

def tidy(v, strip_suffix=True):
    v = (v or '').strip()
    v = re.sub(r'\s*我的专业能报吗\s*→?\s*$', '', v)
    if strip_suffix:
        v = re.sub(r'\s*已截止\s*$', '', v)
    v = re.sub(r'[ \t]{2,}', ' ', v)
    return v.strip()

def status_of(deadline):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', deadline or '')
    if not m:
        return '以公告为准'
    try:
        d = datetime.date(*map(int, m.groups()))
    except Exception:
        return '以公告为准'
    return '报名中' if d >= TODAY else '已截止'

def jl(path):
    if not os.path.exists(path):
        return []
    out = []
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out

def main_rows():
    det = {r['url']: r['fields'] for r in jl(os.path.join(RAW, 'details.jsonl'))
           if r.get('code') == 200 and r.get('fields')}
    rows = list(csv.DictReader(open(os.path.join(OUT, '法律相关岗位_全量.csv'), encoding='utf-8-sig')))
    out = []
    for r in rows:
        f = det.get(r['详情链接'], {})
        dd = tidy(f.get('报名截止') or r.get('报名截止'))
        rec = OrderedDict((c, '') for c in COLS)
        rec.update(r)
        rec['专业要求'] = tidy(f.get('专业要求'))
        rec['年龄要求'] = tidy(f.get('年龄要求'))
        rec['招聘人数'] = tidy(f.get('招聘人数'), False)
        rec['岗位类别'] = tidy(f.get('岗位类别'))
        rec['其他条件/岗位职责'] = tidy(f.get('其他条件'), False)
        rec['报名截止'] = dd
        rec['招聘状态'] = status_of(dd)
        rec['咨询电话'] = tidy(f.get('咨询电话'))
        rec['信息来源'] = tidy(f.get('来源'))
        rec['详情已抓取'] = '是' if f else '否'
        out.append(rec)
    return out

def dac_rows():
    recs = jl(os.path.join(RAW, 'dac_details.jsonl'))
    out = []
    for rc in recs:
        it = rc.get('item') or {}
        f = rc.get('fields') or {}
        title = it.get('t', '')
        cat = '核心法务' if re.search(r'法务|法律|律师', title) else \
              ('知识产权' if re.search(r'知识产权|专利|商标|版权', title) else
               ('合规风控' if re.search(r'合规|风控|内控', title) else
                ('争议解决' if re.search(r'诉讼|仲裁', title) else '合同管理')))
        city = tidy(f.get('工作城市') or f.get('工作地区'))
        city = re.sub(r'（.*?）', '', city).strip()
        duties = '\n'.join(x for x in [tidy(f.get('岗位职责'), False),
                                        tidy(f.get('任职要求'), False)] if x)
        rec = OrderedDict((c, '') for c in COLS)
        rec.update({
            '层级': 'D-大厂法务岗', '分类': cat, '岗位名称': title,
            '用人单位': it.get('o', ''), '招考类型': '大厂',
            '省': it.get('p', ''), '市/区': city,
            '工作年限': tidy(f.get('工作年限')), '岗位类别': tidy(f.get('职能方向')),
            '招聘对象': tidy(f.get('招聘类型')), '招聘状态': '以官网为准',
            '其他条件/岗位职责': duties,
            '信息来源': tidy(f.get('信息来源')),
            '收录日期': tidy(f.get('收录时间')),
            '详情链接': rc.get('url', ''), '详情已抓取': '是' if f else '否',
        })
        out.append(rec)
    return out

def main():
    rows = main_rows() + dac_rows()
    order = ['A-法律专业岗', 'B-司法系统岗', 'C-纪检监察岗', 'D-大厂法务岗']
    cat_order = ['核心法务', '知识产权', '合规风控', '合同管理', '争议解决', '法制审核', '司法系统', '纪检监察']
    rows.sort(key=lambda r: (order.index(r['层级']) if r['层级'] in order else 9,
                             cat_order.index(r['分类']) if r['分类'] in cat_order else 9,
                             r['省'], r['岗位名称']))
    csv_path = os.path.join(OUT, '法律相关岗位_导出.csv')
    with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction='ignore')
        w.writeheader()
        w.writerows([{k: sane(v) for k, v in r.items()} for r in rows])

    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook(); ws0 = wb.active; ws0.title = '说明'
    info = [
        ('法律相关岗位数据导出', ''),
        ('数据来源', 'https://agreennest.com/（青巢招考）公开页面'),
        ('导出时间', datetime.datetime.now().strftime('%Y-%m-%d %H:%M')),
        ('岗位总数', str(len(rows))),
        ('', ''),
        ('分层口径', ''),
        ('A 法律专业岗', '法务/法律事务/合规风控/知识产权/合同管理/争议解决/法制审核'),
        ('B 司法系统岗', '法官助理、检察官助理、书记员、司法警察、司法行政/协理'),
        ('C 纪检监察岗', '纪检监察、巡察、廉政'),
        ('D 大厂法务岗', '大厂板块（独立数据集，不在主站岗位索引内）的法务/合规/知识产权岗'),
        ('', ''),
        ('已剔除', '道德与法治教师、一级行政执法员（市场监管/税务/城管）、公安警务辅助岗'),
        ('字段说明', '专业要求/年龄要求/招聘人数/岗位职责 取自岗位详情页；空缺表示源站标注「见公告原文」'),
        ('招聘状态', '按报名截止日与导出日（2026-12-09）比较自动判定；大厂岗无截止日，标「以官网为准」'),
        ('', ''),
        ('统计', ''),
        ('按层级', '；'.join(f'{k} {v}' for k, v in Counter(r['层级'] for r in rows).most_common())),
        ('按类型', '；'.join(f'{k} {v}' for k, v in Counter(r['招考类型'] for r in rows).most_common())),
        ('按状态', '；'.join(f'{k} {v}' for k, v in Counter(r['招聘状态'] for r in rows).most_common())),
        ('按省市', '；'.join(f'{k} {v}' for k, v in Counter(r['省'] for r in rows).most_common(8))),
    ]
    for i, (a, b) in enumerate(info, 1):
        ca = ws0.cell(i, 1, a); ca.font = Font(bold=not b, size=12 if i == 1 else 10)
        cb = ws0.cell(i, 2, b); cb.alignment = Alignment(wrap_text=True, vertical='top')
    ws0.column_dimensions['A'].width = 16
    ws0.column_dimensions['B'].width = 100

    widths = {'层级': 14, '分类': 10, '岗位名称': 30, '用人单位': 32, '招考类型': 10,
              '省': 8, '市/区': 10, '学历要求': 14, '专业要求': 22, '年龄要求': 14,
              '工作年限': 10, '招聘人数': 8, '招聘对象': 12, '岗位类别': 10,
              '报名截止': 12, '招聘状态': 9, '其他条件/岗位职责': 60, '咨询电话': 18,
              '信息来源': 16, '收录日期': 11, '详情链接': 40, '详情已抓取': 9}

    def sheet(name, data):
        ws = wb.create_sheet(name)
        ws.append(COLS)
        for c in range(1, len(COLS) + 1):
            cell = ws.cell(1, c)
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='0E9F8E')
            cell.alignment = Alignment(horizontal='center', vertical='center')
        for r in data:
            ws.append([sane(r.get(c, '')) for c in COLS])
        for i, c in enumerate(COLS, 1):
            ws.column_dimensions[get_column_letter(i)].width = widths.get(c, 12)
        ws.freeze_panes = 'C2'
        ws.auto_filter.ref = f'A1:{get_column_letter(len(COLS))}{len(data)+1}'
        for row in ws.iter_rows(min_row=2):
            for c in ('其他条件/岗位职责', '岗位名称', '用人单位'):
                row[COLS.index(c)].alignment = Alignment(wrap_text=True, vertical='top')

    sheet('全部法律岗', rows)
    for t in order:
        sub = [r for r in rows if r['层级'] == t]
        if sub:
            sheet(t, sub)
    sheet('报名中', [r for r in rows if r['招聘状态'] == '报名中'])

    xlsx = os.path.join(OUT, '法律相关岗位_导出.xlsx')
    wb.save(xlsx)
    print('CSV  ->', csv_path)
    print('XLSX ->', xlsx)
    print('总数:', len(rows), '| 详情命中:', sum(1 for r in rows if r['详情已抓取'] == '是'))
    print('层级:', Counter(r['层级'] for r in rows).most_common())
    print('状态:', Counter(r['招聘状态'] for r in rows).most_common())

if __name__ == '__main__':
    main()
