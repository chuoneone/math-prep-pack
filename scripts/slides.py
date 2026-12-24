# -*- coding: utf-8 -*-
"""由同一份 lesson.json 產生互動簡報（單一 HTML，離線可開）。由 build_pack.py 呼叫：--only 簡報"""
import base64, html, json, re

def close(s, i):
    a, c = s[i], {'{': '}', '[': ']', '<': '>'}[s[i]]; k = 1; j = i
    while k: j += 1; k += (s[j] == a) - (s[j] == c)
    return j
def m(s, opts=None, lead=True):
    """算式 → HTML；[..] 變成答案格"""
    o = ''; i = 0
    while i < len(s):
        c = s[i]
        if c in '{<[':
            j = close(s, i); t = s[i+1:j]
            if c == '{': a, b = t.rsplit('/', 1); o += '<span class="fr"><span>%s</span><span>%s</span></span>' % (m(a, opts), m(b, opts))
            elif c == '<': a, b = t.rsplit('^', 1); o += '%s<sup>%s</sup>' % (m(a, opts), m(b, opts))
            else: o += '<span class="bk" data-o="%s"><span>%s</span></span>' % (html.escape(json.dumps([m(x) for x in (opts(t, i == 0) if opts else [t])])), m(t, lead=i == 0))
            i = j
        elif c == 'x': o += '<i>x</i>'
        elif c in '+-×÷=': o += '<span class="op%s">%s</span>' % (' u' if i == 0 and lead or i and s[i-1] in '(|=+-×÷' else '', '−' if c == '-' else c)
        elif c != ' ': o += c
        i += 1
    return '<span class="m">%s</span>' % o
def mix(s): return ''.join(m(t) if i % 2 else html.escape(t) for i, t in enumerate(s.split('$')))
def flip(t): return ('+' if t[0] == '-' else '-') + t[1:] if t[0] in '+-' else '-' + t

def distract(prev):
    """給一個正確答案，做出 [正解, 誘答, 誘答]。誘答用學生真的會犯的錯：沒變號、加減弄反、該除卻用減"""
    def f(t, lead=False):  # lead：整個數都是空格，正數前面不寫 +
        c = []; n = re.fullmatch(r'-?\d+', t); r = prev.split('=')[-1]
        a = re.fullmatch(r'(-?\d+)([+-])(\d+)', r); b = re.fullmatch(r'(-?\d+)x=(-?\d+)', prev)
        if n and a: c.append(str(int(a[1]) + (int(a[3]) if a[2] == '-' else -int(a[3]))))
        if n and b: c += [str(-int(t)), str(int(b[2]) - int(b[1]))]
        if t in '+-×÷': c += ['-' if t == '+' else '+', '×']
        else:
            c.append(flip(t)); d = re.search(r'\d+' if '{' in t else r'\d+(?!.*\d)', t)
            for k in (1, 2, 3):
                if d: c.append(t[:d.start()] + str(int(d[0]) + k) + t[d.end():])
        out = [t]
        for x in c:
            if lead: x = x.lstrip('+')
            if x.lstrip('+') not in [y.lstrip('+') for y in out] and x not in ('0', '-0'): out.append(x)
        return out[:3]
    return f
def rows(p, EQ, steps):
    st = steps(p); o = []; prev = p['q']
    for s, note in [(p['q'], '')] + st:
        f = distract(re.sub(r'[\[\]\s]', '', prev))
        if EQ: l, r = s.split('='); cells = '<td class="l">%s</td><td class="e m">=</td><td class="r">%s</td>' % (m(l, f), m(r, f))
        elif not o: cells = '<td class="l"></td><td class="r" colspan="2">%s</td>' % m(s, f)
        else: cells = '<td class="e m">=</td><td class="r" colspan="2">%s</td>' % m(s, f)
        o.append('<tr class="%s">%s<td class="n">%s</td></tr>' % ('st' if o else 'q', cells, mix(note))); prev = s
    return '<table>%s</table>' % ''.join(o)

def build(L, EQ, path, steps, pic, teach=True):
    P = []; T = L.get('teach') if teach else None
    def add(kind, tag, title, body): P.append('<section data-k="%s"><header><b>%s</b><span>%s</span></header>%s</section>' % (kind, title, tag, body))
    P.append('<section data-k="cover"><div class="cv"><small>%s</small><h1>%s</h1><button class="go">開始</button></div></section>' % (html.escape(L.get('course', '')), html.escape(L['title'])))
    if T:
        c = T.get('choice'); im = '<img alt="" src="data:image/png;base64,%s">' % base64.b64encode(open(pic, 'rb').read()).decode() if pic else ''
        if c: add('choice', '學習單 一', '猜一猜', '<div class="ask">%s</div><div class="ch" data-a="%d">%s</div><div class="late">%s<p>%s</p></div>' % (mix(c['text']), c['answer'], ''.join('<button>%s</button>' % mix(o) for o in c['options']), im, mix(c.get('after', ''))))
        elif im: add('show', '學習單 一', html.escape(T['heading']), '<div class="late on">%s</div>' % im)
        if T.get('fills'): add('solve', '學習單 一', '填填看', '<div class="fills">%s</div>' % ''.join('<div class="st">%s</div>' % m(f, distract('')) for f in T['fills']))
        for i, p in enumerate(T.get('examples', [])): add('solve', '學習單 二 %s' % '①②③④⑤⑥'[i], html.escape(p['name']), rows(p, EQ, steps))
        b = T.get('bug')
        if b:
            w = [b['q']] + b['wrong']; r = ''.join('<div class="ln%s">%s%s</div>' % ('' if i else ' q', '<em>%s</em>' % '①②③④⑤'[i-1] if i else '', m(s) if EQ or not i else m('=' + s)) for i, s in enumerate(w))
            add('bug', '抓錯誤', '哪一步開始算錯？', '<div class="two"><div class="bug" data-a="%d">%s</div><div class="fix"><p>%s</p>%s</div></div>' % (b['at'], r, mix(b['why']), ''.join('<div>%s</div>' % (m(s) if EQ else m('=' + s)) for s in b['fix'])))
    Q = L['practice']
    for i in range(0, len(Q), 2): add('reveal', '課堂練習單 (%d)%s' % (i+1, '～(%d)' % (i+2) if i+1 < len(Q) else ''), '先寫，再對答案', '<div class="two">%s</div>' % ''.join('<div class="card"><em>(%d)</em>%s</div>' % (i+j+1, rows(p, EQ, steps)) for j, p in enumerate(Q[i:i+2])))
    if T and T.get('key'):
        k = ''.join('<div>★ %s</div>' % ''.join('<span class="kb"><span>%s</span></span>' % html.escape(t) if j % 2 else mix(t) for j, t in enumerate(re.split(r'\[([^\]]*)\]', s))) for s in T['key'])
        add('key', '學習單 三', '記起來', '<div class="keys">%s</div>' % k)
    doc = HTML.replace('%TITLE%', html.escape(L['title'] + '｜互動簡報')).replace('%FOOT%', html.escape('｜'.join(x for x in (L.get('course'), L['title'], L.get('sign')) if x))).replace('%PAGES%', '\n'.join(P))
    open(path, 'w', encoding='utf-8').write(doc); return len(P)

HTML = r'''<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%TITLE%</title>
<style>
*{box-sizing:border-box;margin:0}html,body{height:100%;overflow:hidden;background:#16384c}
body{font-family:"Iansui","芫荽","Microsoft JhengHei","PingFang TC",sans-serif;color:#1e293b}
button{font:inherit;color:inherit;border:0;cursor:pointer;touch-action:manipulation}
#s{position:absolute;width:1920px;height:1080px;background:#fbf8f0;transform-origin:0 0;overflow:hidden}
section{position:absolute;inset:0;display:none;padding:150px 90px 130px}section.on{display:block}
header{position:absolute;left:0;right:0;top:0;height:120px;padding:0 70px;display:flex;align-items:center;justify-content:space-between;background:#22577a;color:#fff}
header b{font-size:62px}header span{font-size:38px;opacity:.9}
.m{font-family:"Cambria Math",Cambria,"STIX Two Math","Times New Roman",serif;white-space:nowrap}.m i{font-style:italic}
.op{margin:0 .2em}.op.u{margin:0 .02em 0 0}
.fr{display:inline-flex;flex-direction:column;vertical-align:middle;text-align:center;font-size:.78em;line-height:1.15;margin:0 .1em}.fr>span:first-child{border-bottom:5px solid;padding:0 .2em .04em}.fr>span:last-child{padding-top:.04em}
sup{font-size:.6em}
.cv{position:absolute;inset:0;background:#22577a;color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:50px}.cv small{font-size:52px;opacity:.85}.cv h1{font-size:170px;text-align:center;line-height:1.2}
.go{background:#ffd98a;color:#1e293b;font-size:64px;padding:22px 110px;border-radius:24px}
.ask{font-size:92px;text-align:center;margin:10px 0 44px}
.ch,#op{display:flex;justify-content:center;gap:50px}.ch button,#op button{background:#fff;border:6px solid #22577a;border-radius:26px;font-size:84px;min-width:270px;min-height:140px;padding:8px 44px}
button.ok{background:#d9f2e3!important;border-color:#1b7f4b!important}button.no{background:#fde2e0!important;border-color:#c62828!important;opacity:.55}
.late{visibility:hidden;text-align:center;margin-top:44px}.late.on{visibility:visible}.late img{width:1180px;border-radius:20px}.late p{font-size:56px;margin-top:14px;color:#22577a}
table{border-collapse:collapse;margin:0 auto}td{font-size:100px;height:148px;padding:0;vertical-align:middle}td.l{text-align:right}td.e{padding:0 24px}td.n{font-size:44px;color:#64748b;padding-left:70px;min-width:330px;white-space:nowrap}
tr.st,.fills .st{visibility:hidden}tr.st.on,.fills .st.on{visibility:visible}.fills{font-size:100px;display:flex;flex-direction:column;align-items:center;gap:36px}
.bk{display:inline-block;min-width:1.5em;border:5px dashed #94a3b8;border-radius:14px;text-align:center;padding:0 .12em;line-height:1.2;background:#fff}.bk>span{visibility:hidden}.bk.cur{border:5px solid #e08a00;background:#fff3d6}.bk.f{border-color:transparent;background:none;color:#c62828;min-width:0;padding:0}.bk.f>span{visibility:visible}
#op{position:absolute;right:80px;top:190px;width:330px;flex-direction:column;gap:40px;z-index:3}[data-k=solve] table{margin:0 0 0 70px}[data-k=solve] .fills{width:1300px}#say{position:absolute;left:70px;bottom:28px;font-size:44px;color:#22577a;z-index:3}#say.bad{color:#c62828}
.two{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:50px;height:780px}.card{background:#fff;border:4px solid #cbd5e1;border-radius:26px;padding:26px 20px;position:relative}.card em{position:absolute;left:24px;top:36px;font-style:normal;font-size:52px;color:#22577a}
.card table{margin:14px 0 0 100px}.card td{font-size:76px;height:138px}.card td.n{display:none}.card .bk{border:0;background:none;color:#c62828;min-width:0;padding:0}.card .bk>span{visibility:visible}.card .st{color:#c62828}
.bug,.fix{background:#fff3d6;border-radius:26px;padding:30px 50px;font-size:84px}.bug .ln{height:160px;display:flex;align-items:center;gap:40px;border-radius:20px;padding:0 24px;cursor:pointer}.bug .q{cursor:default}.bug em{font-style:normal;color:#22577a;font-size:60px}.bug .ok{background:#fbd5db;outline:6px solid #c62828}.bug .no{opacity:.45}
.fix{background:#d9f2e3;visibility:hidden}.fix.on{visibility:visible}.fix p{font-size:52px;color:#c62828;margin:24px 0 20px}.fix div{height:140px}
.keys{font-size:84px;display:flex;flex-direction:column;gap:70px;padding:50px 60px}.kb{display:inline-block;min-width:240px;text-align:center;border-bottom:7px solid #22577a;margin:0 14px;cursor:pointer;color:#c62828}.kb>span{visibility:hidden}.kb.f>span{visibility:visible}
#bar{position:absolute;right:26px;bottom:20px;display:flex;gap:12px;z-index:9}#bar button{width:74px;height:74px;border-radius:18px;background:#e2e8f0;font-size:38px;display:grid;place-items:center}#bar button.on{background:#ffd98a}#bar .nx{width:190px;background:#22577a;color:#fff}#pg{font-size:32px;align-self:center;color:#475569;min-width:90px;text-align:center}
#bar svg{width:42px;height:42px;fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}
canvas{position:absolute;inset:0;z-index:6;pointer-events:none}canvas.on{pointer-events:auto;cursor:crosshair;touch-action:none}
.sh{animation:sh .35s}@keyframes sh{25%{transform:translateX(-14px)}75%{transform:translateX(14px)}}@media(prefers-reduced-motion:reduce){.sh{animation:none}}
button:focus-visible{outline:6px solid #e08a00}
</style></head><body><div id="s" data-foot="%FOOT%">
%PAGES%
<div id="op"></div><div id="say" aria-live="polite"></div><canvas width="1920" height="1080"></canvas>
<div id="bar"><span id="pg"></span><button id="pen" aria-label="畫筆"><svg viewBox="0 0 24 24"><path d="M4 20l1-5L16 4l4 4L9 19z"/></svg></button><button id="cl" aria-label="清除筆跡"><svg viewBox="0 0 24 24"><path d="M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13"/></svg></button><button id="fs" aria-label="全螢幕"><svg viewBox="0 0 24 24"><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/></svg></button><button id="pv" aria-label="上一頁"><svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg></button><button id="nx" class="nx">下一步</button></div></div>
<script>
(function(){
var $=function(q,r){return(r||document).querySelector(q)},$$=function(q,r){return[].slice.call((r||document).querySelectorAll(q))};
var S=$('#s'),P=$$('section'),src=P.map(function(p){return p.innerHTML}),cur=0,op=$('#op'),say=$('#say'),step,timer;
function fit(){var k=Math.min(innerWidth/1920,innerHeight/1080);S.style.transform='translate('+(innerWidth-1920*k)/2+'px,'+(innerHeight-1080*k)/2+'px) scale('+k+')'}addEventListener('resize',fit);fit();
function tell(t,bad){say.textContent=t||'';say.className=bad?'bad':''}
function shake(e){e.classList.remove('sh');void e.offsetWidth;e.classList.add('sh')}
function later(f,t){clearTimeout(timer);timer=setTimeout(f,t)}
var K={
cover:function(p){$('.go',p).onclick=next;return function(){return false}},
show:function(){return function(){return false}},
choice:function(p){var c=$('.ch',p),a=+c.dataset.a,b=$$('button',c),done=0;
 function pick(i){if(done)return;if(i!==a){b[i].classList.add('no');shake(b[i]);tell('再想想看。',1);return}done=1;b[i].classList.add('ok');$('.late',p).classList.add('on');tell('答對了！')}
 b.forEach(function(e,i){e.onclick=function(){pick(i)}});return function(){if(done)return false;pick(a);return true}},
solve:function(p){var R=$$('.st',p),r=-1,bk=[],k=0;
 function row(){r++;if(r>=R.length){op.innerHTML='';tell('完成！');return}R[r].classList.add('on');bk=$$('.bk',R[r]);k=0;if(!bk.length){op.innerHTML='';later(row,700);return}ask()}
 function ask(){var e=bk[k],o=JSON.parse(e.dataset.o),n=o.length,s=(r*2+k+cur)%n;e.classList.add('cur');op.innerHTML='';tell('這一格要填什麼？');
  for(var i=0;i<n;i++)(function(j){var b=document.createElement('button');b.innerHTML=o[j];b.dataset.j=j;b.onclick=function(){if(j){b.classList.add('no');shake(b);tell('再想想看。',1)}else fill()};op.appendChild(b)})((i+s)%n)}
 function fill(){var e=bk[k];if(!e||e.classList.contains('f'))return;e.classList.remove('cur');e.classList.add('f');op.innerHTML='';tell('');k++;if(k<bk.length)ask();else later(row,450)}
 row();return function(){if(r>=R.length)return false;if(k<bk.length)fill();return true}},
reveal:function(p){var R=$$('.st',p),n=0;tell('先寫在學習單上，再按「下一步」對答案。');return function(){if(n>=R.length)return false;R[n++].classList.add('on');if(n>=R.length)tell('');return true}},
bug:function(p){var g=$('.bug',p),a=+g.dataset.a,e=$$('.ln',g),done=0;tell('點一下第一個算錯的地方。');
 function pick(i){if(done||!i)return;if(i!==a){shake(e[i]);tell(i<a?'這一步是對的。':'前面就已經錯了，再往上找。',1);return}done=1;e[i].classList.add('ok');$('.fix',p).classList.add('on');tell('找到了！')}
 e.forEach(function(x,i){x.onclick=function(){pick(i)}});return function(){if(done)return false;pick(a);return true}},
key:function(p){var k=$$('.kb',p);tell('說說看，要填什麼？');k.forEach(function(e){e.onclick=function(){e.classList.add('f')}});return function(){var e=k.filter(function(x){return!x.classList.contains('f')})[0];if(!e)return false;e.classList.add('f');return true}}};
function show(i){clearTimeout(timer);P[cur].classList.remove('on');cur=i;var p=P[i];p.innerHTML=src[i];p.classList.add('on');op.innerHTML='';tell('');wipe();$('#pg').textContent=(i+1)+' / '+P.length;$('#bar').style.visibility='visible';step=K[p.dataset.k](p)}
function next(){if(!step()&&cur<P.length-1)show(cur+1)}function prev(){if(cur)show(cur-1)}
$('#nx').onclick=next;$('#pv').onclick=prev;
addEventListener('keydown',function(e){if(e.key==='ArrowRight'||e.key==='PageDown'||(e.key===' '&&e.target===document.body)){e.preventDefault();next()}if(e.key==='ArrowLeft'||e.key==='PageUp'){e.preventDefault();prev()}});
var c=$('canvas'),x=c.getContext('2d'),dn=0;x.strokeStyle='#d62828';x.lineWidth=8;x.lineCap=x.lineJoin='round';
function wipe(){x.clearRect(0,0,1920,1080)}function pt(e){var r=c.getBoundingClientRect();return[(e.clientX-r.left)*1920/r.width,(e.clientY-r.top)*1080/r.height]}
c.onpointerdown=function(e){dn=1;c.setPointerCapture(e.pointerId);var a=pt(e);x.beginPath();x.moveTo(a[0],a[1]);x.lineTo(a[0]+.1,a[1]);x.stroke()};c.onpointermove=function(e){if(dn){var a=pt(e);x.lineTo(a[0],a[1]);x.stroke()}};c.onpointerup=c.onpointercancel=function(){dn=0};
$('#pen').onclick=function(){this.classList.toggle('on',c.classList.toggle('on'))};$('#cl').onclick=wipe;$('#fs').onclick=function(){document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen()};
show(0)})();
</script></body></html>'''
