#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补抓大厂板块法律岗详情（结构不同于 /zhaopin/ 详情页）。"""
import json, re, os, time, random, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, 'raw')
CKPT = os.path.join(RAW, 'dac_details.jsonl')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
HDRS = {'User-Agent': UA,
        'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9',
        'Sec-Fetch-Dest': 'document', 'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'same-origin', 'Upgrade-Insecure-Requests': '1'}

PAT = re.compile(r'法务|法律|合规|风控|内控|知识产权|专利|商标|合同|诉讼|仲裁|律师|法制|法治')
EX = re.compile(r'道德与法治|教师|老师|行政执法|执法员|警务|辅警')

def clean(s):
    s = re.sub(r'<[^>]+>', '\n', s or '')
    for a, b in [('&nbsp;', ' '), ('&amp;', '&'), ('&lt;', '<'), ('&gt;', '>'),
                 ('&quot;', '"'), ('&#39;', "'"), ('&ldquo;', '“'), ('&rdquo;', '”')]:
        s = s.replace(a, b)
    s = re.sub(r'[ \t\r\f\v]+', ' ', s)
    return re.sub(r'\n{2,}', '\n', s).strip()

def parse(html):
    out = {}
    m = re.search(r'<div class="statbar">(.*?)</div>\s*<h2', html, re.S)
    if m:
        for b, lab in re.findall(r'<b[^>]*>(.*?)</b>([^<]{0,8})', m.group(1), re.S):
            if lab.strip():
                out[lab.strip()] = clean(b).replace('\n', ' ')
    # 岗位职责 / 任职要求 段落
    for title in ['岗位职责', '任职要求']:
        m = re.search(r'<h2[^>]*>\s*' + title + r'\s*</h2>(.*?)(?=<h2|</article>)', html, re.S)
        if m:
            out[title] = clean(m.group(1))[:3000]
    for dl in re.findall(r'<dl class="kv">(.*?)</dl>', html, re.S):
        for dt, dd in re.findall(r'<dt>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>', dl, re.S):
            k, v = clean(dt).replace('\n', ''), clean(dd)
            if k and k not in out:
                out[k] = v.replace('\n', ' ')[:500]
    m = re.search(r'<p class="jobintro">(.*?)</p>', html, re.S)
    if m:
        out['岗位介绍'] = clean(m.group(1))
    return out

def fetch(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HDRS), timeout=25) as r:
                return r.status, r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(3 * 2 ** i + random.random()); continue
            return e.code, ''
        except Exception:
            time.sleep(1 + i)
    return 'fail', ''

def work(it):
    time.sleep(random.uniform(0.18, 0.40))
    url = 'https://agreennest.com' + it['u']
    code, html = fetch(url)
    rec = {'url': url, 'code': code, 'item': it}
    if code == 200 and html:
        rec['fields'] = parse(html)
    return rec

def main():
    items = [it for it in json.load(open(os.path.join(RAW, 'dac_items.json'), encoding='utf-8'))
             if PAT.search(it['t']) and not EX.search(it['t'])]
    done = set()
    if os.path.exists(CKPT):
        for line in open(CKPT, encoding='utf-8'):
            try:
                done.add(json.loads(line)['url'])
            except Exception:
                pass
    todo = [it for it in items if 'https://agreennest.com' + it['u'] not in done]
    print(f'大厂法律岗 {len(items)} 条，待抓 {len(todo)}', flush=True)
    ok = bad = 0
    t0 = time.time()
    with open(CKPT, 'a', encoding='utf-8') as f, ThreadPoolExecutor(max_workers=3) as ex:
        for n, rec in enumerate(ex.map(work, todo), 1):
            f.write(json.dumps(rec, ensure_ascii=False) + '\n'); f.flush()
            ok += rec['code'] == 200; bad += rec['code'] != 200
            if n % 200 == 0:
                print(f'  {n}/{len(todo)} ok={ok} bad={bad} {n/(time.time()-t0):.1f} req/s', flush=True)
    print(f'完成 ok={ok} bad={bad} 用时 {time.time()-t0:.0f}s', flush=True)

if __name__ == '__main__':
    main()
