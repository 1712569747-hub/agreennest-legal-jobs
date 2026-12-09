#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 jobs.json 全量岗位索引中筛出「法律相关岗位」，分三层并导出 CSV。

分层口径：
  A 法律专业岗 —— 法务/法律事务/合规/风控/知识产权/合同/争议解决/法制审核
  B 司法系统岗 —— 法官助理、检察官助理、书记员、司法警察、司法行政/协理
  C 纪检监察岗 —— 纪检监察、巡察、廉政
剔除：道德与法治教师、行政执法类公务员（市场监管/税务/城管等「一级行政执法员」）、
      公安警务辅助岗 —— 这些标题含关键词但不是法律专业岗位。
"""
import json, re, csv, os
from collections import Counter, OrderedDict

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, 'raw')
OUT = os.path.join(BASE, 'out')
os.makedirs(OUT, exist_ok=True)

# (层级, 分类, 正则) —— 顺序即优先级
RULES = [
    ('A', '核心法务', r'法务|法律事务|法律顾问|总法律顾问|企业法律|法律合规|法规部|律师'),
    ('A', '知识产权', r'知识产权|专利|商标|版权'),
    ('A', '合规风控', r'合规|风控|内控|风险控制|风险管理'),
    ('A', '合同管理', r'合同'),
    ('A', '争议解决', r'诉讼|仲裁|复议|听证'),
    ('A', '法制审核', r'法制|法治'),
    ('B', '司法系统', r'法官|检察官|检察|书记员|司法|监狱|戒毒|仲裁员'),
    ('C', '纪检监察', r'纪检|监察|巡察|廉政'),
]

# 先排除的噪声标题
EXCLUDE = re.compile(
    r'道德与法治|法治教师|法学教师|教师|老师|教研|辅导员'      # 教师岗
    r'|行政执法|执法员|执法岗|执法队|综合执法|城管'            # 行政执法类公务员
    r'|警务|辅警|公安'                                        # 公安警务辅助
)

TIER_NAME = {'A': 'A-法律专业岗', 'B': 'B-司法系统岗', 'C': 'C-纪检监察岗'}
EMP = {'social': '社招', 'graduate': '校招', 'both': '应往届均可', 'unknown': '以公告为准'}

def classify(title):
    if EXCLUDE.search(title):
        return None, None
    for tier, name, pat in RULES:
        if re.search(pat, title):
            return tier, name
    return None, None

def main():
    jobs = json.load(open(os.path.join(RAW, 'jobs.json'), encoding='utf-8'))
    rows, seen = [], set()
    for j in jobs:
        t = (j.get('t') or '').strip()
        tier, cat = classify(t)
        if not cat:
            continue
        u = j.get('u') or ''
        key = u or (t, j.get('o'), j.get('p'), j.get('r'))
        if key in seen:
            continue
        seen.add(key)
        rows.append(OrderedDict([
            ('层级', TIER_NAME[tier]),
            ('分类', cat),
            ('岗位名称', t),
            ('用人单位', (j.get('o') or '').strip()),
            ('招考类型', j.get('ty') or ''),
            ('省', j.get('p') or ''),
            ('市/区', j.get('r') or ''),
            ('学历要求', j.get('ed') or ''),
            ('招聘对象', EMP.get(j.get('e') or '', '')),
            ('报名截止', j.get('d') or ''),
            ('收录日期', j.get('pd') or ''),
            ('详情链接', 'https://agreennest.com' + u if u.startswith('/') else u),
        ]))

    order = [r[1] for r in RULES]
    rows.sort(key=lambda r: (r['层级'], order.index(r['分类']), r['招考类型'], r['省'], r['岗位名称']))

    fields = list(rows[0].keys())
    csv_path = os.path.join(OUT, '法律相关岗位_全量.csv')
    with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader(); w.writerows(rows)

    print('总岗位索引:', len(jobs), '| 命中:', len(rows))
    print('按层级:', Counter(r['层级'] for r in rows).most_common())
    print('按分类:', Counter(r['分类'] for r in rows).most_common())
    print('按类型:', Counter(r['招考类型'] for r in rows).most_common())
    print('按省市 top:', Counter(r['省'] for r in rows).most_common(8))
    print('CSV ->', csv_path)

if __name__ == '__main__':
    main()
