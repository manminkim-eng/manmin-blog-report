# -*- coding: utf-8 -*-
"""
MANMIN 웹(WAP) 월간 방문 리포트 빌더
데이터원: GoatCounter JSON API (https://manmin.goatcounter.com/api/v0)
사용법:
  python build_web.py --month 2026-07 --period "2026.07 월간" --token <API토큰>
  python build_web.py --month 2026-07 --offline      # 이미 받아둔 data/*.json 재사용
토큰 발급: GoatCounter 우측상단 사용자메뉴 → API → 토큰 생성(읽기 권한)
표준 라이브러리만 사용 (외부 패키지 불필요)
"""
import argparse, json, os, re, sys, time, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timedelta

CODE = "manmin"
API = "https://{}.goatcounter.com/api/v0".format(CODE)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import trendkit

# ── 경로 → 채널 분류 규칙 (앞에서부터 먼저 맞는 것 적용) ────────────────
CHANNELS = [
    # 구 저장소명(manmin-blog)은 현행(manmin-blog-report)과 같은 채널로 병합한다.
    ("/manmin-blog-report/youtube", "유튜브 리포트",   "report"),
    ("/manmin-blog-report",         "블로그 리포트",   "report"),
    ("/manmin-blog/youtube",        "유튜브 리포트",   "report"),
    ("/manmin-blog",                "블로그 리포트",   "report"),
    ("/manmin-hub",                 "종합관리 허브",   "hub"),
    ("/KIMMANMIN",                  "엔지니어링 플랫폼", "platform"),
    ("/name-card",                  "명함 페이지",     "wap"),
]
KIND_LABEL = {"report": "리포트", "hub": "관리허브", "platform": "플랫폼", "wap": "WAP"}


def api(ep, token, **params):
    qs = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
    url = "{}/{}{}".format(API, ep.lstrip("/"), ("?" + qs) if qs else "")
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "User-Agent": "manmin-web-report/1.0",
    })
    # GoatCounter 레이트 리밋은 초당 4회 → 순차 호출 + 재시도
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            if e.code == 429 and attempt < 4:
                time.sleep(1.5)
                continue
            raise SystemExit("[API 오류] {} {} → {}\n{}".format(e.code, e.reason, url, body))
        err = data.get("error") if isinstance(data, dict) else None
        if err and "rate" in str(err).lower() and attempt < 4:
            time.sleep(1.5)
            continue
        if err:
            raise SystemExit("[API 오류] {} → {}".format(ep, err))
        time.sleep(0.3)
        return data
    raise SystemExit("[API 오류] {} → 레이트 리밋 재시도 초과".format(ep))


def month_range(month):
    y, m = (int(x) for x in month.split("-"))
    start = datetime(y, m, 1)
    end = datetime(y + (m == 12), (m % 12) + 1, 1) - timedelta(seconds=1)
    return start.strftime("%Y-%m-%dT00:00:00Z"), end.strftime("%Y-%m-%dT23:59:59Z")


def fetch_all(month, token, ddir):
    start, end = month_range(month)
    os.makedirs(ddir, exist_ok=True)
    saved = {}
    saved["total"] = api("stats/total", token, start=start, end=end)
    saved["hits"] = api("stats/hits", token, start=start, end=end, limit=100, group="day")
    for page in ("browsers", "systems", "locations", "toprefs", "sizes"):
        saved[page] = api("stats/" + page, token, start=start, end=end, limit=20)
    for k, v in saved.items():
        with open(os.path.join(ddir, k + ".json"), "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, indent=1)
    return saved


def load_all(ddir):
    saved = {}
    for k in ("total", "hits", "browsers", "systems", "locations", "toprefs", "sizes"):
        p = os.path.join(ddir, k + ".json")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                saved[k] = json.load(f)
    if "hits" not in saved:
        raise SystemExit("[오류] {} 에 hits.json 이 없습니다. --token 으로 먼저 수집하세요.".format(ddir))
    return saved


def norm_path(path):
    """같은 페이지가 여러 표기로 갈라지는 것을 하나로 합친다.
       /a/index.html · /a/ · /a?v=2 · /a#x  →  /a
    """
    p = (path or "").split("#")[0].split("?")[0]
    if p.endswith("/index.html"):
        p = p[:-len("/index.html")]
    elif p == "index.html":
        p = ""
    if len(p) > 1 and p.endswith("/"):
        p = p[:-1]
    return p or "/"


def merge_hits(hits):
    """정규화 경로 기준으로 방문수를 합산한다. 제목은 가장 긴 것을 채택."""
    agg = {}
    for h in hits:
        k = norm_path(h.get("path", ""))
        cur = agg.setdefault(k, {"path": k, "title": "", "count": 0, "event": h.get("event", False),
                                 "raw": []})
        cur["count"] += h.get("count", 0)
        cur["raw"].append(h.get("path", ""))
        t = h.get("title") or ""
        if len(t) > len(cur["title"]):
            cur["title"] = t
    return sorted(agg.values(), key=lambda x: -x["count"])


def classify(path):
    for pref, label, kind in CHANNELS:
        if path == pref or path.startswith(pref + "/") or path.startswith(pref + "."):
            return label, kind
    seg = [s for s in path.split("/") if s]
    if not seg:
        return "기타", "wap"
    return seg[0], "wap"


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def fmt(n):
    return "{:,}".format(int(n or 0))


# ── 스타일·차트는 ../trendkit.py 공통 원본을 쓴다 ──
STYLE = trendkit.base_css("#1D66BC", "#257DE0", "#84B9F3", 5) + """
 .tag{font-size:10.5px;color:var(--muted);border:1px solid var(--line);border-radius:5px;padding:1px 6px;margin-left:6px}
 .bar{height:6px;background:var(--line2);border-radius:3px;overflow:hidden;min-width:60px}
 .bar i{display:block;height:100%;background:var(--fill)}
 .g2{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:12px} .g2 .card{margin:0} .g2 .full{grid-column:1/-1}
 .g2 .card h2{margin-bottom:0} .g2 .s{font-size:12px;color:var(--muted);margin-bottom:8px}
 .lg{display:flex;gap:14px;font-size:12px;color:var(--muted);flex-wrap:wrap;margin-bottom:4px}
 .lg i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}
 .tb th,.tb td{text-align:right;padding:6px;font-variant-numeric:tabular-nums} .tb th:first-child,.tb td:first-child{text-align:left}
 .tb td.h{border:2px solid #fff;border-radius:6px}
 .pts{padding-left:18px;font-size:13px} .pts li{margin:4px 0}
 @media(max-width:860px){.g2{grid-template-columns:minmax(0,1fr)}}
 @media(max-width:560px){.tb{overflow-x:auto}.tb td,.tb th{padding:6px 4px;font-size:11.5px}}
"""

TABS = ('<div class="chtabs"><a class="ct" href="{r}index.html">📝 네이버 블로그</a>'
        '<a class="ct" href="{r}youtube/index.html">▶ 유튜브</a>'
        '<a class="ct active">🛠 엔지니어링 웹</a></div>')

HEAD_RAW = """<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>__TITLE__</title><meta name="theme-color" content="#17305C"><link rel="icon" href="__FAV__" type="image/svg+xml">
<script defer src="/manmin-blog-report/web/assets/manmin-analytics.js"></script>
<style>""" + STYLE + """</style></head><body><div class="wrap">"""


def head(title, fav):
    """CSS 중괄호가 있어 .format() 대신 치환을 사용한다."""
    return HEAD_RAW.replace("__TITLE__", esc(title)).replace("__FAV__", fav)


def table(rows, headers, total=None):
    """rows: [(이름, 태그, 값, 비고)]"""
    mx = max([r[2] for r in rows], default=0) or 1
    out = ["<table><tr>"] + ["<th>{}</th>".format(esc(h)) for h in headers] + ["</tr>"]
    for nm, tag, val, note in rows:
        pct = (val / total * 100) if total else 0
        out.append(
            "<tr><td class='nm'>{}{}</td>"
            "<td class='num'><b>{}</b></td>"
            "<td style='width:34%'><div class='bar'><i style='width:{:.1f}%'></i></div></td>"
            "<td class='nt'>{}</td></tr>".format(
                esc(nm), ("<span class='tag'>%s</span>" % esc(tag)) if tag else "",
                fmt(val), val / mx * 100, esc(note) if note else (("%.1f%%" % pct) if total else "")))
    out.append("</table>")
    return "".join(out)


def build_month(month, period, token=None, offline=False):
    mdir = os.path.join(HERE, month)
    ddir = os.path.join(mdir, "data")
    os.makedirs(ddir, exist_ok=True)
    data = load_all(ddir) if offline else fetch_all(month, token, ddir)

    raw_hits = data["hits"].get("hits", [])
    hits = merge_hits(raw_hits)
    merged_n = len(raw_hits) - len(hits)
    total_visitors = int((data.get("total") or {}).get("total") or
                         sum(h.get("count", 0) for h in hits))

    # 채널 집계
    ch, wap = {}, {}
    for h in hits:
        label, kind = classify(h.get("path", ""))
        ch.setdefault(label, {"kind": kind, "count": 0, "pages": 0})
        ch[label]["count"] += h.get("count", 0)
        ch[label]["pages"] += 1
        if kind == "wap":
            wap.setdefault(label, 0)
            wap[label] += h.get("count", 0)

    ch_rows = [(k, KIND_LABEL[v["kind"]], v["count"], "{}개 경로".format(v["pages"]))
               for k, v in sorted(ch.items(), key=lambda x: -x[1]["count"])]
    page_rows = [(h["path"], ("병합 %d" % len(h["raw"])) if len(h["raw"]) > 1 else "",
                  h["count"], (h.get("title") or "")[:40])
                 for h in hits[:25]]

    def stat_rows(key, limit=10):
        st = (data.get(key) or {}).get("stats", []) or []
        return [(s.get("name") or "(미상)", "", s.get("count", 0), "") for s in st[:limit]]

    kpis = [
        ("총 방문자", fmt(total_visitors)),
        ("계측 경로", fmt(len(hits)) + ("" if not merged_n else " ↓{}".format(merged_n))),
        ("채널 수", fmt(len(ch))),
        ("WAP 계측", fmt(len(wap))),
        ("최다 방문", (ch_rows[0][0] if ch_rows else "-")),
    ]
    kpi_html = "".join("<div class='kpi'><div class='k'>{}</div><div class='v'>{}</div></div>"
                       .format(esc(k), esc(v)) for k, v in kpis)

    cards = [
        ("채널별 방문자", table(ch_rows, ["채널", "방문자", "", "비중"], total_visitors)),
        ("WAP 개별 순위", table(sorted([(k, "WAP", v, "") for k, v in wap.items()],
                                      key=lambda x: -x[2])[:20],
                               ["WAP", "방문자", "", "비중"], total_visitors)
         if wap else "<div class='nt' style='color:var(--muted);font-size:12.5px'>"
                     "계측 스니펫이 배포된 개별 WAP가 아직 없습니다.</div>"),
        ("인기 경로 TOP 25", table(page_rows, ["경로", "방문자", "", "제목"], total_visitors) +
         ("" if not merged_n else "<div style='color:var(--muted);font-size:11.5px;margin-top:8px'>"
          "· 동일 페이지의 다른 표기(/index.html · 끝 슬래시 · ?쿼리) {}건을 하나로 합산했습니다.</div>"
          .format(merged_n))),
        ("유입 경로", table(stat_rows("toprefs"), ["유입원", "방문자", "", "비중"], total_visitors)),
        ("브라우저", table(stat_rows("browsers"), ["브라우저", "방문자", "", "비중"], total_visitors)),
        ("운영체제", table(stat_rows("systems"), ["OS", "방문자", "", "비중"], total_visitors)),
        ("국가", table(stat_rows("locations"), ["국가", "방문자", "", "비중"], total_visitors)),
    ]
    sections = "".join(
        "<div class='card'><h2><span class='dot'></span>{}</h2>{}</div>".format(esc(t), b)
        for t, b in cards)

    body = """ <header><div class="brand"><img src="../assets/favicon.svg" alt="MANMIN"><div>
   <h1>MANMIN 엔지니어링 웹 방문 분석</h1>
   <div class="sub">manminkim-eng.github.io · GoatCounter 계측 · 건축사 김만민(#20072)</div></div></div>
   <div class="period">{period}</div></header>
 <section class="kpis">{kpis}</section>
 <div class="toolbar"><a href="../index.html">🏠 웹 리포트</a><a href="../../index.html">📝 블로그</a>
   <a href="../../youtube/index.html">▶ 유튜브</a>
   <a href="https://manminkim-eng.github.io/KIMMANMIN/" target="_blank">🛠 엔지니어링 플랫폼</a>
   <a href="https://manminkim-eng.github.io/manmin-hub/" target="_blank">📋 종합관리 허브</a></div>
 {sections}
 <footer>데이터 출처: GoatCounter API (manmin.goatcounter.com) · 원본 JSON은 data/ 폴더에 보관
  <div style="margin-top:6px"><a href="https://manminkim-eng.github.io/KIMMANMIN/">엔지니어링 플랫폼</a></div></footer>
</div></body></html>""".format(period=esc(period), kpis=kpi_html, sections=sections)
    html = head("MANMIN 웹 분석 " + month, "../assets/favicon.svg") + body

    with open(os.path.join(mdir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    print("월 인덱스 생성: {}/index.html  (방문자 {})".format(month, fmt(total_visitors)))
    return total_visitors


# ── 랜딩 성장 차트 ─────────────────────────────────────────────
# 도구 화면 이름(저장소명 → 한글). 여기에 없으면 저장소명을 그대로 쓴다.
TOOL_NAMES = {
    "1architect-fee-app": "건축사 업무대가", "u-value-app-": "열관류율 검토",
    "ventilation-equipment": "환기설비", "manmin-law": "월간 법규 검토",
    "Energy-Performance-Index": "에너지성능지표(EPI)",
}
GOAL = [450, "목표 450 (2027-02, 제안값)"]      # 작업지시서 KPI. 확정·변경하면 여기만 고친다. 없애려면 None
COVERAGE = ("2027-01-01", 74, 7)               # (확인일, 공개 페이지 수, 방문 계측 코드가 있는 수) 다시 세면 고친다
GROUPS = [("platform", "플랫폼·허브"), ("wap", "개별 도구·법규"), ("report", "리포트")]


def collect_trend(months):
    """월 폴더의 data/*.json 에서 구분별·도구별·페이지별 방문자를 모은다. 구분 합이 총계와 다르면 멈춘다."""
    series = {k: {} for k in ("total", "platform", "wap", "report")}
    tools, pages = {}, {}
    for m in months:
        d = load_all(os.path.join(HERE, m, "data"))
        grp = dict.fromkeys(("platform", "wap", "report"), 0)
        for h in merge_hits(d["hits"].get("hits", [])):
            label, kind = classify(h["path"])
            c = h["count"]
            grp["platform" if kind == "hub" else kind] += c
            name = TOOL_NAMES.get(label, label)
            if kind == "wap":
                tools.setdefault(name, {})
                tools[name][m] = tools[name].get(m, 0) + c
            pages.setdefault("{} · {}".format(name, h["path"]), {})[m] = c
        total = int((d.get("total") or {}).get("total") or sum(grp.values()))
        if total != sum(grp.values()):
            raise SystemExit("[오류] {} 구분 합 {} ≠ 총 방문자 {}".format(m, sum(grp.values()), total))
        series["total"][m] = total
        for k in grp:
            series[k][m] = grp[k]
    return {"metrics": [{"k": "total", "l": "전체 방문자", "f": "int"}] +
                       [{"k": k, "l": n, "f": "int"} for k, n in GROUPS],
            "months": months, "series": series, "goals": {"total": GOAL} if GOAL else {},
            "items": [{"t": t, "v": v} for t, v in pages.items()]}, tools


def mon(m):
    return "{}월".format(int(m[5:]))


def points(tr, tools):
    """이달의 요점: 데이터에서 계산되는 사실만 적는다."""
    ms, s = tr["months"], tr["series"]
    a, b, tot = ms[-1], ms[-2], s["total"]
    run = 0
    while run < len(ms) - 1 and tot[ms[-1 - run]] > tot[ms[-2 - run]]:
        run += 1
    if run >= 2:
        f = ms[-1 - run]
        out = ["전체 방문자가 {}개월 연속 늘었습니다: {} {}명 → {} {}명.".format(run, mon(f), fmt(tot[f]), mon(a), fmt(tot[a]))]
    else:
        out = ["전체 방문자: {} {}명 → {} {}명.".format(mon(b), fmt(tot[b]), mon(a), fmt(tot[a]))]
    k, n = max(GROUPS, key=lambda g: abs(s[g[0]][a] - s[g[0]][b]))
    out.append("전월 대비 변화가 가장 큰 구분: {} {:+,d}명.".format(n, s[k][a] - s[k][b]))
    df = {t: v.get(a, 0) - v.get(b, 0) for t, v in tools.items()}
    if df:
        up, dn = max(df, key=df.get), min(df, key=df.get)
        for t, word, ok in ((up, "늘어난", df[up] > 0), (dn, "줄어든", df[dn] < 0)):
            if ok:
                out.append("가장 많이 {} 도구: {} {}명 → {}명.".format(word, t, tools[t].get(b, 0), tools[t].get(a, 0)))
    out.append("방문 계측 코드는 공개 페이지 {1}곳 중 {2}곳에 있습니다({0} 첫 화면 확인). "
               "나머지 페이지의 방문은 이 숫자에 빠져 있습니다.".format(*COVERAGE))
    return "".join("<li>{}</li>".format(esc(x)) for x in out)


def growth_html(months):
    """months 는 오래된 달부터"""
    tr, tools = collect_trend(months)
    html = trendkit.panel_html(tr, "월별 성장 추이",
                               "구분·기간을 바꿔 보세요. 막대를 가리키거나 누르면 전월 대비 증감이 나옵니다.",
                               "도구·페이지", "방문자를")
    if len(months) < 2:
        return html
    live = {n: v for n, v in tools.items() if v.get(months[-1], 0) or v.get(months[-2], 0)}   # 두 달 모두 0이면 뺀다
    top = sorted(live.items(), key=lambda x: (-x[1].get(months[-1], 0), x[0]))[:8]
    data = trendkit.js_data({"ms": months, "s": tr["series"], "g": GROUPS,
                             "t": [[n, [v.get(m, 0) for m in months]] for n, v in top]})
    return html + (WEB_CHARTS.replace("__A__", mon(months[-1])).replace("__B__", mon(months[-2]))
                   .replace("__POINTS__", points(tr, tools)).replace("__DATA__", data))


WEB_CHARTS = r"""
<section class="g2">
 <div class="card"><h2>__A__에 무엇이 달라졌나</h2><div class="s">__B__ 대비 방문자 증감</div><div class="ch" id="W1"></div></div>
 <div class="card"><h2>방문 구성 변화</h2><div class="s">월별 방문자, 구분별 누적</div><div class="lg" id="W2g"></div><div class="ch" id="W2"></div></div>
 <div class="card"><h2>도구별 방문자</h2><div class="s">__B__과 __A__ 비교 · 방문이 많은 순서로 최대 8개</div>
  <div class="lg"><span><i style="background:var(--fill2)"></i>__B__</span><span><i style="background:var(--fill)"></i>__A__</span></div><div class="ch" id="W3"></div></div>
 <div class="card"><h2>도구별 월간 표</h2><div class="s">색이 진할수록 방문자가 많은 달</div><div class="tb" id="W4"></div></div>
 <div class="card full"><h2>이달의 요점</h2><ul class="pts">__POINTS__</ul></div>
</section>
<script>
(function(){
 var D=__DATA__,M=MMC,T=M.T,f=M.fmt,sg=M.sg,$=function(i){return document.getElementById(i);},N=D.ms.length-1,INK='var(--ink)';
 var C=['#257DE0','#F47230','#00B894'],S=D.g.map(function(g){return [g[1],D.ms.map(function(m){return D.s[g[0]][m]||0;})];}),tot=D.ms.map(function(m){return D.s.total[m];});
 var A=M.lab(D.ms[N]),B=M.lab(D.ms[N-1]);
 function most(a){return Math.max.apply(null,a);}
 $('W2g').innerHTML=S.map(function(s,i){return '<span><i style="background:'+C[i]+'"></i>'+M.esc(s[0])+'</span>';}).join('');
 function w1(){var el=$('W1'),W=el.clientWidth,H=S.length*58+62,l=108,pad=46,d=S.map(function(s){return s[1][N]-s[1][N-1];});
  var pos=most(d.concat([0])),neg=most(d.map(function(x){return -x;}).concat([0])),lp=neg?pad:6;
  var sc=(W-l-pad-lp)/((pos+neg)||1),mid=l+lp+neg*sc,yb=S.length*58+8,g='<line x1="'+mid+'" x2="'+mid+'" y1="4" y2="'+yb+'" stroke="#9AA7B8"/>';
  S.forEach(function(s,i){var y=14+i*58,w=Math.abs(d[i])*sc;
   g+=T(0,y+13,s[0],'start',12.5,INK,700)+T(0,y+29,A+' '+f(s[1][N]),'start',11);
   if(w)g+=d[i]>0?M.rt(mid,y,w,26,'#257DE0'):'<g transform="translate('+2*mid+',0) scale(-1,1)">'+M.rt(mid,y,w,26,'#D73435')+'</g>';
   g+=T(d[i]>=0?mid+w+7:mid-w-7,y+18,d[i]?sg(d[i]):'0',d[i]>=0?'start':'end',14,INK,700)+M.hit(0,y-8,W,52,s[0]+'\n'+B+' '+f(s[1][N-1])+' → '+A+' '+f(s[1][N]));});
  g+='<line x1="0" x2="'+W+'" y1="'+(yb+12)+'" y2="'+(yb+12)+'" stroke="var(--line)"/>'+T(0,H-8,'합계','start',13,INK,700)+T(W,H-8,f(tot[N-1])+' → '+f(tot[N])+' ('+sg(tot[N]-tot[N-1])+')','end',14,INK,700);
  M.svg(el,W,H,g,'구분별 전월 대비 증감');}
 function w2(){var el=$('W2'),W=el.clientWidth,H=250,l=40,t=22,b=26,k0=Math.max(0,N-11),n=N-k0+1,iw=W-l-4,ih=H-t-b,top=most(tot.slice(k0).concat([1])),s=M.step(top/4,'int'),k=Math.ceil(top/s),mx=s*k,st=iw/n,bw=Math.min(52,st*.6),g='';
  for(var i=0;i<=k;i++){var y=t+ih-i*s/mx*ih;g+='<line x1="'+l+'" x2="'+W+'" y1="'+y+'" y2="'+y+'" stroke="'+(i?'#E6EBF2':'#9AA7B8')+'"/>'+T(l-6,y+4,f(i*s),'end',11);}
  D.ms.forEach(function(m,q){if(q<k0)return;var cx=l+st*(q-k0+.5),yy=t+ih;
   S.forEach(function(x,j){var h=x[1][q]/mx*ih;if(!h)return;yy-=h;g+='<rect x="'+(cx-bw/2)+'" y="'+(yy+1)+'" width="'+bw+'" height="'+Math.max(h-2,1)+'" rx="2" fill="'+C[j]+'"/>';
    if(q==N&&h>18&&bw>24)g+=T(cx,yy+h/2+4,f(x[1][q]),'middle',12,j?'#16233A':'#fff',700);});
   g+=T(cx,yy-6,f(tot[q]),'middle',st<34?10:12,INK,700)+T(cx,H-7,st<36?String(+m.slice(5)):M.lab(m),'middle',12,INK,q==N?700:400);
   g+=M.hit(cx-st/2,0,st,H,m.replace('-','.')+'  합계 '+f(tot[q])+'\n'+S.map(function(x){return x[0]+' '+f(x[1][q])+' ('+(tot[q]?Math.round(x[1][q]/tot[q]*100):0)+'%)';}).join('\n'));});
  M.svg(el,W,H,g,'월별 방문 구성 누적 막대');}
 function w3(){var el=$('W3'),W=el.clientWidth,l=128,H=D.t.length*48,mx=most(D.t.map(function(x){return Math.max(x[1][N],x[1][N-1]);}).concat([1])),sc=(W-l-36)/mx,g='';
  D.t.forEach(function(x,i){var y=i*48+4,v=x[1],nm=x[0].length>14?x[0].slice(0,13)+'…':x[0];g+=T(0,y+22,nm,'start',12.5,INK,700);
   [[v[N-1],'var(--fill2)'],[v[N],'var(--fill)']].forEach(function(p,j){if(p[0])g+=M.rt(l,y+j*18,p[0]*sc,16,p[1]);g+=T(l+p[0]*sc+6,y+j*18+13,f(p[0]),'start',12,INK,j?700:400);});
   g+=M.hit(0,y-4,W,46,x[0]+'\n'+B+' '+f(v[N-1])+' → '+A+' '+f(v[N])+' ('+sg(v[N]-v[N-1])+')');});
  M.svg(el,W,H,g,'도구별 전월·당월 방문자');}
 function w4(){var k0=Math.max(0,N-4),mx=most(D.t.map(function(x){return most(x[1].slice(k0));}).concat([1]));
  $('W4').innerHTML='<table><tr><th>도구</th>'+D.ms.slice(k0).map(function(m){return '<th>'+M.lab(m)+'</th>';}).join('')+'<th>증감</th></tr>'+D.t.map(function(x){var d=x[1][N]-x[1][N-1];
   return '<tr><td>'+M.esc(x[0])+'</td>'+x[1].slice(k0).map(function(v){return '<td class="h" style="background:rgba(37,125,224,'+(v/mx*.42).toFixed(2)+')">'+f(v)+'</td>';}).join('')+'<td class="'+(d>0?'up':d<0?'dn':'fl')+'">'+(d?sg(d):'0')+'</td></tr>';}).join('')+'</table>';}
 function draw(){w1();w2();w3();} addEventListener('resize',draw);draw();w4();
})();
</script>"""


def build_landing():
    months = sorted([d for d in os.listdir(HERE)
                     if re.fullmatch(r"\d{4}-\d{2}", d) and
                     os.path.isdir(os.path.join(HERE, d))], reverse=True)
    cards = []
    for m in months:
        v = "-"
        p = os.path.join(HERE, m, "data", "total.json")
        if os.path.exists(p):
            try:
                with open(p, encoding="utf-8") as f:
                    v = fmt(json.load(f).get("total"))
            except Exception:
                pass
        cards.append("<a class='mcard' href='{m}/index.html'><div class='mv'>{v}</div>"
                     "<div class='mk'>{m} 방문자</div><div class='go'>상세 보기 →</div></a>"
                     .format(m=m, v=v))
    body = (""" <header><div class="brand"><img src="assets/favicon.svg" alt="MANMIN"><div>
   <h1>MANMIN 엔지니어링 웹 성과 리포트</h1>
   <div class="sub">manminkim-eng.github.io 전 저장소 월간 방문 아카이브 · 건축사 김만민(#20072)</div></div></div>
   <div class="period">총 {n}개월 색인</div></header>
 """ + TABS.format(r="../") + """
 <div class="lead"><b>엔지니어링 플랫폼·WAP·관리허브</b>의 월간 방문 지표를 GoatCounter 기준으로 색인합니다.
  Cloudflare Web Analytics는 조회 기간이 최대 30일이라 성능(Core Web Vitals) 보조 지표로만 사용합니다.</div>
 {growth}
 <div class="mgrid">{cards}</div>
 <footer>매월 초 갱신 · <a href="https://manminkim-eng.github.io/KIMMANMIN/">엔지니어링 플랫폼</a> ·
  <a href="https://manminkim-eng.github.io/manmin-hub/">종합관리 허브</a></footer>
</div></body></html>""").format(n=len(months), growth=growth_html(months[::-1]) if months else "", cards="".join(cards) or
                                "<div class='lead'>아직 색인된 월이 없습니다.</div>")
    html = head("MANMIN 웹 리포트", "assets/favicon.svg") + body
    with open(os.path.join(HERE, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    print("랜딩 갱신: index.html ({}개월)".format(len(months)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--month", required=True, help="YYYY-MM")
    ap.add_argument("--period", default="")
    ap.add_argument("--token", default=os.environ.get("GC_TOKEN", ""))
    ap.add_argument("--tokenfile", default=os.path.join(HERE, "token.txt"),
                    help="토큰을 담은 텍스트 파일 (기본: web/token.txt · git 제외됨)")
    ap.add_argument("--offline", action="store_true", help="이미 받아둔 data/*.json 재사용")
    a = ap.parse_args()
    if not a.token and os.path.exists(a.tokenfile):
        with open(a.tokenfile, encoding="utf-8") as f:
            a.token = f.read().strip()
        if a.token:
            print("토큰 로드: {}".format(os.path.basename(a.tokenfile)))
    if not a.offline and not a.token:
        sys.exit("[오류] 토큰이 없습니다. web/token.txt 에 저장하거나 --token 으로 넘기세요 (또는 --offline).")
    build_month(a.month, a.period or (a.month + " 월간"), a.token, a.offline)
    build_landing()
    print("완료: GitHub Desktop에서 커밋·푸시하세요.")
