# -*- coding: utf-8 -*-
"""數學備課包：讀一份 lesson.json，產出課堂學習單、回家作業、課前小考與解答（Word）。
用法：python build_pack.py lesson.json --out 資料夾 [--only 課堂,作業,小考] [--no-teach] [--force]
每題、每一步先驗算，有一處不對就停，不出檔。格式見 references/lesson-format.md。"""
import argparse, json, os, re, sys
from fractions import Fraction as F
from math import gcd
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
from docx.enum.table import WD_TABLE_ALIGNMENT as TA, WD_ROW_HEIGHT_RULE as HR, WD_CELL_VERTICAL_ALIGNMENT as VA
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls
sys.stdout.reconfigure(encoding='utf-8')

FONT = '芫荽'  # Word 只認中文名稱，寫 Iansui 會變成新細明體
TEAL, RED, GRAY, LINE = '22577A', 'C62828', '64748B', '94A3B8'
CIR = '①②③④⑤⑥⑦⑧'
MARKS = (('填格', '●'), ('提示', '▲'), ('自己寫', '■'))
WARN = set()
L = {}      # 目前的 lesson
EQ = False  # True＝解方程式（兩欄對齊等號）；False＝算式（一行一個等號往下算）

# ───────── 驗算 ─────────
def py(s):
    s = re.sub(r'[\[\]\s]', '', s).replace('−', '-').replace('÷', '/').replace('×', '*')
    s = re.sub(r'<(.+?)\^(.+?)>', r'((\1)**(\2))', s)
    s = re.sub(r'\|([^|]+)\|', r'abs(\1)', s)
    s = re.sub(r'(\d+)\{(\d+)/(\d+)\}', r'(\1+\2/\3)', s)                 # 帶分數
    s = re.sub(r'\{([^{}/]*)/([^{}]*)\}', r'((\1)/(\2))', s)
    s = re.sub(r'(\d|x|\))(?=[x(])', r'\1*', s)
    s = s.replace('abs*(', 'abs(')
    return re.sub(r'\d+(\.\d+)?', lambda m: "F('%s')" % m[0], s)
def ev(s, x=0): return eval(py(s), {'F': F, 'abs': abs, 'x': F(x)})
def sol(eq):
    assert eq.count('=') == 1, '方程式一行只能有一個等號：' + eq
    l, r = eq.split('='); g = lambda x: ev(l, x) - ev(r, x)
    n, k = g(0), g(1) - g(0); assert g(2) == n + 2*k, '不是一次方程式：' + eq; assert k, '沒有唯一解：' + eq
    return -n / k
def value(s): return sol(s) if EQ else ev(s)
def simplest(s):
    s = re.sub(r'[\[\]\s]', '', s)
    if EQ: a, s = s.split('='); assert a == 'x', '最後一行要是 x=…：' + s
    m = re.fullmatch(r'-?(?:(\d+)|(\d*)\{(\d+)/(\d+)\}|\d+\.\d+)', s); assert m, '最後一步要是答案：' + s
    if m[4]: a, b = int(m[3]), int(m[4]); assert gcd(a, b) == 1 and b > 1, '答案沒約到最簡：' + s
def verify():
    seen, cnt = {}, [0, 0]
    def one(p, where, blank=()):  # blank：這幾步會印給學生，一定要有 [空格]
        try:
            st = [s for s, _ in steps(p)]; v = [value(p['q'])] + [value(s) for s in st]
            for i in range(1, len(v)): assert v[i] == v[i-1], '第 %d 步算錯：%s（應為 %s，算出 %s）' % (i, st[i-1], v[0], v[i])
            for i in blank: assert '[' in st[i], '這一步會印在學生卷上，要用 [ ] 標出空格：' + st[i]
            simplest(st[-1]); k = p['q'].replace(' ', ''); assert k not in seen, '題目和「%s」重複' % seen.get(k); seen[k] = where
        except Exception as e: sys.exit('✗ 驗算沒過｜%s｜%s｜%s' % (where, p['q'], e))
        cnt[0] += 1; cnt[1] += len(st)
    for p in L['practice']: one(p, '課堂練習', (0, -1))
    t = L.get('teach') or {}
    for p in t.get('examples', []): one(p, '講解例題', (-1,))
    def bug(b, nm):
        v = [value(b['q'])] + [value(s) for s in b['wrong']]; bad = [i for i in range(1, len(v)) if v[i] != v[i-1]]
        if bad != [b['at']]: sys.exit('✗ 抓錯題要剛好錯在第 %d 步，實際錯在 %s：%s' % (b['at'], bad, b['q']))
        one({'q': b['q'], 'steps': b['fix']}, '抓錯題・' + nm)
    if t.get('bug'): bug(t['bug'], '簡報')
    for f in t.get('fills', []):
        if 'x' not in f:
            v = [ev(k) for k in f.split('=')]
            if len(set(v)) != 1: sys.exit('✗ 講解填空兩邊不相等：' + f)
    by = {'填格': (-1,), '提示': (0,), '自己寫': ()}
    for p in L.get('homework_common', []): one(p, '作業（共同）', by[p.get('mode', '提示')])
    for p in L.get('quiz_common', []): one(p, '小考（共同）')
    for w in L.get('weak', []):
        nm = w['name']; b = w.get('bug')
        if b: bug(b, nm)
        for p in w.get('items', []): one(p, '作業・' + nm, by[p.get('mode', '提示')])
        for p in w.get('quiz', []): one(p, '小考・' + nm)
    print('✓ 驗算通過：%d 題、%d 步' % tuple(cnt))
def steps(p): return [(s, '') if isinstance(s, str) else (s[0], s[1] if len(s) > 1 else '') for s in p['steps']]

# ───────── Word 小工具 ─────────
def txt(p, s, size=14, bold=False, color=None):
    r = p.add_run(s); r.font.size = Pt(size); r.font.bold = bold; r.font.name = FONT
    f = r._element.get_or_add_rPr().get_or_add_rFonts()
    for a in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'): f.set(qn(a), FONT)
    if color: r.font.color.rgb = RGBColor.from_string(color)
    return r
def fmt(p, before=0, after=0, al=None):
    f = p.paragraph_format; f.space_before = Pt(before); f.space_after = Pt(after); f.line_spacing = 1.0
    if al is not None: p.alignment = al
    return p
def shade(c, col): c._element.get_or_add_tcPr().append(parse_xml('<w:shd %s w:val="clear" w:color="auto" w:fill="%s"/>' % (nsdecls('w'), col)))
def box(c, col=LINE, sz=6, only=('top', 'left', 'bottom', 'right')):
    b = OxmlElement('w:tcBorders')
    for e in ('top', 'left', 'bottom', 'right'):
        if e in only:
            x = OxmlElement('w:' + e); x.set(qn('w:val'), 'single'); x.set(qn('w:sz'), str(sz)); x.set(qn('w:color'), col); b.append(x)
    c._element.get_or_add_tcPr().append(b); c.vertical_alignment = VA.TOP
def table(parent, rows, widths, heights, left=False):
    t = parent.add_table(rows, len(widths)); t.autofit = False; t.alignment = TA.LEFT if left else TA.CENTER
    t._element.tblPr.append(parse_xml('<w:tblCellMar %s><w:left w:w="60" w:type="dxa"/><w:right w:w="60" w:type="dxa"/></w:tblCellMar>' % nsdecls('w')))
    for i, w in enumerate(widths): t.columns[i].width = Cm(w)
    for k, r in enumerate(t.rows):
        r._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        r.height = Cm(heights[k] if isinstance(heights, (list, tuple)) else heights); r.height_rule = HR.AT_LEAST
        for i, c in enumerate(r.cells): c.width = Cm(widths[i]); c.vertical_alignment = VA.CENTER; fmt(c.paragraphs[0])
    return t
def tail(c):  # 表格後面一定要有一段，縮到最小
    p = c.paragraphs[-1] if c._element[-1].tag == qn('w:p') else c.add_paragraph()
    fmt(p); p.paragraph_format.line_spacing = Pt(2); txt(p, '', 1)
def drop_first(c):
    p = c.paragraphs[0]._element
    if p.getnext() is not None: c._element.remove(p)

# ───────── 算式（Word 原生 OMML）─────────
NS = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'
CM = '<w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/>'
def run(s, size, color):
    return '<m:r><w:rPr>%s%s<w:sz w:val="%d"/><w:szCs w:val="%d"/></w:rPr><m:t xml:space="preserve">%s</m:t></m:r>' % (
        CM, '<w:color w:val="%s"/>' % color if color else '', size*2, size*2, s.replace('-', '−'))
def ctrl(tag, extra): return '<m:%s><m:ctrlPr><w:rPr>%s%s</w:rPr></m:ctrlPr></m:%s>' % (tag, CM, extra, tag)
def close(s, i):
    a, c = s[i], {'{': '}', '[': ']', '<': '>'}[s[i]]; k = 1; j = i
    while k: j += 1; k += (s[j] == a) - (s[j] == c)
    return j
def blank(t, size, infrac):
    """空格子：幾個半形空格、字級"""
    if '{' in t: return max(4, len(re.sub(r'\{[^}]*\}', '', t)) + 3), 34
    if infrac: return max(2, round(len(t)*.9)), size + 9
    return max(3, round(len(t)*.9 + .6)), size + 4
def est(s, size, infrac=False):
    """估計算式寬度（公分），用來分配欄寬與警告換行"""
    w = 0; i = 0; u = size*.0353*(.72 if infrac else 1)*.56
    while i < len(s):
        if s[i] in '{[<':
            j = close(s, i); t = s[i+1:j]
            if s[i] == '{': a, b = t.rsplit('/', 1); w += max(est(a, size, True), est(b, size, True)) + .08
            elif s[i] == '<': a, b = t.rsplit('^', 1); w += est(a, size) + est(b, size)*.7
            else: n, z = blank(t, size, infrac); w += n*z*.0353*.5*(.72 if infrac else 1) + .1
            i = j
        else: w += u*(1.9 if s[i] in '+-×÷' and i and not infrac else 1.4 if s[i] in '+-×÷' else .7 if s[i] in '()|' else 1)
        i += 1
    return w
def xml(s, size, ans, color, infrac=False):
    out = buf = ''; i = 0
    while i < len(s):
        if s[i] in '{[<':
            if buf: out += run(buf, size, color); buf = ''
            j = close(s, i); t = s[i+1:j]
            if s[i] == '{':
                u, d = t.rsplit('/', 1)
                out += '<m:f>%s<m:num>%s</m:num><m:den>%s</m:den></m:f>' % (ctrl('fPr', '<w:sz w:val="%d"/>' % (size*2)), xml(u, size, ans, color, True), xml(d, size, ans, color, True))
            elif s[i] == '<':
                u, d = t.rsplit('^', 1); out += '<m:sSup><m:e>%s</m:e><m:sup>%s</m:sup></m:sSup>' % (xml(u, size, ans, color), xml(d, size, ans, color))
            elif ans: out += xml(t, size, ans, RED)
            else:
                w, z = blank(t, size, infrac)
                out += '<m:borderBox>%s<m:e>%s</m:e></m:borderBox>' % (ctrl('borderBoxPr', '<w:color w:val="64748B"/>'), run('\u2002'*w, z, None))
            i = j + 1
        else: buf += s[i]; i += 1
    return out + (run(buf, size, color) if buf else '')
def math(p, s, ans=False, color=None, size=None):
    size = size or (21 if '{' in s else 17)
    p._element.append(parse_xml('<m:oMath %s %s>%s</m:oMath>' % (NS, nsdecls('w'), xml(s, size, ans, color)))); txt(p, '\u200b', 2)
def mixed(p, s, size=14, bold=False, color=None):
    """文字裡用 $…$ 夾算式"""
    for i, k in enumerate(s.split('$')):
        if i % 2: math(p, k, size=size + (5 if '{' in k else 0), color=color)
        elif k: txt(p, k, size, bold, color)

def lines(c, q, st, no='', show='all', ans=False, red=False, width=8.7, label=False, notes=True, tight=False):
    """題目＋步驟。show：all 全印／first 只印第一步，後面留等號／none 只有題目"""
    frac = any('{' in s for s in [q or ''] + [s for s, _ in st]); h = (1.42 if frac else 1.2) - (.12 if tight else 0)
    nw = 2.25 if notes and width > 8 else 0; no_w = .95; every = [q] * bool(q) + [s for s, _ in st]; sz = lambda s: 21 if '{' in s else 17
    if EQ:
        lw, rw = (max(est(s.split('=')[k], sz(s.split('=')[k])) for s in every) + .3 for k in (0, 1))
        if nw: nw = max(1.75, min(nw, width - no_w - .6 - lw - rw))
        rest = width - no_w - .6 - nw; over = lw + rw - rest; lw = max(lw, min(rest*.5, rest - rw)) if over <= 0 else lw - over*lw/(lw + rw); ws = [no_w, lw, .6, rest - lw]
    else:
        ws = ([no_w, .7] if label else [no_w]) + [width - no_w - (.7 if label else 0) - nw]; over = max(est(s, sz(s)) for s in every) + .3 - ws[-1]
    if over > .15: WARN.add('可能會換行或切邊，請縮短或拆成兩步：' + max(every, key=lambda s: est(s, sz(s))))
    if show == 'none': st = []
    if nw: ws.append(nw)
    n = (1 if q else 0) + len(st)
    if not n: return
    t = table(c, n, ws, [h + (.08 if frac else 0)]*(1 if q else 0) + [h]*len(st), left=True)
    def eq(r, s, col, a):
        l, x = s.split('='); math(fmt(r[1].paragraphs[0], al=AL.RIGHT), l, a, col); math(fmt(r[2].paragraphs[0], al=AL.CENTER), '=', color=col); math(r[3].paragraphs[0], x, a, col)
    if q:
        r = t.rows[0].cells; txt(r[0].paragraphs[0], no, 14, True, TEAL)
        if EQ: eq(r, q, None, False)
        else: r[1].merge(r[-1]); math(r[1].paragraphs[0], q)
    for k, (s, note) in enumerate(st):
        r = t.rows[k + (1 if q else 0)].cells; full = show == 'all' or k == 0; col = RED if red else None
        if label: txt(r[0].paragraphs[0], CIR[k], 14, color=TEAL)
        if EQ:
            if full: eq(r, s, col, ans)
            else: math(fmt(r[2].paragraphs[0], al=AL.CENTER), '=')
        else:
            math(fmt(r[int(label)].paragraphs[0], al=AL.RIGHT), '=', size=18, color=col)
            if full: math(r[1 + label].paragraphs[0], s, ans, col)
        if nw and full and note: mixed(r[-1].paragraphs[0], note, 11, color=GRAY)
def problem(c, p, mode, no, width=8.7, tight=False):
    box(c); ans = mode == '解答'
    lines(c, p['q'], steps(p), no, {'填格': 'all', '提示': 'first', '自己寫': 'none', '解答': 'all'}[mode], ans, ans, width, tight=tight); drop_first(c); tail(c)

# ───────── 頁面 ─────────
def newdoc(sub, land=False):
    d = Document(); s = d.sections[0]; s.page_width, s.page_height = (Cm(29.7), Cm(21)) if land else (Cm(21), Cm(29.7))
    if land: s.orientation = WD_ORIENT.LANDSCAPE
    s.left_margin = s.right_margin = Cm(1.0 if land else 1.6); s.top_margin = Cm(1.0 if land else 1.3); s.bottom_margin = Cm(1.0 if land else 1.2)
    s.header_distance = Cm(.7); s.footer_distance = Cm(.6); st = d.styles['Normal']; st.font.name = FONT; st.font.size = Pt(14)
    st.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'), FONT)
    txt(fmt(s.footer.paragraphs[0], al=AL.CENTER), '　｜　'.join(k for k in (L.get('course', ''), L['title'], sub, L.get('sign', '')) if k), 9, color=GRAY)
    return d
def page(d, sub, ans, tip=None, note=None):
    p = d.add_paragraph(); p.paragraph_format.page_break_before = len(d.paragraphs) > 1 or len(d.tables) > 0
    fmt(p, 0, 3); txt(p, L['title'] + '　' + sub, 19, True, TEAL)
    if ans: txt(p, '　解答', 16, True, RED)
    if ans and note: txt(fmt(d.add_paragraph()), note, 13, color=RED)
    if not ans: txt(fmt(d.add_paragraph(), 0, 4), '%s____班　姓名：______________　日期：____／____' % L.get('grade', ''), 13)
    if tip:
        c = table(d, 1, [17.8], .5).cell(0, 0); shade(c, 'E8F4F4'); mixed(fmt(c.paragraphs[0], 3, 3), tip, 13)
        p = fmt(d.add_paragraph()); p.paragraph_format.line_spacing = Pt(4); txt(p, '', 1)
def head(d, s, ask=''):
    p = fmt(d.add_paragraph(), 4, 3); txt(p, s, 15, True, TEAL)
    if ask: mixed(p, '　' + ask, 12, color=RED)

def picture(spec, out):
    """講解頁的圖一律用程式畫：bars 分數條、balance 天平、line 數線；也可以給圖檔路徑"""
    if isinstance(spec, str): return spec if os.path.isabs(spec) else os.path.join(L['_dir'], spec)
    from PIL import Image, ImageDraw, ImageFont
    U = 30; H_ = {'bars': 17, 'balance': 21, 'line': 13, 'wrap': 19, 'groups': 5.6*spec.get('rows', 0) + .4}[spec['type']]; im = Image.new('RGB', (74*U, int(H_*U)), 'white'); g = ImageDraw.Draw(im); K = '#1E293B'; T = '#22577A'; R = '#C62828'
    zh = next((os.path.join(x, 'Iansui-Regular.ttf') for x in (os.path.expandvars(r'%LOCALAPPDATA%\Microsoft\Windows\Fonts'), r'C:\Windows\Fonts') if os.path.exists(os.path.join(x, 'Iansui-Regular.ttf'))), r'C:\Windows\Fonts\msjh.ttc')
    zh = ImageFont.truetype(zh, int(2.5*U)); rm = ImageFont.truetype(r'C:\Windows\Fonts\cambria.ttc', int(2.7*U)); it = ImageFont.truetype(r'C:\Windows\Fonts\cambriai.ttf', int(3*U))
    t = lambda x, y, s, f=rm, c=K: g.text((x*U, y*U), str(s).replace('-', '−') if f is not zh else s, font=f, fill=c, anchor='mm')
    def arrow(x1, x2, y): g.line([(x1*U, y*U), ((x2-2)*U, y*U)], fill=R, width=12); g.polygon([(x2*U, y*U), ((x2-3)*U, (y-1.7)*U), ((x2-3)*U, (y+1.7)*U)], fill=R)
    if spec['type'] == 'bars':  # {"type":"bars","from":[[1,2],[1,3]],"to":6,"label":"都切成 6 塊"}
        for i, (a, b) in enumerate(spec['from']):
            y = 1.7 + 8.5*i; col = ('#FFD98A', '#9CCBEB')[i]; t(2, y+.8, a); g.line([(.7*U, (y+2.5)*U), (3.3*U, (y+2.5)*U)], fill=K, width=6); t(2, y+4.3, b)
            for x, n, k in ((4.5, b, a), (48.5, spec['to'], a*spec['to']//b)):
                assert spec['to'] % b == 0
                for j in range(n): g.rectangle([(x+j*24/n)*U, y*U, (x+(j+1)*24/n)*U, (y+5)*U], fill=col if j < k else 'white', outline=T, width=6)
        arrow(31, 46, 8.6); t(38, 5.6, spec['label'], zh, R)
    elif spec['type'] == 'balance':  # {"type":"balance","before":[["x","+6"],["14"]],"after":[["x"],["14-6"]],"label":"兩邊同時減 6","text":["左上說明","右上說明"]}
        for cx, sides, s in ((15, spec['before'], spec['text'][0]), (59, spec['after'], spec['text'][1])):
            t(cx, 2, s, zh); g.line([((cx-14)*U, 13*U), ((cx+14)*U, 13*U)], fill=T, width=18); g.polygon([(cx*U, 13.3*U), ((cx-3.8)*U, 20*U), ((cx+3.8)*U, 20*U)], fill='#38A3A5'); t(cx, 17.8, '=', rm, 'white')
            for side, x in zip(sides, (cx-13.8, cx+.8)):
                for k in side:
                    w = max(4.6, len(k)*1.7 + 1.8); v = 'x' in k; g.rounded_rectangle([x*U, 6.4*U, (x+w)*U, 12.4*U], U, fill='#FFF3D6' if v else '#E3F0FA', outline='#E0A100' if v else T, width=6); t(x+w/2, 9.4, k, it if v else rm); x += w + .5
        arrow(32, 42.3, 11); t(37, 7.6, spec['label'], zh, R)
    elif spec['type'] == 'groups':  # {"type":"groups","rows":3,"ones":2,"label":"每一項都乘到"}：3(x+2) 排成 3 排
        n, k = spec['rows'], spec['ones']; mid = H_/2
        def tile(x, y, w, s, v): g.rounded_rectangle([x*U, y*U, (x+w)*U, (y+4.6)*U], U, fill='#FFF3D6' if v else '#E3F0FA', outline='#E0A100' if v else T, width=6); t(x+w/2, y+2.3, s, it if v else rm)
        for i in range(n):
            tile(5, .4+5.6*i, 6, 'x', 1)
            for j in range(k): tile(12+5.2*j, .4+5.6*i, 4.6, '1', 0)
        e = 12 + 5.2*k; arrow(e+3, e+17, mid+1.6); t(e+10, mid-1.6, spec['label'], zh, R); tile(e+22, mid-2.3, 8, '%dx' % n, 1); t(e+32.6, mid, '+'); tile(e+35, mid-2.3, 8, str(n*k), 0)
    elif spec['type'] == 'wrap':  # {"type":"wrap","eq":[["+2","14"],["×3","12"],["","4"]],"labels":["① 先拆 +2","② 再拆 ×3"]}：一層一層拆
        (o, a), (n, b), (_, c) = spec['eq']
        def bx(x, y, w, h, s, f, e): g.rounded_rectangle([x*U, y*U, (x+w)*U, (y+h)*U], U, fill=f, outline=e, width=7); s and t(x+2.6, y+1.9, s)
        def bag(x, y): bx(x, y, 6, 5, '', 'white', '#E0A100'); t(x+3, y+2.5, 'x', it)
        bx(.5, .5, 16, 14, o, '#FBD5DB', R); bx(3.5, 4, 11, 9, n, '#CDEBEE', T); bag(6.5, 7.2); t(8.5, 16.8, '= ' + a)
        arrow(18.5, 31.5, 9.5); t(25, 6.3, spec['labels'][0], zh, R)
        bx(33, 4, 11, 9, n, '#CDEBEE', T); bag(36, 7.2); t(38.5, 16.8, '= ' + b)
        arrow(46, 59, 9.5); t(52.5, 6.3, spec['labels'][1], zh, R); bag(62, 7.2); t(65, 16.8, '= ' + c)
    else:  # {"type":"line","min":-5,"max":5,"jumps":[[0,-3,"-3"],[-3,1,"+4"]]}
        a, b = spec['min'], spec['max']; X = lambda v: 4 + (v-a)*66/(b-a); g.line([(1.5*U, 9*U), (72.5*U, 9*U)], fill=T, width=8)
        for v in range(a, b+1): g.line([(X(v)*U, 8.3*U), (X(v)*U, 9.7*U)], fill=T, width=6); t(X(v), 11.5, v)
        for i, (p, q, s) in enumerate(spec['jumps']):
            y = 6.6 - 3*i; c = (R, '#1D70B8', '#2E7D32')[i % 3]; e = 1 if q > p else -1; g.line([(X(p)*U, y*U), ((X(q)-e)*U, y*U)], fill=c, width=10); g.line([(X(p)*U, y*U), (X(p)*U, 8.3*U)], fill=c, width=4)
            g.polygon([(X(q)*U, y*U), ((X(q)-1.6*e)*U, (y-.9)*U), ((X(q)-1.6*e)*U, (y+.9)*U)], fill=c); t((X(p)+X(q))/2, y-1.4, s, rm, c)
    f = os.path.join(out, '_picture.png'); im.save(f, dpi=(300, 300)); return f

def teach(d, ans, out):
    t = L['teach']; page(d, '跟老師一起做', ans); red = RED if ans else None
    head(d, '一、' + t['heading'], t.get('ask', '') if ans else '')
    if t.get('picture'): fmt(d.add_paragraph(), al=AL.CENTER).add_run().add_picture(picture(t['picture'], out), width=Cm(t.get('picture_cm', 15.5)))
    c = t.get('choice')
    if c:
        p = fmt(d.add_paragraph(), 3, 2); mixed(p, c['text'] + '　')
        for i, o in enumerate(c['options']): on = ans and i == c['answer']; mixed(p, ('■ ' if on else '□ ') + o + '　', color=RED if on else None)
        mixed(p, c.get('after', ''))
    if t.get('fills'):
        n = len(t['fills'])
        for c, s in zip(table(d, 1, [17.4/n]*n, 1.0).rows[0].cells, t['fills']): math(fmt(c.paragraphs[0], al=AL.CENTER), s, ans)
    head(d, '二、老師帶著做', '一題講完，再做背面同類型的題目' if ans else ''); ex = t['examples']; rows = -(-len(ex)//2); tb = table(d, rows, [8.9, 8.9], 3)
    for i, p in enumerate(ex):
        c = tb.rows[i//2].cells[i % 2]; box(c); q = fmt(c.paragraphs[0], 2, 0); txt(q, CIR[i] + ' ' + p['name'], 14, True, TEAL)
        if ans and p.get('ask'): mixed(q, '　' + p['ask'], 11, color=RED)
        lines(c, p['q'], steps(p), ans=ans, red=ans, tight=True); tail(c)
    if len(ex) % 2: box(tb.rows[-1].cells[1])
    head(d, '三、記起來', '請學生用自己的話說一次' if ans else ''); tb = table(d, len(t['key']), [17.8], .85)
    for r, k in zip(tb.rows, t['key']):  # 「分母不一樣，先[通分]」
        c = r.cells[0]; shade(c, 'FFF6E0'); p = c.paragraphs[0]; txt(p, '　★ ', 14, color=TEAL)
        for j, s in enumerate(re.split(r'\[([^\]]*)\]', k)):
            if j % 2: txt(p, ' %s ' % s if ans else '__________', 14, ans, red)
            else: mixed(p, s)
def practice(d, mode, mark):
    ans = mode == '解答'; page(d, '課堂練習單' + ('　' + mark if mark else ''), ans, L.get('tip')); Q = L['practice']; rows = -(-len(Q)//2)
    tb = table(d, rows, [8.9, 8.9], min(11.4, 23.0/rows) if not ans else 3)
    for i, p in enumerate(Q): problem(tb.rows[i//2].cells[i % 2], p, mode, '(%d)' % (i+1))
    if len(Q) % 2: box(tb.rows[-1].cells[1])
def homework(d, w, ans):
    page(d, '回家作業', ans, note='給「%s」的學生' % w['name']); n = 0; C = L.get('homework_common', [])
    def pairs(ps, h):
        nonlocal n
        for k in range(0, len(ps), 2):
            two = ps[k:k+2]; tb = table(d, 1, [8.9, 8.9] if len(two) == 2 else [17.8], h if len(two) == 2 else 4.6)
            for c, p in zip(tb.rows[0].cells, two): n += 1; problem(c, p, '解答' if ans else p.get('mode', '提示'), '(%d)' % n, tight=True)
    if C: head(d, '一、今天教的'); pairs(C, 5.4)
    head(d, ('二、' if C else '') + '多練一點' + ('：' + w['tip'] if w.get('tip') and '$' not in w['tip'] else '')); b = w.get('bug')
    if b:
        n += 1; x, y = table(d, 1, [8.0, 9.8], 5.4).rows[0].cells; box(x); box(y); shade(x, 'FFF6E0'); txt(fmt(x.paragraphs[0], 2), '(%d) 有人算錯了' % n, 13, True, TEAL)
        lines(x, b['q'], [(s, '') for s in b['wrong']], label=True, width=7.7, tight=True); tail(x)
        p = fmt(y.paragraphs[0], 2); txt(p, '錯在第 '); txt(p, CIR[b['at']-1] if ans else '____', 14, ans, RED if ans else None); txt(p, ' 步。我重新算：')
        if ans: mixed(fmt(y.add_paragraph()), b['why'], 12, color=RED); lines(y, None, steps({'steps': b['fix']}), red=True, width=9.4, tight=True, notes=False); tail(y)
    pairs(w['items'], 5.4)
def quiz(c, w, ans):
    Q = L['quiz_common'] + w['quiz']; c.vertical_alignment = VA.TOP; txt(fmt(c.paragraphs[0]), L['title'] + '　課前小考', 16, True, TEAL); p = fmt(c.add_paragraph(), 2, 4)
    if ans: txt(p, '解答：給「%s」的學生' % w['name'], 13, color=RED)
    else: txt(p, '姓名：__________　日期：___／___　每題 %g 分' % (100/len(Q)), 12)
    rows = len(Q)//2 + 1; tb = table(c, rows, [6.4, 6.4], 15.9/rows)
    for i, q in enumerate(Q):
        k = tb.rows[i//2].cells[i % 2]; box(k); lines(k, q['q'], steps(q), '(%d)' % (i+1), 'all' if ans else 'none', ans, ans, 6.2, notes=False, tight=True); drop_first(k); tail(k)
    k = tb.rows[-1].cells[1]; box(k); k.vertical_alignment = VA.CENTER; shade(k, 'F1F8F8'); txt(fmt(k.paragraphs[0], al=AL.CENTER), '得分　______', 16, True, TEAL)
    if len(Q) % 2 == 0: box(tb.rows[-1].cells[0])
    tail(c)
def quiz_page(d, pair, ans, first):
    if not first: d.add_page_break()
    r = table(d, 1, [13.85, 13.85], 5).rows[0].cells
    for c, w in zip(r, pair): quiz(c, w, ans)
    box(r[0], 'CBD5E1', 4, ('right',))

def main():
    global L, EQ
    a = argparse.ArgumentParser(); a.add_argument('json'); a.add_argument('--out', required=True); a.add_argument('--only', default='簡報,課堂,作業,小考'); a.add_argument('--no-teach', action='store_true'); a.add_argument('--force', action='store_true'); a = a.parse_args()
    L = json.load(open(a.json, encoding='utf-8')); L['_dir'] = os.path.dirname(os.path.abspath(a.json)); EQ = L['kind'] == '方程式'
    if L['kind'] not in ('方程式', '算式'): sys.exit('kind 要是「算式」或「方程式」')
    verify(); os.makedirs(a.out, exist_ok=True); want = a.only.split(','); T = bool(L.get('teach')) and not a.no_teach; W = L.get('weak', []); jobs = []
    def save(name, pages, d):
        f = os.path.join(a.out, '%s_%s.docx' % (L['title'], name))
        if os.path.exists(f) and not a.force: sys.exit('✗ 已經有同名檔案，要覆蓋請加 --force：' + f)
        d.save(f); jobs.append({'file': os.path.basename(f), 'pages': pages}); print('  %s（應為 %d 頁）' % (os.path.basename(f), pages))
    if '簡報' in want:
        import slides
        f = os.path.join(a.out, L['title'] + '_0互動簡報.html')
        if os.path.exists(f) and not a.force: sys.exit('✗ 已經有同名檔案，要覆蓋請加 --force：' + f)
        n = slides.build(L, EQ, f, steps, picture(L['teach']['picture'], a.out) if T and L['teach'].get('picture') else None, T); print('  %s（%d 頁）' % (os.path.basename(f), n))
    if '課堂' in want:
        d = newdoc('課堂學習單')
        for m, k in MARKS:
            if T: teach(d, False, a.out)
            practice(d, m, k)
        save('1課堂學習單', 6 if T else 3, d); d = newdoc('教師版')
        if T: teach(d, True, a.out)
        practice(d, '解答', ''); save('1課堂學習單_教師版', 2 if T else 1, d)
    if '作業' in want and W:
        for ans in (False, True):
            d = newdoc('回家作業' + ('解答' if ans else ''))
            for w in W: homework(d, w, ans)
            save('2回家作業' + ('_解答' if ans else ''), len(W), d)
    if '小考' in want and W and L.get('quiz_common'):
        d = newdoc('課前小考', True)
        for i, w in enumerate(W): quiz_page(d, (w, w), False, i == 0)
        save('3課前小考', len(W), d); d = newdoc('課前小考解答', True)
        for i in range(0, len(W), 2): quiz_page(d, W[i:i+2], True, i == 0)
        save('3課前小考_解答', -(-len(W)//2), d)
    if os.path.exists(os.path.join(a.out, '_picture.png')): os.remove(os.path.join(a.out, '_picture.png'))
    for s in sorted(WARN): print('⚠', s)
    if jobs: json.dump(jobs, open(os.path.join(a.out, '_pages.json'), 'w', encoding='utf-8'), ensure_ascii=False)
if __name__ == '__main__': main()
