# -*- coding: utf-8 -*-
"""把 build_pack 產出的 Word 轉成 PDF（檔案平行處理），核對頁數，並拼成預覽圖給人看。
用法：python check.py 輸出資料夾 預覽資料夾"""
import json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import pymupdf
from PIL import Image
sys.stdout.reconfigure(encoding='utf-8')
src, dst = map(os.path.abspath, sys.argv[1:3]); os.makedirs(dst, exist_ok=True); ps = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'topdf.ps1')
jobs = json.load(open(os.path.join(src, '_pages.json'), encoding='utf-8')); bad = 0
def conv(k):
    lst = os.path.join(dst, '_list%d.txt' % k[0])
    with open(lst, 'w', encoding='utf-8') as g: g.write('\n'.join(os.path.join(src, j['file']) + '\t' + os.path.join(dst, j['file'][:-5] + '.pdf') for j in k[1]))
    try: subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ps, '-list', lst], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    except subprocess.TimeoutExpired: print('✗ Word 轉檔逾時')
    os.remove(lst)
for j in jobs:
    f = os.path.join(dst, j['file'][:-5] + '.pdf')
    if os.path.exists(f): os.remove(f)
with ThreadPoolExecutor(2) as ex: list(ex.map(conv, [(n, k) for n, k in enumerate((jobs[::2], jobs[1::2])) if k]))
for j in jobs:
    f = os.path.join(dst, j['file'][:-5] + '.pdf')
    if not os.path.exists(f): print('✗ 轉檔失敗', j['file']); bad = 1; continue
    im = []
    for p in pymupdf.open(f): x = p.get_pixmap(dpi=75); im.append(Image.frombytes('RGB', (x.width, x.height), x.samples))
    ok = len(im) == j['pages']; bad |= not ok; print('✓' if ok else '✗', j['file'], '%d 頁' % len(im), '' if ok else '（應為 %d 頁，有內容被擠到下一頁）' % j['pages'])
    c = min(3, len(im)); W, H = im[0].size; s = Image.new('RGB', (W*c + 8*(c-1), (H+8)*-(-len(im)//c)), 'gray')
    for i, x in enumerate(im): s.paste(x, ((i % c)*(W+8), (i//c)*(H+8)))
    s.save(f[:-4] + '.png')
sys.exit(bad)
