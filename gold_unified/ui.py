"""Shared look for the static dashboards (demo and shadow): one stylesheet, one tiny script (charts with hover tooltips, theme toggle), small HTML helpers.
No server, no external files, no secrets. Light and dark themes (follows the system, with a toggle). Colours: fixed categorical slot per strategy (never repainted),
green/red only for gain/loss and always with a sign, so colour is never the only cue."""
from __future__ import annotations

import html
import json

E = html.escape

# Fixed categorical order (reference palette): the same strategy always has the same colour.
STRATEGY_SLOTS = ["", "P6", "P9b", "S4", "S4N", "forward_h4b", "forward_h4pb"]

CSS = """
:root{color-scheme:light;--bg:#f4f5f7;--surface:#fff;--surface-2:#f8f9fb;--line:#e3e6ea;--ink:#16181d;--ink-2:#4b5260;--ink-3:#7a8190;--accent:#2a78d6;
--good:#16794a;--good-bg:#e5f5ec;--bad:#c4302b;--bad-bg:#fdeceb;--warn:#8a5a00;--warn-bg:#fff3d4;--s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;--s4:#eda100;--s5:#e87ba4;--s6:#008300;--s7:#6250d6;--s8:#e34948}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){color-scheme:dark;--bg:#0f1115;--surface:#171a20;--surface-2:#1d2128;--line:#2a2f38;--ink:#eceef2;--ink-2:#b4bac6;--ink-3:#8a91a0;--accent:#3987e5;
--good:#4cc38a;--good-bg:#12301f;--bad:#ff7b72;--bad-bg:#3a1a1a;--warn:#e3b341;--warn-bg:#3a2e10;--s1:#3987e5;--s2:#d95926;--s3:#199e70;--s4:#c98500;--s5:#d55181;--s6:#0ca30c;--s7:#9085e9;--s8:#e66767}}
:root[data-theme=dark]{color-scheme:dark;--bg:#0f1115;--surface:#171a20;--surface-2:#1d2128;--line:#2a2f38;--ink:#eceef2;--ink-2:#b4bac6;--ink-3:#8a91a0;--accent:#3987e5;
--good:#4cc38a;--good-bg:#12301f;--bad:#ff7b72;--bad-bg:#3a1a1a;--warn:#e3b341;--warn-bg:#3a2e10;--s1:#3987e5;--s2:#d95926;--s3:#199e70;--s4:#c98500;--s5:#d55181;--s6:#0ca30c;--s7:#9085e9;--s8:#e66767}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.5 "Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif}
header.top{position:sticky;top:0;z-index:5;background:var(--surface);border-bottom:1px solid var(--line);padding:12px 16px}
.wrap{max-width:1280px;margin:0 auto;padding:0 16px}
header .row{display:flex;flex-wrap:wrap;align-items:center;gap:10px 14px;justify-content:space-between}
h1{font-size:19px;margin:0;letter-spacing:.2px}h1 small{display:block;font-size:12px;font-weight:400;color:var(--ink-3);margin-top:2px}
.pills{display:flex;flex-wrap:wrap;gap:6px}.pill{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);background:var(--surface-2);border-radius:999px;padding:3px 10px;font-size:12px;color:var(--ink-2);white-space:nowrap}
.pill.good{background:var(--good-bg);color:var(--good);border-color:transparent}.pill.bad{background:var(--bad-bg);color:var(--bad);border-color:transparent}.pill.warn{background:var(--warn-bg);color:var(--warn);border-color:transparent}
button.theme{border:1px solid var(--line);background:var(--surface-2);color:var(--ink-2);border-radius:8px;padding:4px 10px;cursor:pointer;font-size:12px}
main{padding:16px 0 40px}
.note{background:var(--surface);border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:10px;padding:10px 14px;color:var(--ink-2);margin:0 0 16px;font-size:13px}
.grid{display:grid;gap:12px}.kpis{grid-template-columns:repeat(auto-fit,minmax(160px,1fr));margin-bottom:16px}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:12px 14px}.kpi span{display:block;font-size:11px;letter-spacing:.4px;text-transform:uppercase;color:var(--ink-3)}
.kpi b{display:block;font-size:22px;margin-top:2px;font-variant-numeric:tabular-nums}.kpi i{display:block;font-style:normal;font-size:12px;color:var(--ink-3)}
.pos{color:var(--good)}.neg{color:var(--bad)}.muted{color:var(--ink-3)}
section.card{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:0 0 16px}
section.card>h2{font-size:15px;margin:0 0 4px}section.card>p.sub{margin:0 0 10px;font-size:12px;color:var(--ink-3)}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:16px}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:8px}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:6px 10px;text-align:left;border-bottom:1px solid var(--line);white-space:nowrap}
td.wrapcell{white-space:normal;min-width:260px;max-width:520px}
th{position:sticky;top:0;background:var(--surface-2);color:var(--ink-2);font-weight:600;font-size:12px}tr:last-child td{border-bottom:0}tbody tr:nth-child(even){background:var(--surface-2)}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:baseline}
.tag{display:inline-block;border-radius:6px;padding:1px 7px;font-size:11px;background:var(--surface-2);border:1px solid var(--line);color:var(--ink-2)}
.tag.good{background:var(--good-bg);color:var(--good);border-color:transparent}.tag.bad{background:var(--bad-bg);color:var(--bad);border-color:transparent}.tag.warn{background:var(--warn-bg);color:var(--warn);border-color:transparent}
details.trade{border:1px solid var(--line);border-radius:10px;margin:6px 0;background:var(--surface)}details.trade>summary{cursor:pointer;padding:8px 12px;list-style:none;display:flex;flex-wrap:wrap;gap:6px 14px;align-items:center}
details.trade>summary::-webkit-details-marker{display:none}details.trade[open]>summary{border-bottom:1px solid var(--line);background:var(--surface-2)}details.trade .body{padding:8px 14px;color:var(--ink-2)}
details.trade .body p{margin:6px 0}
.chart{position:relative;width:100%}.chart svg{display:block;width:100%;height:auto}
.tip{position:absolute;pointer-events:none;background:var(--ink);color:var(--surface);border-radius:8px;padding:5px 9px;font-size:12px;white-space:nowrap;transform:translate(-50%,-120%);display:none;z-index:3}
.empty{border:1px dashed var(--line);border-radius:10px;padding:18px;text-align:center;color:var(--ink-3)}
code{background:var(--surface-2);border:1px solid var(--line);border-radius:5px;padding:1px 5px;font-size:12px}
@media (max-width:640px){.two{grid-template-columns:1fr}.kpi b{font-size:19px}}
"""

JS = """
(function(){
var root=document.documentElement,b=document.getElementById('themebtn');
try{var t=localStorage.getItem('gu-theme');if(t)root.setAttribute('data-theme',t)}catch(e){}
if(b)b.onclick=function(){var d=root.getAttribute('data-theme')==='dark'||(!root.getAttribute('data-theme')&&matchMedia('(prefers-color-scheme:dark)').matches);var n=d?'light':'dark';root.setAttribute('data-theme',n);try{localStorage.setItem('gu-theme',n)}catch(e){}};
function css(n){return getComputedStyle(root).getPropertyValue(n).trim()}
function money(v){return (v<0?'-':'')+'$'+Math.abs(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}
document.querySelectorAll('.chart[data-kind]').forEach(function(el){
 var d=JSON.parse(el.getAttribute('data-points')),kind=el.getAttribute('data-kind'),W=760,H=el.getAttribute('data-h')|0||220,L=64,R=12,T=10,B=26,ns='http://www.w3.org/2000/svg';
 var svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 '+W+' '+H);svg.setAttribute('role','img');svg.setAttribute('aria-label',el.getAttribute('data-label')||'chart');el.appendChild(svg);
 var tip=document.createElement('div');tip.className='tip';el.appendChild(tip);
 function mk(n,a){var e=document.createElementNS(ns,n);for(var k in a)e.setAttribute(k,a[k]);svg.appendChild(e);return e}
 var vals=d.map(function(p){return p.v}),lo=Math.min.apply(null,vals.concat(kind==='bars'?[0]:[])),hi=Math.max.apply(null,vals.concat(kind==='bars'?[0]:[]));
 var mid=(hi+lo)/2,minspan=Math.max(1,Math.abs(mid)*.004);if(hi-lo<minspan){hi=mid+minspan/2;lo=mid-minspan/2}var pad=(hi-lo)*.08;lo-=pad;hi+=pad;var dec=(hi-lo)<20?2:(hi-lo)<200?1:0;
 function Y(v){return T+(hi-v)/(hi-lo)*(H-T-B)}function X(i){return d.length===1?(L+W-R)/2:L+i*(W-L-R)/(d.length-1)}
 for(var g=0;g<=4;g++){var v=lo+(hi-lo)*g/4,y=Y(v);mk('line',{x1:L,x2:W-R,y1:y,y2:y,stroke:css('--line'),'stroke-width':1});var tx=mk('text',{x:L-6,y:y+4,'text-anchor':'end','font-size':11,fill:css('--ink-3')});tx.textContent=(el.getAttribute('data-unit')||'')+v.toLocaleString(undefined,{minimumFractionDigits:dec,maximumFractionDigits:dec})}
 var step=Math.max(1,Math.ceil(d.length/7));d.forEach(function(p,i){if(i%step===0||i===d.length-1){var t=mk('text',{x:X(i),y:H-8,'text-anchor':(i===d.length-1&&d.length>2)?'end':'middle','font-size':11,fill:css('--ink-3')});t.textContent=p.x}});
 var col=css('--accent');
 if(kind==='bars'){var bw=Math.max(3,Math.min(26,(W-L-R)/d.length-4));mk('line',{x1:L,x2:W-R,y1:Y(0),y2:Y(0),stroke:css('--ink-3'),'stroke-width':1});
  d.forEach(function(p,i){var y0=Y(0),y1=Y(p.v),x=(d.length===1?(L+W-R)/2:L+(i+.5)*(W-L-R)/d.length)-bw/2;mk('rect',{x:x,y:Math.min(y0,y1),width:bw,height:Math.max(1,Math.abs(y1-y0)),rx:3,fill:p.v>=0?css('--good'):css('--bad')})})}
 else{var pts=d.map(function(p,i){return X(i)+','+Y(p.v)}).join(' ');var area=mk('polygon',{points:L+','+Y(lo)+' '+pts+' '+X(d.length-1)+','+Y(lo),fill:col,opacity:.08});
  mk('polyline',{points:pts,fill:'none',stroke:col,'stroke-width':2,'stroke-linejoin':'round','stroke-linecap':'round'});
  var base=el.getAttribute('data-base');if(base!==null&&base!==''){var by=Y(parseFloat(base));if(by>T&&by<H-B){mk('line',{x1:L,x2:W-R,y1:by,y2:by,stroke:css('--ink-3'),'stroke-dasharray':'4 4','stroke-width':1})}}
  var last=d[d.length-1];mk('circle',{cx:X(d.length-1),cy:Y(last.v),r:4,fill:col,stroke:css('--surface'),'stroke-width':2})}
 var cross=mk('line',{x1:0,x2:0,y1:T,y2:H-B,stroke:css('--ink-3'),'stroke-width':1,opacity:0}),dot=mk('circle',{r:5,fill:col,stroke:css('--surface'),'stroke-width':2,opacity:0});
 svg.addEventListener('mousemove',function(ev){var r=svg.getBoundingClientRect(),mx=(ev.clientX-r.left)/r.width*W,i=kind==='bars'?Math.floor((mx-L)/((W-L-R)/d.length)):Math.round((mx-L)/((W-L-R)/Math.max(1,d.length-1)));
  i=Math.max(0,Math.min(d.length-1,i));var p=d[i],x=kind==='bars'?L+(i+.5)*(W-L-R)/d.length:X(i);cross.setAttribute('x1',x);cross.setAttribute('x2',x);cross.setAttribute('opacity',1);dot.setAttribute('cx',x);dot.setAttribute('cy',Y(p.v));dot.setAttribute('opacity',kind==='bars'?0:1);
  tip.style.display='block';tip.style.left=(x/W*r.width)+'px';tip.style.top=(Y(p.v)/H*r.height)+'px';tip.textContent=p.x+'   '+money(p.v)+(p.n?'   ('+p.n+')':'')});
 svg.addEventListener('mouseleave',function(){tip.style.display='none';cross.setAttribute('opacity',0);dot.setAttribute('opacity',0)});
});
})();
"""


ALIAS = {"forward_h4b_native": "forward_h4b", "forward_h4pb_native": "forward_h4pb"}


def dot(strategy: str) -> str:
    strategy = ALIAS.get(strategy, strategy)
    if strategy not in STRATEGY_SLOTS:
        return ""
    i = STRATEGY_SLOTS.index(strategy) + 1
    return f"<span class='dot' style='background:var(--s{i})' aria-hidden='true'></span>"


def pill(text: str, kind: str = "") -> str:
    return f"<span class='pill {kind}'>{text}</span>"


def tag(text: str, kind: str = "") -> str:
    return f"<span class='tag {kind}'>{E(str(text))}</span>"


def kpi(label: str, value: str, sub: str = "", cls: str = "") -> str:
    return f"<div class='kpi'><span>{label}</span><b class='{cls}'>{value}</b>" + (f"<i>{sub}</i>" if sub else "") + "</div>"


def section(title: str, body: str, sub: str = "") -> str:
    return f"<section class='card'><h2>{title}</h2>" + (f"<p class='sub'>{sub}</p>" if sub else "") + body + "</section>"


def chart(kind: str, points: list[dict], label: str, unit: str = "$", base=None, h: int = 220) -> str:
    """kind: 'line' or 'bars'. points: [{x: label, v: number, n: optional note}]. Drawn in the browser with hover; the table below each chart is the text alternative."""
    if len(points) < 2 and kind == "line":
        return "<div class='empty'>Not enough snapshots yet: the line appears after the second equity snapshot.</div>"
    if not points:
        return "<div class='empty'>No closed trades yet.</div>"
    return (f"<div class='chart' data-kind='{kind}' data-h='{h}' data-unit='{E(unit)}' data-label='{E(label)}' data-base='{'' if base is None else base}' "
            f"data-points='{E(json.dumps(points), quote=True)}'></div>")


def page(title: str, subtitle: str, pills: list[str], body: str) -> str:
    return (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{E(title)}</title><style>{CSS}</style></head><body>"
            f"<header class='top'><div class='wrap row'><h1>{E(title)}<small>{subtitle}</small></h1><div class='pills'>{''.join(pills)}<button class='theme' id='themebtn' type='button'>Light / Dark</button></div></div></header>"
            f"<main><div class='wrap'>{body}</div></main><script>{JS}</script></body></html>")
