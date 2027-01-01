# -*- coding: utf-8 -*-
"""MANMIN 리포트 공용 — 월별 성장 추이 패널(차트·비교표·제목검색) 생성기.
   블로그(build_month.py)·유튜브(youtube/build_youtube.py)·웹(web/build_web.py)이 함께 사용한다.
   밝은 배경 공통 스타일(base_css)과 차트 함수(CHART_JS)의 원본도 이 파일 하나다(2027-01-01).
   외부 라이브러리 없이 인라인 SVG + 순수 JS로 렌더링하며,
   데이터는 HTML 안에 직접 삽입한다(file:// 로 열어도 동작하도록 fetch 미사용)."""
import json, re

def to_num(x):
    """'3,241' -> 3241.0 / None 처리"""
    if x is None: return None
    s = str(x).strip().replace(",", "").replace("+", "").replace("%", "")
    if s in ("", "nan", "-", "—"): return None
    try: return float(s)
    except Exception: return None

def dur_to_sec(x):
    """'2m 44s' / '17s' / '1:22' -> 초"""
    if x is None: return None
    s = str(x).strip()
    if s in ("", "nan", "-"): return None
    if ":" in s:
        p = [to_num(v) or 0 for v in s.split(":")]
        return p[0]*60 + p[1] if len(p) == 2 else p[0]*3600 + p[1]*60 + p[2]
    sec = 0.0; hit = False
    for v, u in re.findall(r"(\d+(?:\.\d+)?)\s*([hms])", s):
        hit = True
        sec += float(v) * {"h": 3600, "m": 60, "s": 1}[u]
    return sec if hit else to_num(s)

def base_css(acc, fill, fill2, kpi_cols):
    """세 리포트 공통 밝은 배경 스타일(머리 포함). acc=글자·단추 강조색, fill=최근 월 막대, fill2=이전 월 막대"""
    s = BASE_CSS + HERO_CSS
    for k, v in (("__ACC__", acc), ("__FILL__", fill), ("__FILL2__", fill2), ("__KC__", str(kpi_cols))):
        s = s.replace(k, v)
    return s

# ---------- 머리(만민웹 도구와 같은 구조, 2027-01-01) ----------
# 눈썹글 · 큰 제목 · 부제와 각인 | 오른쪽 기준 정보 | 아래 탭. 색: g1→g2→g3 그라데이션, lt=밝은 글자, tab=지금 탭
HERO_PAL = {
    "blog": ("#17120a", "#4f3b19", "#80602a", "#f1cd7c", "#8f6c30"),
    "yt":   ("#1f0a0c", "#5c1518", "#98252a", "#fbc4c4", "#b3302f"),
    "web":  ("#0f1a2e", "#1b3150", "#2d5186", "#c2d9f7", "#4375b7"),
}
HERO_CSS = """
 header.mh{display:block;margin:0;padding:0;border:0;border-radius:0;color:#fff;background:linear-gradient(135deg,var(--g1) 0%,var(--g2) 50%,var(--g3) 100%);box-shadow:0 2px 20px rgba(15,26,46,.28)}
 .mh-in,.mh-tabs{max-width:1180px;margin:0 auto;padding:20px 16px 16px;display:flex;justify-content:space-between;gap:20px}
 .mh-eye{font-size:11px;font-weight:600;opacity:.78;letter-spacing:.15em;line-height:16px;text-transform:uppercase;margin-bottom:6px}
 .mh h1{font-size:26px;font-weight:900;letter-spacing:.02em;line-height:1.2;color:#fff;margin:0}
 .mh-sub{font-size:12px;line-height:18px;margin-top:8px}
 .mh-sub b{font-family:Orbitron,Pretendard,'Malgun Gothic',sans-serif;font-weight:900;letter-spacing:.06em;color:var(--lt);margin-left:6px;white-space:nowrap}
 .mh-r{text-align:right;font-size:11px;line-height:16px;color:rgba(255,255,255,.88);flex-shrink:0}
 .mh .period{font-size:13px;font-weight:700;line-height:19px;color:#fff;border:0;border-radius:0;padding:0;background:none}
 .mh-r em{display:block;font-style:normal;color:var(--lt);margin-top:4px}
 .mh-tabs{padding:4px 16px 0;justify-content:flex-start;gap:0;overflow-x:auto;scrollbar-width:none}
 .mh-tabs::-webkit-scrollbar{display:none}
 .mh-tabs a,.mh-tabs button{font-family:inherit;font-size:13px;font-weight:700;line-height:19px;color:rgba(255,255,255,.85);background:none;border:0;border-bottom:3px solid transparent;border-radius:0;padding:11px 16px;white-space:nowrap;text-decoration:none;cursor:pointer}
 .mh-tabs a:hover,.mh-tabs button:hover{color:#fff;background:rgba(255,255,255,.08)}
 .mh-tabs a.on{color:#fff;background:var(--tab);border-bottom-color:var(--lt);cursor:default}
 .mh-tabs i{font-style:normal} .mh-tabs .end{margin-left:auto} .mh-tabs [hidden]{display:none}
 .mh-tabs :focus-visible{outline:2px solid #fff;outline-offset:-3px}
 @media(max-width:768px){.mh-in{display:block;padding:16px 16px 10px}.mh h1{font-size:19px;letter-spacing:0;word-break:keep-all}.mh-sub .by,.mh-r span{display:none}.mh-sub b{display:block;margin:2px 0 0}
  .mh-r{text-align:left;margin-top:8px}.mh .period{display:inline;font-size:12px}.mh-r em{display:inline;margin-left:8px}
  .mh-tabs{padding:2px 8px 0}.mh-tabs a,.mh-tabs button{padding:11px 8px;font-size:12px}.mh-tabs i{display:none}}
 @media print{header.mh{-webkit-print-color-adjust:exact;print-color-adjust:exact}.mh-tabs{display:none}}
"""

def hero(pal, eye, h1, sub, period, info=(), note="", tabs=(), end="", pid=""):
    """공통 머리 HTML. period=오른쪽 첫 줄(class=period 는 유튜브 잠정 판정이 읽으므로 유지),
    info=그 아래 줄들, note=[ ] 강조 줄, tabs=(아이콘, 이름, 주소 또는 None=지금 화면), end=탭 오른쪽 끝 HTML"""
    st = ";".join(k + ":" + v for k, v in zip(("--g1", "--g2", "--g3", "--lt", "--tab"), HERO_PAL[pal]))
    t = ""
    for ic, name, href in tabs:
        if href is None: t += '<a class="on" aria-current="page"><i>' + ic + ' </i>' + name + '</a>'
        else: t += '<a href="' + href + '"' + (' target="_blank" rel="noopener"' if href.startswith("http") else '') + '><i>' + ic + ' </i>' + name + '</a>'
    return ('<header class="mh" style="' + st + '"><div class="mh-in"><div><div class="mh-eye">' + eye + '</div>\n'
            ' <h1>' + h1 + '</h1>\n <div class="mh-sub">' + sub + '<span class="by"> · 건축사 김만민(#20072)</span> <b>MANMIN · REPORT</b></div></div>\n'
            ' <div class="mh-r"><div class="period"' + (' id="' + pid + '"' if pid else '') + '>' + period + '</div>'
            '<span>' + '<br>'.join(info) + '</span>' + ('<em>[' + note + ']</em>' if note else '') + '</div></div>\n'
            ' <nav class="mh-tabs" aria-label="리포트 이동">' + t + end + '</nav></header>\n')

def month_span(months):
    """['2026-06', ...] → ('2026년 12월 기준', '2026.06 ~ 2026.12 · 7개월 색인')"""
    if not months: return "", ""
    a, b = min(months), max(months)
    return b[:4] + "년 " + str(int(b[5:])) + "월 기준", a.replace("-", ".") + " ~ " + b.replace("-", ".") + " · " + str(len(months)) + "개월 색인"

def channel_tabs(now, root):
    """세 리포트 첫 화면 탭. now=blog/yt/web, root=저장소 첫 화면까지의 상대 경로"""
    return [(ic, n, None if k == now else root + u) for k, ic, n, u in (
        ("blog", "📝", "네이버 블로그", "index.html"), ("yt", "▶", "유튜브", "youtube/index.html"), ("web", "🛠", "엔지니어링 웹", "web/index.html"))]

BASE_CSS = """
 :root{--bg:#EEF2F7;--panel:#FFFFFF;--panel2:#F4F7FB;--line:#D9E0EA;--line2:#EDF1F6;--ink:#16233A;--muted:#56647A;--navy:#17305C;
  --acc:__ACC__;--gold:__ACC__;--fill:__FILL__;--fill2:__FILL2__;--up:#00700F;--dn:#C02A2B}
 *{box-sizing:border-box;margin:0;padding:0}
 body{background:var(--bg);color:var(--ink);font-family:'Malgun Gothic','Apple SD Gothic Neo','Noto Sans KR',system-ui,sans-serif;line-height:1.5;-webkit-text-size-adjust:100%}
 .wrap{max-width:1180px;margin:0 auto;padding:16px 16px 48px}
 h1{font-size:21px;font-weight:800;letter-spacing:-.5px}
 .kpis{display:grid;grid-template-columns:repeat(__KC__,1fr);gap:12px;margin:14px 0}
 .kpi,.card,.trend{background:var(--panel);border:1px solid var(--line);border-radius:12px;box-shadow:0 1px 2px rgba(23,48,92,.05);min-width:0}
 .kpi{padding:13px 16px}
 .kpi .k{color:var(--muted);font-size:12px} .kpi .v{font-size:25px;font-weight:800;line-height:1.3;overflow-wrap:anywhere}
 .kpi .d{color:var(--muted);font-size:12px}
 .up{color:var(--up);font-weight:700} .dn{color:var(--dn);font-weight:700} .fl{color:var(--muted)}
 .card{padding:14px 16px;margin-bottom:12px}
 .card h2{font-size:15px;font-weight:700;color:var(--navy);display:flex;align-items:center;gap:8px;margin-bottom:8px}
 .card h2 .dot{width:9px;height:9px;border-radius:2px;flex:none;background:var(--fill)} .card h2 .cnt{color:var(--muted);font-size:11.5px;font-weight:500}
 table{width:100%;border-collapse:collapse;font-size:12.5px}
 th{text-align:left;color:var(--muted);font-weight:600;font-size:11.5px;border-bottom:1px solid var(--line);padding:6px 8px}
 td{border-bottom:1px solid var(--line2);padding:8px} td.nm{font-weight:600;min-width:120px;overflow-wrap:anywhere}
 td.kv b,td.num b{color:var(--acc)} td.nt{color:var(--muted);font-size:11.5px}
 td.num{text-align:right;font-variant-numeric:tabular-nums}
 td.dl a{color:var(--acc);text-decoration:none;font-size:11.5px;border:1px solid var(--line);border-radius:6px;padding:3px 8px;white-space:nowrap;margin-right:4px}
 td.dl a:hover{border-color:var(--acc)}
 footer{color:var(--muted);font-size:11.5px;text-align:center;margin-top:24px;border-top:1px solid var(--line);padding-top:16px}
 footer a{color:var(--acc);text-decoration:none}
 .lead{background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--fill);border-radius:12px;padding:12px 16px;font-size:13.5px}
 .mgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px;margin-top:12px}
 .mcard{display:block;background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--fill);border-radius:12px;padding:14px 18px;text-decoration:none;color:var(--ink)}
 .mcard:hover{border-color:var(--acc)}
 .mcard .mv{font-size:24px;font-weight:800;letter-spacing:-.5px}
 .mcard .mk{color:var(--muted);font-size:12px} .mcard .go{color:var(--acc);font-size:12px;margin-top:8px}
 @media(max-width:860px){.kpis{grid-template-columns:repeat(2,1fr)}.kpis.odd .kpi:first-child{grid-column:1/-1}td.nt{display:none}}
"""

CSS = """
<style>
 .trend{padding:14px 16px;margin-top:12px}
 .trend h2{font-size:15px;font-weight:700;color:var(--navy)}
 .trend .th{display:flex;align-items:flex-start;justify-content:space-between;flex-wrap:wrap;gap:10px;margin-bottom:10px}
 .trend .hint{color:var(--muted);font-size:12px}
 .mtabs,.rtabs{display:flex;gap:6px;flex-wrap:wrap}
 .mtabs button,.rtabs button{font-family:inherit;font-size:12px;font-weight:600;color:var(--muted);background:#fff;border:1px solid var(--line);border-radius:7px;padding:5px 10px;cursor:pointer}
 .mtabs button.on{color:#fff;background:var(--acc);border-color:var(--acc)}
 .rtabs button.on{color:#fff;background:var(--navy);border-color:var(--navy)}
 .rtabs button:disabled{opacity:.45;cursor:not-allowed}
 .chartbox{margin-top:12px} .chartbox svg,.ch svg{display:block;max-width:100%} .chartbox text,.ch text{font-family:inherit}
 .foot{color:var(--muted);font-size:12px}
 #mmtip{position:fixed;left:0;top:0;pointer-events:none;background:var(--navy);color:#fff;font-size:12px;line-height:1.5;padding:6px 10px;border-radius:7px;opacity:0;z-index:40;white-space:pre}
 .ttab{margin-top:10px} .ttab td{padding:6px 8px} .ttab td.v{font-weight:700;font-variant-numeric:tabular-nums}
 .ttab .hb{height:8px;border-radius:3px;background:var(--fill2)} .ttab tr:first-child .hb{background:var(--fill)}
 .srch{margin-top:14px;border-top:1px solid var(--line);padding-top:12px}
 .srch input{width:100%;background:var(--panel2);border:1px solid var(--line);border-radius:9px;color:var(--ink);font-size:13px;padding:9px 12px;font-family:inherit}
 .srch input:focus{outline:2px solid var(--acc);outline-offset:-1px}
 .srch .rs{margin-top:8px;max-height:340px;overflow-y:auto}
 .srch .row{display:flex;align-items:center;gap:10px;padding:7px 4px;border-bottom:1px solid var(--line2)}
 .srch .row .t{flex:1;font-size:12.5px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 .srch .row .t span{color:var(--muted);font-size:11px}
 .srch .row .n{color:var(--acc);font-weight:700;font-size:12.5px;flex:none}
 .srch .row .sp{flex:none;display:flex;align-items:flex-end;gap:2px;height:20px}
 .srch .row .sp i{width:6px;background:var(--fill);border-radius:1px;display:block}
 .srch .msg{color:var(--muted);font-size:12px;padding:8px 4px}
 @media(max-width:640px){.trend{padding:14px 12px}.ttab td.b,.ttab th.b{display:none}}
</style>"""

# 차트 공통 함수(MMC). 눈금은 1·2·2.5·5 단위, 도움말은 마우스와 손가락 모두 동작한다.
CHART_JS = r"""
<div id="mmtip"></div>
<script>
var MMC=(function(){
 function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
 function fmt(v,f){ if(v==null) return '—';
  if(f=='pct') return (Math.round(v*10)/10)+'%';
  if(f=='dur'){var s=Math.round(Math.abs(v)),g=v<0?'-':'';return g+(s>=60?Math.floor(s/60)+'분'+(s%60?' '+s%60+'초':''):s+'초');}
  if(f=='f1') return (Math.round(v*10)/10).toLocaleString();
  if(f=='f2') return (Math.round(v*100)/100).toLocaleString();
  return Math.round(v).toLocaleString(); }
 function lab(m){var k=+m.slice(5);return (k==1?m.slice(2,4)+'년 ':'')+k+'월';}
 function step(r,f){
  if(f=='dur'){var q=[10,15,30,60,120,300,600,1800,3600];for(var i=0;i<q.length;i++)if(q[i]>=r)return q[i];return Math.ceil(r/3600)*3600;}
  var p=Math.pow(10,Math.floor(Math.log10(r))),s=[1,2,2.5,5,10],o=10*p;
  for(var j=0;j<s.length;j++)if(s[j]*p>=r*0.9999){o=s[j]*p;break;}
  return (f=='int'||!f)?Math.max(1,Math.ceil(o)):o; }
 function T(x,y,t,a,s,c,w){return '<text x="'+x+'" y="'+y+'" text-anchor="'+(a||'middle')+'" font-size="'+(s||12)+'" fill="'+(c||'var(--muted)')+'" font-weight="'+(w||400)+'">'+esc(t)+'</text>';}
 function up(x,y,w,h,c){var r=Math.min(4,h);return '<path d="M'+x+','+(y+h)+'V'+(y+r)+'q0,'+(-r)+' '+r+','+(-r)+'h'+(w-2*r)+'q'+r+',0 '+r+','+r+'V'+(y+h)+'z" fill="'+c+'"/>';}
 function rt(x,y,w,h,c){var r=Math.min(4,w);return '<path d="M'+x+','+y+'h'+(w-r)+'q'+r+',0 '+r+','+r+'v'+(h-2*r)+'q0,'+r+' '+(-r)+','+r+'h'+(-(w-r))+'z" fill="'+c+'"/>';}
 function hit(x,y,w,h,t){return '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="transparent" data-tip="'+esc(t)+'"/>';}
 function svg(el,W,H,g,name){el.innerHTML='<svg role="img" aria-label="'+esc(name||'')+'" width="'+W+'" height="'+H+'" viewBox="0 0 '+W+' '+H+'">'+g+'</svg>';}
 function sg(v,f){return (v>=0?'+':'−')+fmt(Math.abs(v),f);}
 /* 전월 대비: 비율 지표(pct)는 %p, 나머지는 %. 전월이 0 이하이거나 값이 없으면 계산하지 않는다 */
 function chg(a,b,f){ if(a==null||b==null) return null;
  var d=f=='pct'?a-b:(b>0?(a-b)/b*100:null); if(d==null) return null;
  d=Math.round(d*10)/10; return {d:d,s:(d>0?'+':d<0?'−':'')+Math.abs(d).toFixed(1)+(f=='pct'?'%p':'%'),c:d>0?'up':d<0?'dn':'fl'}; }
 /* 월별 막대. o={ms,vs,f,goal:[값,문구],note:{월:문구},prev:첫 막대의 전월 값,name} */
 function cols(el,o){ var W=Math.max(el.clientWidth,240),H=270,t=28,b=46,r=6,f=o.f,ms=o.ms,vs=o.vs;
  var ok=vs.filter(function(v){return v!=null;}),hi=Math.max.apply(null,ok.concat([0,o.goal?o.goal[0]:0])),lo=Math.min.apply(null,ok.concat([0]));
  if(hi===lo)hi=lo+1;
  var s=step((hi-lo)/4,f),n1=Math.ceil(hi/s-1e-9),n0=Math.floor(lo/s+1e-9),ticks=[],i;
  for(i=n0;i<=n1;i++)ticks.push(i*s);
  var l=Math.max.apply(null,ticks.map(function(v){return fmt(v,f).length;}))*6.6+14,iw=W-l-r,ih=H-t-b;
  var Y=function(v){return t+ih-(v-n0*s)/((n1-n0)*s)*ih;},st=iw/ms.length,bw=Math.min(56,st*.58),g='';
  ticks.forEach(function(v){g+='<line x1="'+l+'" x2="'+(W-r)+'" y1="'+Y(v)+'" y2="'+Y(v)+'" stroke="'+(v?'#E6EBF2':'#9AA7B8')+'"/>'+T(l-7,Y(v)+4,fmt(v,f),'end',11);});
  var wide=st>=50,small=st<36;
  ms.forEach(function(m,i){var v=vs[i],cx=l+st*(i+.5),last=i==ms.length-1,nt=o.note&&o.note[m];
   g+=T(cx,H-b+18,(small?String(+m.slice(5)):lab(m))+(nt?'*':''),'middle',12,'var(--ink)',last?700:400);
   if(v==null){g+=T(cx,Y(0)-7,'없음','middle',11);return;}
   var p=chg(v,i?vs[i-1]:o.prev,f),y=Math.min(Y(v),Y(0)),h=Math.max(Math.abs(Y(v)-Y(0)),1),c=last?'var(--fill)':'var(--fill2)';
   g+=v>=0?up(cx-bw/2,y,bw,h,c):'<rect x="'+(cx-bw/2)+'" y="'+y+'" width="'+bw+'" height="'+h+'" fill="'+c+'"/>';
   var tx=fmt(v,f),fs=last?14:12;if(tx.length*fs*.6>st-2)fs=10;
   if(tx.length*fs*.6<=st+2||last)g+=T(cx,(v>=0?y-7:y+h+13),tx,'middle',fs,'var(--ink)',700);
   if(p&&wide)g+=T(cx,H-b+35,p.s,'middle',11,p.d>0?'var(--up)':p.d<0?'var(--dn)':'var(--muted)',600);
   g+=hit(l+st*i,0,st,H,m.replace('-','.')+'  '+tx+(p?'\n전월 대비 '+p.s+(f=='pct'?'':' ('+sg(v-(i?vs[i-1]:o.prev),f)+')'):'')+(nt?'\n'+nt:''));});
  if(o.goal){var gy=Y(o.goal[0]);g+='<line x1="'+l+'" x2="'+(W-r)+'" y1="'+gy+'" y2="'+gy+'" stroke="var(--navy)" stroke-dasharray="5 4" stroke-width="1.5" pointer-events="none"/>'+T(l+6,gy-7,o.goal[1],'start',11.5,'var(--navy)',700);}
  svg(el,W,H,g,o.name); }
 var tip=document.getElementById('mmtip');
 function show(e){var q=e.target.closest&&e.target.closest('[data-tip]');if(!q){tip.style.opacity=0;return;}
  tip.textContent=q.getAttribute('data-tip');tip.style.opacity=1;
  tip.style.left=Math.max(4,Math.min(e.clientX+14,innerWidth-tip.offsetWidth-8))+'px';
  tip.style.top=Math.max(4,e.clientY-tip.offsetHeight-10)+'px';}
 addEventListener('pointermove',show);addEventListener('pointerdown',show);
 addEventListener('scroll',function(){tip.style.opacity=0;},{passive:true});
 return {esc:esc,fmt:fmt,lab:lab,step:step,T:T,up:up,rt:rt,hit:hit,svg:svg,sg:sg,chg:chg,cols:cols};
})();
</script>"""

def js_data(obj):
    """HTML 안에 안전하게 넣는 JSON"""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

def panel_html(payload, title, hint, item_label, item_unit="조회수를"):
    """payload = {metrics:[{k,l,f}], months:[...], series:{k:{month:val}},
                  items:[{t:제목, v:{month:수치}}],
                  notes:{month:"…잠정"}(선택), goals:{k:[값,문구]}(선택)}
       item_unit 은 조사까지 적는다(조회수를 · 방문자를)."""
    tabs = "".join(
        '<button type="button" data-i="%d"%s>%s</button>' % (i, ' class="on"' if i == 0 else "", m["l"])
        for i, m in enumerate(payload["metrics"]))
    s = PANEL
    for k, v in (("__TITLE__", title), ("__HINT__", hint), ("__TABS__", tabs),
                 ("__ITEM__", item_label), ("__UNIT__", item_unit),
                 ("__KN__", str(min(5, len(payload["metrics"])))), ("__DATA__", js_data(payload))):
        s = s.replace(k, v)
    return CSS + CHART_JS + s

PANEL = r"""
<style>@media(min-width:861px){#TRk{grid-template-columns:repeat(__KN__,1fr)}}</style>
<section class="kpis" id="TRk"></section>
<div class="trend" id="TR">
 <div class="th"><div><h2>__TITLE__</h2><div class="hint">__HINT__</div></div>
  <div class="rtabs" id="TRr"></div></div>
 <div class="mtabs" id="TRm">__TABS__</div>
 <div class="chartbox"><div id="TRsvg"></div></div><div class="foot" id="TRf"></div>
 <table class="ttab"><thead><tr><th>월</th><th>값</th><th>전월 대비</th><th class="b">크기</th></tr></thead>
  <tbody id="TRtb"></tbody></table>
 <div class="srch">
  <input id="TRq" type="search" aria-label="__ITEM__ 검색" placeholder="🔍 __ITEM__ 검색 — 월별 __UNIT__ 보여줍니다">
  <div class="rs" id="TRrs"></div></div>
</div>
<script>
(function(){
 var D=__DATA__, MS=D.months, MET=D.metrics, ITM=D.items||[], NT=D.notes||{}, N=MS.length, mi=0;
 var $=function(i){return document.getElementById(i);}, fmt=MMC.fmt, esc=MMC.esc;
 var rng=N>6?12:N>3?6:3, cur=MS[N-1];
 function val(k,i){var v=(D.series[k]||{})[MS[i]];return v==null?null:v;}
 $('TRk').innerHTML=MET.slice(0,5).map(function(M){var a=val(M.k,N-1),b=N>1?val(M.k,N-2):null,p=MMC.chg(a,b,M.f);
  return '<div class="kpi"><div class="k">'+MMC.lab(cur)+' '+esc(M.l)+(NT[cur]?' (잠정)':'')+'</div><div class="v">'+fmt(a,M.f)+'</div><div class="d">'
   +(p?'<span class="'+p.c+'">'+(p.d>0?'▲ ':p.d<0?'▼ ':'')+p.s.replace(/^[+−]/,'')+'</span> ':'')+(b==null?'':'전월 '+fmt(b,M.f))+'</div></div>';}).join('');
 if(Math.min(MET.length,5)%2) $('TRk').classList.add('odd');
 [3,6,12].forEach(function(n,k){ var b=document.createElement('button'); b.type='button';
  b.textContent=n+'개월'; b.dataset.n=n; b.disabled=(N<=[0,3,6][k]);
  if(b.disabled) b.title='데이터가 '+N+'개월분이라 아직 사용할 수 없습니다';
  b.onclick=function(){ rng=n; draw(); }; $('TRr').appendChild(b); });
 $('TRm').querySelectorAll('button').forEach(function(b){ b.onclick=function(){ mi=+b.dataset.i; draw(); }; });
 function draw(){
  $('TRr').querySelectorAll('button').forEach(function(b){ b.classList.toggle('on', +b.dataset.n===rng); });
  $('TRm').querySelectorAll('button').forEach(function(b){ b.classList.toggle('on', +b.dataset.i===mi); });
  var M=MET[mi], i0=Math.max(0,N-rng), ms=MS.slice(i0), vs=ms.map(function(m,i){return val(M.k,i0+i);});
  var prev=i0>0?val(M.k,i0-1):null;
  MMC.cols($('TRsvg'),{ms:ms,vs:vs,f:M.f,goal:(D.goals||{})[M.k],note:NT,prev:prev,name:M.l+' 월별 막대 차트'});
  $('TRf').textContent=ms.filter(function(m){return NT[m];}).map(function(m){return '* '+MMC.lab(m)+': '+NT[m];}).join(' · ');
  var mx=Math.max.apply(null,vs.map(function(v){return v||0;}).concat([1e-9])), tb='';
  for(var i=ms.length-1;i>=0;i--){ var p=MMC.chg(vs[i],i?vs[i-1]:prev,M.f);
   tb+='<tr><td>'+ms[i].replace('-','.')+(NT[ms[i]]?'*':'')+'</td><td class="v">'+fmt(vs[i],M.f)+'</td><td class="'+(p?p.c:'fl')+'">'+(p?p.s:'—')
    +'</td><td class="b"><div class="hb" style="width:'+Math.max(0,(vs[i]||0)/mx*100)+'%"></div></td></tr>'; }
  $('TRtb').innerHTML=tb;
 }
 function search(){ var q=($('TRq').value||'').trim().toLowerCase(), L=$('TRrs');
  if(!q){ L.innerHTML='<div class="msg">키워드를 입력하면 월별 __UNIT__ 보여줍니다. (총 '+ITM.length+'건 색인)</div>'; return; }
  var hit=ITM.filter(function(it){ return it.t.toLowerCase().indexOf(q)>=0; });
  if(!hit.length){ L.innerHTML='<div class="msg">일치하는 항목이 없습니다.</div>'; return; }
  hit.forEach(function(it){ it._s=Object.keys(it.v).reduce(function(a,k){ return a+(it.v[k]||0); },0); });
  hit.sort(function(a,b){ return b._s-a._s; });
  var top=Math.max.apply(null,hit.map(function(it){ return it._s; }).concat([1]));
  L.innerHTML=hit.slice(0,40).map(function(it){
   var sp=MS.map(function(m){ var v=it.v[m]||0;
    return '<i style="height:'+Math.max(2,Math.round(v/top*20))+'px" title="'+m+' '+v.toLocaleString()+'"></i>'; }).join('');
   var det=MS.filter(function(m){ return it.v[m]; }).map(function(m){
    return m.slice(2).replace('-','.')+' '+it.v[m].toLocaleString(); }).join(' · ');
   return '<div class="row"><div class="sp">'+sp+'</div><div class="t" title="'+esc(it.t)+'">'+esc(it.t)+'<br><span>'+det+'</span></div>'
    +'<div class="n">'+it._s.toLocaleString()+'</div></div>'; }).join('')
   + (hit.length>40?'<div class="msg">상위 40건만 표시 (총 '+hit.length+'건)</div>':'');
 }
 $('TRq').addEventListener('input', search); addEventListener('resize', draw);
 draw(); search();
})();
</script>"""
