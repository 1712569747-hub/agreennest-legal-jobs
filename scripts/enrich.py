#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为法律相关岗位补抓详情页字段（专业要求/年龄/招聘人数/岗位职责/报名截止/来源等）。

- 断点续抓：已抓过的写入 raw/details.jsonl，重跑自动跳过
- 限速：3 并发 + 每请求前随机 sleep，429 指数退避重试
"""
import csv, json, os, re, sys, time, random, hashlib
import urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'out')
RAW = os.path.join(BASE, 'raw')
CKPT = os.path.join(RAW, 'details.jsonl')

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
HDRS = {
    'User-Agent': UA,
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9',
    'Accept-Encoding': 'gzip, deflate',
    'Sec-Fetch-Dest': 'document',
    'Sec-Fetch-Mode': 'navigate',
    'Sec-Fetch-Site': 'same-origin',
    'Upgrade-Insecure-Requests': '1',
}

def fetch(url, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=HDRS)
            with urllib.request.urlopen(req, timeout=25) as r:
                data = r.read()
                if r.headers.get('Content-Encoding') == 'gzip':
                    import gzip; data = gzip.decompress(data)
                elif r.headers.get('Content-Encoding') == 'deflate':
                    import zlib; data = zlib.decompress(data)
                return r.status, data.decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            last = e.code
            if e.code == 429:
                time.sleep(3 * (2 ** i) + random.random())
                continue
            return e.code, ''
        except Exception as e:
            last = str(e)[:80]
            time.sleep(1 + i)
    return last, ''

def clean(s):
    s = re.sub(r'<[^>]+>', ' ', s or '')
    s = (s.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<')
          .replace('&gt;', '>').replace('&quot;', '"').replace('&#39;', "'"))
    return re.sub(r'[ \t\r\f\v]+', ' ', s).strip()

def parse(html):
    out = {}
    # 顶部 statbar：招聘人数 / 学历 / 工作地区 / 岗位类别
    m = re.search(r'<div class="statbar">(.*?)</div>\s*<h2', html, re.S)
    if m:
        for b, label in re.findall(r'<b[^>]*>(.*?)</b>([^<]{0,6})', m.group(1), re.S):
            lab = label.strip()
            if lab:
                out[lab] = clean(b)
    # 所有 <dl class="kv"> 里的 dt/dd 键值对
    for dl in re.findall(r'<dl class="kv">(.*?)</dl>', html, re.S):
        for dt, dd in re.findall(r'<dt>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>', dl, re.S):
            k, v = clean(dt), clean(dd)
            if k and k not in out:
                out[k] = v
    m = re.search(r'<p class="jobintro">(.*?)</p>', html, re.S)
    if m:
        out['岗位介绍'] = clean(m.group(1))
    return out

def load_done():
    done = {}
    if os.path.exists(CKPT):
        for line in open(CKPT, encoding='utf-8'):
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
                done[o['url']] = o
            except Exception:
                pass
    return done

def work(url):
    time.sleep(random.uniform(0.18, 0.40))
    code, html = fetch(url)
    rec = {'url': url, 'code': code}
    if code == 200 and html:
        rec['fields'] = parse(html)
    return rec

def main(limit=None):
    rows = list(csv.DictReader(open(os.path.join(OUT, '法律相关岗位_全量.csv'), encoding='utf-8-sig')))
    done = load_done()
    todo = [r['详情链接'] for r in rows if r['详情链接'] and r['详情链接'] not in done]
    if limit:
        todo = todo[:limit]
    print(f'共 {len(rows)} 条，已完成 {len(done)}，待抓 {len(todo)}', flush=True)
    ok = bad = 0
    t0 = time.time()
    with open(CKPT, 'a', encoding='utf-8') as f, ThreadPoolExecutor(max_workers=3) as ex:
        futs = {ex.submit(work, u): u for u in todo}
        for n, fu in enumerate(as_completed(futs), 1):
            rec = fu.result()
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
            f.flush()
            if rec['code'] == 200:
                ok += 1
            else:
                bad += 1
            if n % 100 == 0:
                el = time.time() - t0
                print(f'  {n}/{len(todo)} ok={ok} bad={bad} {n/el:.1f} req/s', flush=True)
    print(f'完成 ok={ok} bad={bad} 用时 {time.time()-t0:.0f}s', flush=True)

if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
