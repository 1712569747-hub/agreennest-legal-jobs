#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 /api/search 补抓「大厂」板块的法律岗（该板块不在 /data/idx/jobs.json 内）。"""
import json, re, os, time, random, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, 'raw')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
HDRS = {'User-Agent': UA, 'Accept': 'application/json',
        'Sec-Fetch-Site': 'same-origin', 'Sec-Fetch-Mode': 'cors', 'Sec-Fetch-Dest': 'empty'}

KWS = ['法务', '法律', '合规', '知识产权', '律师', '仲裁', '合同法务']

def get(url):
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers=HDRS)
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception:
            time.sleep(2 * (i + 1))
    return None

def page(kw, p):
    time.sleep(random.uniform(0.1, 0.25))
    q = urllib.parse.urlencode({'q': kw, 'tab': 'job', 'page': p})
    return get('https://agreennest.com/api/search?' + q)

def main():
    items = {}
    for kw in KWS:
        first = page(kw, 1)
        if not first:
            print(kw, 'fail'); continue
        total = first.get('total') or 0
        pages = (total + 19) // 20
        print(f'{kw}: total={total} pages={pages}', flush=True)
        batch = [first]
        with ThreadPoolExecutor(max_workers=2) as ex:
            for d in ex.map(lambda p: page(kw, p), range(2, pages + 1)):
                if d: batch.append(d)
        n = 0
        for d in batch:
            for it in d.get('items', []):
                u = it['u']
                if u.startswith('/dachang/'):
                    items[u] = it; n += 1
        print(f'  {kw}: 大厂条目 {n}', flush=True)

    json.dump(list(items.values()), open(os.path.join(RAW, 'dac_items.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)
    print('大厂候选去重后:', len(items))

if __name__ == '__main__':
    main()
