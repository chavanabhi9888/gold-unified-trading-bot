"""Design system for the static dashboards: tokens, layout, components, and one small dependency-free script (theme toggle, scroll-spy navigation, sortable/filterable tables,
SVG charts with hover tooltips, freshness indicator with auto-reload). No server, no external files, no network requests, no secrets."""

CSS = r"""
:root{color-scheme:light;--bg:#f3f5f8;--surface:#fff;--surface-2:#f7f8fb;--surface-3:#eef1f6;--line:#e1e5ec;--line-2:#cfd5df;--ink:#141821;--ink-2:#444c5c;--ink-3:#6f7889;
--accent:#2563eb;--accent-2:#1d4ed8;--accent-bg:#e8f0fe;--good:#117a47;--good-bg:#e3f5eb;--bad:#bf2d28;--bad-bg:#fdebea;--warn:#8a5a00;--warn-bg:#fff2d1;--info:#0b6a8a;--info-bg:#e2f3f8;
--shadow:0 1px 2px rgba(16,24,40,.05),0 1px 3px rgba(16,24,40,.06);--r:12px;
--s1:#2563eb;--s2:#e8590c;--s3:#0e9f6e;--s4:#d99100;--s5:#d6336c;--s6:#2b8a3e;--s7:#6741d9;--s8:#c92a2a;--s9:#0b7285;--s10:#7048e8}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){color-scheme:dark;--bg:#0c0f14;--surface:#141821;--surface-2:#191e29;--surface-3:#1f2531;--line:#262d3a;--line-2:#323b4b;--ink:#eceff5;--ink-2:#b7bfce;--ink-3:#8791a5;
--accent:#5b9bff;--accent-2:#8bb8ff;--accent-bg:#14233f;--good:#4cc38a;--good-bg:#11291e;--bad:#ff7b72;--bad-bg:#341a1a;--warn:#e3b341;--warn-bg:#33290e;--info:#5ec3e0;--info-bg:#0f2530;
--shadow:0 1px 2px rgba(0,0,0,.4);--s1:#5b9bff;--s2:#ff8a4c;--s3:#34d399;--s4:#f0b429;--s5:#f06595;--s6:#69db7c;--s7:#9b8afb;--s8:#ff8787;--s9:#3bc9db;--s10:#b197fc}}
:root[data-theme=dark]{color-scheme:dark;--bg:#0c0f14;--surface:#141821;--surface-2:#191e29;--surface-3:#1f2531;--line:#262d3a;--line-2:#323b4b;--ink:#eceff5;--ink-2:#b7bfce;--ink-3:#8791a5;
--accent:#5b9bff;--accent-2:#8bb8ff;--accent-bg:#14233f;--good:#4cc38a;--good-bg:#11291e;--bad:#ff7b72;--bad-bg:#341a1a;--warn:#e3b341;--warn-bg:#33290e;--info:#5ec3e0;--info-bg:#0f2530;
--shadow:0 1px 2px rgba(0,0,0,.4);--s1:#5b9bff;--s2:#ff8a4c;--s3:#34d399;--s4:#f0b429;--s5:#f06595;--s6:#69db7c;--s7:#9b8afb;--s8:#ff8787;--s9:#3bc9db;--s10:#b197fc}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%;scroll-behavior:smooth;scroll-padding-top:116px}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 "Segoe UI Variable","Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif;font-variant-numeric:tabular-nums}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:6px}
.skip{position:absolute;left:-999px;top:8px;background:var(--accent);color:#fff;padding:6px 10px;border-radius:6px;z-index:20}.skip:focus{left:8px}
header.top{position:sticky;top:0;z-index:10;background:color-mix(in srgb,var(--surface) 92%,transparent);backdrop-filter:saturate(1.4) blur(8px);border-bottom:1px solid var(--line)}
.wrap{max-width:1320px;margin:0 auto;padding:0 20px}
.bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px 18px;justify-content:space-between;padding:10px 0}
.brand{display:flex;align-items:center;gap:12px;min-width:0}
.logo{width:34px;height:34px;border-radius:9px;background:linear-gradient(135deg,var(--accent),var(--s7));color:#fff;display:grid;place-items:center;font-weight:700;font-size:14px;letter-spacing:.5px;flex:none}
h1{font-size:17px;margin:0;line-height:1.2;font-weight:650}h1 small{display:block;font-size:12px;font-weight:400;color:var(--ink-3);margin-top:2px}
.tools{display:flex;flex-wrap:wrap;align-items:center;gap:8px}
.btn{border:1px solid var(--line-2);background:var(--surface);color:var(--ink-2);border-radius:8px;padding:5px 11px;cursor:pointer;font:inherit;font-size:12.5px}.btn:hover{background:var(--surface-3)}
.fresh{display:inline-flex;align-items:center;gap:7px;border-radius:999px;padding:4px 11px;font-size:12px;background:var(--good-bg);color:var(--good)}
.fresh i{width:8px;height:8px;border-radius:50%;background:currentColor;display:inline-block}.fresh.warn{background:var(--warn-bg);color:var(--warn)}.fresh.bad{background:var(--bad-bg);color:var(--bad)}
nav.sec{border-top:1px solid var(--line);overflow-x:auto;scrollbar-width:thin}
nav.sec .wrap{display:flex;gap:2px}nav.sec a{padding:8px 12px;color:var(--ink-2);font-size:13px;white-space:nowrap;border-bottom:2px solid transparent}
nav.sec a:hover{text-decoration:none;color:var(--ink)}nav.sec a.on{color:var(--accent);border-bottom-color:var(--accent);font-weight:600}
main{padding:20px 0 56px}main,.wrap,.callout>div,.mini{min-width:0}body{overflow-x:hidden}.callout b,.callout p{overflow-wrap:anywhere}
.pills{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 16px}
.pill{max-width:100%;flex-wrap:wrap;display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);background:var(--surface);border-radius:999px;padding:3px 11px;font-size:12px;color:var(--ink-2)}
.pill.good{background:var(--good-bg);color:var(--good);border-color:transparent}.pill.bad{background:var(--bad-bg);color:var(--bad);border-color:transparent}
.pill.warn{background:var(--warn-bg);color:var(--warn);border-color:transparent}.pill.info{background:var(--info-bg);color:var(--info);border-color:transparent}
.callout{display:flex;gap:12px;background:var(--surface);border:1px solid var(--line);border-left:4px solid var(--accent);border-radius:var(--r);padding:12px 16px;margin:0 0 16px;box-shadow:var(--shadow);color:var(--ink-2)}
.callout.good{border-left-color:var(--good)}.callout.warn{border-left-color:var(--warn)}.callout.bad{border-left-color:var(--bad)}.callout b{color:var(--ink)}.callout p{margin:2px 0}
.callout .ic{font-size:18px;line-height:1.3}
.grid{display:grid;gap:14px}.kpis{grid-template-columns:repeat(auto-fit,minmax(176px,1fr));margin:0 0 18px}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);padding:13px 15px;box-shadow:var(--shadow);position:relative;overflow:hidden}
.kpi span{display:block;font-size:11px;letter-spacing:.45px;text-transform:uppercase;color:var(--ink-3);font-weight:600}
.kpi b{display:block;font-size:23px;margin-top:3px;line-height:1.2;font-weight:650}.kpi i{display:block;font-style:normal;font-size:12px;color:var(--ink-3);margin-top:2px}
.pos{color:var(--good)}.neg{color:var(--bad)}.muted{color:var(--ink-3)}
section.card{background:var(--surface);border:1px solid var(--line);border-radius:var(--r);padding:16px 18px;margin:0 0 18px;box-shadow:var(--shadow)}
section.card>header{display:flex;flex-wrap:wrap;gap:6px 14px;align-items:baseline;justify-content:space-between;margin:0 0 10px}
section.card h2{font-size:15.5px;margin:0;font-weight:650}section.card p.sub{margin:2px 0 0;font-size:12.5px;color:var(--ink-3);flex-basis:100%}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr));gap:18px;margin:0 0 18px}.two>section.card{margin:0}
.tools-row{display:flex;gap:8px;margin:0 0 8px}
input.filter{border:1px solid var(--line-2);background:var(--surface-2);color:var(--ink);border-radius:8px;padding:5px 10px;font:inherit;font-size:12.5px;min-width:200px}
.scroll{overflow:auto;border:1px solid var(--line);border-radius:9px;max-height:520px}
table{border-collapse:collapse;width:100%;font-size:13px}caption{text-align:left;color:var(--ink-3);font-size:12px;padding:0 0 6px}
th,td{padding:7px 11px;text-align:left;border-bottom:1px solid var(--line);white-space:nowrap}
td.wrapcell{white-space:normal;min-width:240px;max-width:560px}
th{position:sticky;top:0;background:var(--surface-3);color:var(--ink-2);font-weight:600;font-size:12px;cursor:pointer;user-select:none;z-index:1}
th[aria-sort=ascending]::after{content:" \25B2";font-size:9px}th[aria-sort=descending]::after{content:" \25BC";font-size:9px}
tbody tr:hover{background:var(--surface-2)}tr:last-child td{border-bottom:0}
td.num,th.num{text-align:right}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px;vertical-align:baseline}
.tag{display:inline-block;border-radius:6px;padding:1px 8px;font-size:11.5px;background:var(--surface-3);border:1px solid var(--line);color:var(--ink-2);font-weight:550}
.tag.good{background:var(--good-bg);color:var(--good);border-color:transparent}.tag.bad{background:var(--bad-bg);color:var(--bad);border-color:transparent}
.tag.warn{background:var(--warn-bg);color:var(--warn);border-color:transparent}.tag.info{background:var(--info-bg);color:var(--info);border-color:transparent}
details.trade{border:1px solid var(--line);border-radius:10px;margin:7px 0;background:var(--surface)}
details.trade>summary{cursor:pointer;padding:9px 13px;list-style:none;display:flex;flex-wrap:wrap;gap:6px 16px;align-items:center}
details.trade>summary::-webkit-details-marker{display:none}details.trade[open]>summary{border-bottom:1px solid var(--line);background:var(--surface-2);border-radius:10px 10px 0 0}
details.trade .body{padding:8px 15px 12px;color:var(--ink-2)}details.trade .body p{margin:6px 0}
.chart{position:relative;width:100%}.chart svg{display:block;width:100%;height:auto}
.tip{position:absolute;pointer-events:none;background:var(--ink);color:var(--surface);border-radius:8px;padding:5px 9px;font-size:12px;white-space:nowrap;transform:translate(-50%,-125%);display:none;z-index:3}
.empty{border:1px dashed var(--line-2);border-radius:10px;padding:20px;text-align:center;color:var(--ink-3);background:var(--surface-2)}
code{background:var(--surface-3);border:1px solid var(--line);border-radius:5px;padding:1px 6px;font-size:12px;font-family:Consolas,"Cascadia Mono",monospace}
.cards3{margin:0 0 18px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:12px}
.mini{border:1px solid var(--line);border-radius:10px;padding:11px 13px;background:var(--surface-2)}
.mini h3{margin:0 0 6px;font-size:13.5px;display:flex;align-items:center;gap:6px;flex-wrap:wrap}.mini dl{margin:0;display:grid;grid-template-columns:auto 1fr;gap:3px 12px;font-size:12.5px}
.mini dt{color:var(--ink-3)}.mini dd{margin:0;color:var(--ink);overflow-wrap:anywhere}
ol.timeline{list-style:none;margin:0;padding:0 0 0 4px;border-left:2px solid var(--line)}
ol.timeline li{position:relative;padding:0 0 14px 18px}ol.timeline li::before{content:"";position:absolute;left:-7px;top:5px;width:10px;height:10px;border-radius:50%;background:var(--accent);border:2px solid var(--surface)}
ol.timeline time{font-size:12px;color:var(--ink-3);display:block}ol.timeline b{display:block;color:var(--ink)}ol.timeline span{color:var(--ink-2);font-size:13px}
footer.foot{color:var(--ink-3);font-size:12px;border-top:1px solid var(--line);padding:16px 0 30px}
@media (max-width:700px){.wrap{padding:0 12px}.kpi b{font-size:20px}h1{font-size:15px}input.filter{min-width:0;width:100%}}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
@media print{header.top,nav.sec,.tools-row,.btn{display:none!important}body{background:#fff}section.card,.kpi{box-shadow:none;break-inside:avoid}.scroll{max-height:none;overflow:visible}}
"""

JS = r"""
(function(){
var root=document.documentElement,$=function(s,c){return Array.prototype.slice.call((c||document).querySelectorAll(s))};
function css(n){return getComputedStyle(root).getPropertyValue(n).trim()}
/* theme */
try{var t=localStorage.getItem('gu-theme');if(t)root.setAttribute('data-theme',t)}catch(e){}
var tb=document.getElementById('themebtn');
if(tb)tb.onclick=function(){var d=root.getAttribute('data-theme')==='dark'||(!root.getAttribute('data-theme')&&matchMedia('(prefers-color-scheme:dark)').matches);var n=d?'light':'dark';root.setAttribute('data-theme',n);try{localStorage.setItem('gu-theme',n)}catch(e){}draw()};
/* freshness + auto reload */
var fr=document.getElementById('fresh');
if(fr){var gen=Date.parse(fr.getAttribute('data-generated')),warn=+fr.getAttribute('data-warn-min')||30,txt=fr.querySelector('b');
 function age(){var m=Math.max(0,Math.round((Date.now()-gen)/60000));var s=m<1?'just now':m<60?m+' min ago':Math.floor(m/60)+' h '+(m%60)+' min ago';txt.textContent=s;
  fr.className='fresh'+(m>warn*3?' bad':m>warn?' warn':'');fr.title=m>warn?'This page is only rebuilt by its scheduled report job, so it can be older than the live system. Rebuild: '+(fr.getAttribute('data-cmd')||''):'Page is recent'}
 age();setInterval(age,30000);var ar=+fr.getAttribute('data-reload-min');if(ar>0)setTimeout(function(){location.reload()},ar*60000)}
/* scroll spy */
var links=$('nav.sec a'),secs=links.map(function(a){return document.getElementById(a.getAttribute('href').slice(1))});
function spy(){var y=window.scrollY+140,cur=0;secs.forEach(function(s,i){if(s&&s.offsetTop<=y)cur=i});links.forEach(function(a,i){a.classList.toggle('on',i===cur)})}
if(links.length){window.addEventListener('scroll',spy,{passive:true});spy()}
/* tables: sort + filter */
function val(td){var v=td.getAttribute('data-v');if(v===null)v=td.textContent.trim();var n=parseFloat(v.replace(/[$,%\s+]/g,''));return isNaN(n)?v.toLowerCase():n}
$('table[data-sort]').forEach(function(tb){var ths=$('th',tb);ths.forEach(function(th,ci){th.setAttribute('tabindex','0');
 function go(){var asc=th.getAttribute('aria-sort')!=='ascending';ths.forEach(function(o){o.removeAttribute('aria-sort')});th.setAttribute('aria-sort',asc?'ascending':'descending');
  var body=tb.tBodies[0],rows=Array.prototype.slice.call(body.rows);rows.sort(function(a,b){var x=val(a.cells[ci]),y=val(b.cells[ci]);return (x<y?-1:x>y?1:0)*(asc?1:-1)});rows.forEach(function(r){body.appendChild(r)})}
 th.onclick=go;th.onkeydown=function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();go()}}})});
$('input.filter').forEach(function(inp){var tb=document.getElementById(inp.getAttribute('data-for'));if(!tb)return;inp.oninput=function(){var q=inp.value.toLowerCase();$('tbody tr',tb).forEach(function(r){r.style.display=r.textContent.toLowerCase().indexOf(q)<0?'none':''})}});
/* charts */
function money(v,u){u=u===undefined?'$':u;return (v<0?'-':'')+u+Math.abs(v).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}
function draw(){$('.chart[data-kind]').forEach(function(el){el.innerHTML='';chart(el)})}
function chart(el){var d=JSON.parse(el.getAttribute('data-points')),kind=el.getAttribute('data-kind'),unit=el.getAttribute('data-unit'),W=820,H=(+el.getAttribute('data-h'))||230,ns='http://www.w3.org/2000/svg';
 var hb=kind==='hbars',L=hb?200:62,R=14,T=10,B=hb?10:26,svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 '+W+' '+(hb?Math.max(60,d.length*28+20):H));svg.setAttribute('role','img');svg.setAttribute('aria-label',el.getAttribute('data-label')||'chart');el.appendChild(svg);
 var tip=document.createElement('div');tip.className='tip';el.appendChild(tip);var HH=hb?Math.max(60,d.length*28+20):H;
 function mk(n,a,p){var e=document.createElementNS(ns,n);for(var k in a)e.setAttribute(k,a[k]);(p||svg).appendChild(e);return e}
 function fmt(v){return unit==='$'?money(v):unit==='n'?String(Math.round(v)):v.toLocaleString(undefined,{maximumFractionDigits:2})+(unit||'')}
 var vals=d.map(function(p){return p.v});
 if(hb){var mx=Math.max.apply(null,vals.concat([1]));d.forEach(function(p,i){var y=T+i*28,w=(W-L-R-40)*p.v/mx;var lb=mk('text',{x:L-8,y:y+15,'text-anchor':'end','font-size':12,fill:css('--ink-2')});lb.textContent=p.x.length>34?p.x.slice(0,33)+'…':p.x;
  mk('rect',{x:L,y:y+3,width:Math.max(2,w),height:16,rx:4,fill:css(p.c||'--accent')});var vt=mk('text',{x:L+Math.max(2,w)+6,y:y+15,'font-size':12,fill:css('--ink-2')});vt.textContent=fmt(p.v);
  var h=mk('rect',{x:0,y:y,width:W,height:26,fill:'transparent'});h.addEventListener('mousemove',function(){tip.style.display='block';tip.style.left='50%';tip.style.top=(y/HH*svg.getBoundingClientRect().height)+'px';tip.textContent=p.x+': '+fmt(p.v)});h.addEventListener('mouseleave',function(){tip.style.display='none'})});return}
 var lo=Math.min.apply(null,vals.concat(kind==='bars'?[0]:[])),hi=Math.max.apply(null,vals.concat(kind==='bars'?[0]:[]));var mid=(hi+lo)/2,span=Math.max(1,Math.abs(mid)*.004);if(hi-lo<span){hi=mid+span/2;lo=mid-span/2}var pad=(hi-lo)*.1;lo-=pad;hi+=pad;
 function Y(v){return T+(hi-v)/(hi-lo)*(H-T-B)}function X(i){return d.length===1?(L+W-R)/2:L+i*(W-L-R)/(d.length-1)}
 for(var g=0;g<=4;g++){var v=lo+(hi-lo)*g/4,y=Y(v);mk('line',{x1:L,x2:W-R,y1:y,y2:y,stroke:css('--line'),'stroke-width':1});var tx=mk('text',{x:L-8,y:y+4,'text-anchor':'end','font-size':11,fill:css('--ink-3')});tx.textContent=unit==='$'?money(v).replace(/\.\d+$/,''):fmt(v)}
 var step=Math.max(1,Math.ceil(d.length/6));d.forEach(function(p,i){if(i%step===0||i===d.length-1){var t=mk('text',{x:kind==='bars'?L+(i+.5)*(W-L-R)/d.length:X(i),y:H-8,'text-anchor':(i===d.length-1&&d.length>2&&kind!=='bars')?'end':'middle','font-size':11,fill:css('--ink-3')});t.textContent=p.x}});
 var col=css('--accent');
 if(kind==='bars'){var bw=Math.max(3,Math.min(28,(W-L-R)/d.length-4));mk('line',{x1:L,x2:W-R,y1:Y(0),y2:Y(0),stroke:css('--ink-3'),'stroke-width':1});
  d.forEach(function(p,i){var y0=Y(0),y1=Y(p.v),x=L+(i+.5)*(W-L-R)/d.length-bw/2;mk('rect',{x:x,y:Math.min(y0,y1),width:bw,height:Math.max(1,Math.abs(y1-y0)),rx:3,fill:p.v>=0?css('--good'):css('--bad')})})}
 else{var pts=d.map(function(p,i){return X(i)+','+Y(p.v)}).join(' ');mk('polygon',{points:L+','+Y(lo)+' '+pts+' '+X(d.length-1)+','+Y(lo),fill:col,opacity:.1});
  mk('polyline',{points:pts,fill:'none',stroke:col,'stroke-width':2.2,'stroke-linejoin':'round','stroke-linecap':'round'});
  var base=el.getAttribute('data-base');if(base){var by=Y(parseFloat(base));if(by>T&&by<H-B)mk('line',{x1:L,x2:W-R,y1:by,y2:by,stroke:css('--ink-3'),'stroke-dasharray':'4 4','stroke-width':1})}
  var last=d[d.length-1];mk('circle',{cx:X(d.length-1),cy:Y(last.v),r:4.5,fill:col,stroke:css('--surface'),'stroke-width':2})}
 var cross=mk('line',{x1:0,x2:0,y1:T,y2:H-B,stroke:css('--ink-3'),'stroke-width':1,opacity:0}),dot=mk('circle',{r:5,fill:col,stroke:css('--surface'),'stroke-width':2,opacity:0});
 svg.addEventListener('mousemove',function(ev){var r=svg.getBoundingClientRect(),mx=(ev.clientX-r.left)/r.width*W,i=kind==='bars'?Math.floor((mx-L)/((W-L-R)/d.length)):Math.round((mx-L)/((W-L-R)/Math.max(1,d.length-1)));
  i=Math.max(0,Math.min(d.length-1,i));var p=d[i],x=kind==='bars'?L+(i+.5)*(W-L-R)/d.length:X(i);cross.setAttribute('x1',x);cross.setAttribute('x2',x);cross.setAttribute('opacity',1);dot.setAttribute('cx',x);dot.setAttribute('cy',Y(p.v));dot.setAttribute('opacity',kind==='bars'?0:1);
  tip.style.display='block';tip.style.left=(x/W*r.width)+'px';tip.style.top=(Y(p.v)/H*r.height)+'px';tip.textContent=p.x+'   '+fmt(p.v)+(p.n?'   ('+p.n+')':'')});
 svg.addEventListener('mouseleave',function(){tip.style.display='none';cross.setAttribute('opacity',0);dot.setAttribute('opacity',0)})}
draw();
$('[data-copy]').forEach(function(b){b.onclick=function(){try{navigator.clipboard.writeText(b.getAttribute('data-copy'));var o=b.textContent;b.textContent='Copied';setTimeout(function(){b.textContent=o},1200)}catch(e){}}});
})();
"""
