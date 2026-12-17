"""生成网页版(PWA):把 web/ + 每天更新的数据快照打成纯静态文件,放在静态站点上就能在手机浏览器里用,
"添加到主屏幕"后像 App 一样打开。持仓只存在用户自己的浏览器里。
同时生成面向搜索引擎优化(SEO)的 robots.txt、sitemap.xml、静态个股速览页(/stock/<code>/)与红利课堂导览页(/learn/)。
用法: python tools/build_pwa.py [输出目录,默认 site-app]
"""
import html as html_lib
import json
import re
import shutil
import sys
from pathlib import Path

SITE_ORIGIN = "https://shouxilao.app"
ROOT = Path(__file__).resolve().parent.parent
out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "site-app")
shutil.rmtree(out, ignore_errors=True)
shutil.copytree(ROOT / "web", out)

sys.path.insert(0, str(ROOT))
import app  # noqa: E402  只用它的拼音函数(搜索支持拼音缩写)

def _trim_floats(v):
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, list):
        return [_trim_floats(x) for x in v]
    if isinstance(v, dict):
        return {k: _trim_floats(val) for k, val in v.items()}
    return v


d = ROOT / "data"
pool = json.loads((d / "pool.json").read_text(encoding="utf-8"))
for st in pool["stocks"]:
    st["py"], st["pyfull"] = app.pinyin_of(st["name"])
data = out / "data"
(data / "stocks").mkdir(parents=True)
(data / "pool.json").write_text(json.dumps(_trim_floats(pool), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
for f in (d / "stocks").glob("*.json"):
    shutil.copy(f, data / "stocks" / f.name)
ver = (ROOT / "VERSION").read_text().strip()
updated = pool.get("updated", "")
updated_date = (updated or "2026-12-01")[:10]
(data / "version.json").write_text(json.dumps({"version": ver, "updated": updated}), encoding="utf-8")

shutil.copy(ROOT / "tools/pwa/pwa.js", out / "pwa.js")
(out / "sw.js").write_text(
    (ROOT / "tools/pwa/sw.js").read_text(encoding="utf-8").replace(
        "__VER__", ver + "-" + (updated or "").replace(" ", "").replace(":", "").replace("-", "")
    ),
    encoding="utf-8",
)


def esc(v):
    return html_lib.escape("" if v is None else str(v), quote=True)


def fmt_pct(v, digits=2):
    if v is None:
        return "–"
    return f"{v * 100:.{digits}f}%"


def fmt_num(v, digits=2):
    if v is None:
        return "–"
    return f"{v:.{digits}f}"


CCY_UNIT = {"CNY": "元", "HKD": "港元", "USD": "美元"}
MKT_NAME = {"a": "A 股", "b": "B 股", "hk": "港股"}
LIGHT_NAME = {"div": "分红能力", "earn": "盈利质量", "stab": "分红稳定", "safe": "财务安全", "val": "估值"}
LIGHT_LV = {"g": "稳健", "y": "留意", "r": "偏弱", "na": "不适用"}
AH_PAIRS = [("601088","01088"),("600941","00941"),("601398","01398"),("601939","00939"),("600036","03968"),("601318","02318"),("601601","02601"),("601898","01898"),("601728","00728"),("600028","00386"),("601857","00857"),("600938","00883"),("601899","02899"),("601288","01288"),("601988","03988"),("601328","03328"),("601919","01919"),("600011","00902"),("600690","06690"),("600660","03606"),("600377","00177"),("601390","00390"),("601998","00998"),("601658","01658"),("601077","03618"),("000157","01157")]
PROFILES_PATH = ROOT / "web" / "profiles.json"
PROFILES = json.loads(PROFILES_PATH.read_text(encoding="utf-8")) if PROFILES_PATH.exists() else {}


def profile_of(code):
    if code in PROFILES:
        return PROFILES[code]
    for a, h in AH_PAIRS:
        if code == a and h in PROFILES:
            return PROFILES[h]
        if code == h and a in PROFILES:
            return PROFILES[a]
    ac = "600612" if code == "900905" else ("000" + code[3:] if code.startswith("200") else "001" + code[3:] if code.startswith("201") else None)
    return PROFILES.get(ac) if ac else None

SEO_FAQS = [
    ("收息佬是什么工具？", "收息佬是一款专注红利投资研究的免费工具，覆盖 A 股、B 股、港股与红利 ETF，提供股息率测算、买入参考价、公司体检五项评级、含息持仓与红利税计算及分红日历。"),
    ("A 股红利税怎么计算？", "A 股个人投资者按持股期限实行差别化红利税：持股不超过 1 个月（31 天）按 20% 扣税，1 个月至 1 年（32–365 天）按 10% 扣税，持股满 1 年（366 天起）免税。红利税在卖出时按先买先卖原则补扣。"),
    ("股权登记日和除权除息日有什么区别？", "股权登记日收盘时仍持有该股票即可获得本次分红；次一交易日为除权除息日，当天买入不再享有本次分红，当天卖出不影响已获得的分红。"),
    ("如何判断高股息公司是否值得买？", "不能只按股息率从高到低挑选，应先看公司体检（分红率是否超过 100%、ROE 与净利润趋势、连续分红记录、资产负债率与历史估值分位），排除分红不可持续的公司后再对照买入参考价。"),
    ("收息佬会上传我的持仓数据吗？", "不会。收息佬坚持易用无广告、数据不上传：网页版数据仅保存在你的浏览器本地，本地版（Mac / Windows / 安卓）数据只保存在你的设备中，支持随时导出与恢复备份。"),
]

SEO_CSS = """
:root{color-scheme:light;--bg:#f4f2ed;--card:#ffffff;--ink:#1f2430;--mute:#787165;--line:#ebe6dc;--accent:#9a7229;--accent-soft:rgba(154,114,41,.10);--g:#168a3c;--y:#b87d14;--r:#c93b2b}
@media(prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#0c1017;--card:#141b26;--ink:#e5e9f2;--mute:#939db0;--line:#232c3d;--accent:#d4b06a;--accent-soft:rgba(212,176,106,.14);--g:#4ec985;--y:#e5b44b;--r:#ef7268}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
.wrap{max-width:860px;margin:0 auto;padding:20px 16px 48px}
.top{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:20px;padding-bottom:14px;border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:10px;color:var(--ink);font-weight:700;font-size:17px}
.brand img{width:34px;height:34px;border-radius:10px;background:#fff;border:1px solid var(--line)}
.brand small{display:block;font-size:11.5px;font-weight:400;color:var(--mute)}
.crumb{font-size:12.5px;color:var(--mute);margin:0 0 12px}
.crumb a{color:var(--mute)}
.card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:20px;margin-bottom:16px}
h1{margin:0 0 8px;font-size:24px;line-height:1.3;letter-spacing:-.01em}
h2{margin:0 0 12px;font-size:16.5px;font-weight:700}
.meta{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-size:13px;color:var(--mute);margin-bottom:16px}
.pill{display:inline-flex;align-items:center;padding:2px 9px;border-radius:999px;background:var(--accent-soft);color:var(--accent);font-size:12px;font-weight:600}
.kpis{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-bottom:18px}
.kpi{background:var(--bg);border:1px solid var(--line);border-radius:14px;padding:12px 14px}
.kpi .k{font-size:12px;color:var(--mute);margin-bottom:4px}
.kpi .v{font-size:22px;font-weight:700;font-variant-numeric:tabular-nums;line-height:1.25}
.kpi .v.gold{color:var(--accent)}
.kpi .s{font-size:12px;color:var(--mute);margin-top:4px}
.cta-row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;padding:10px 18px;border-radius:12px;font-size:14px;font-weight:600;border:1px solid var(--line);background:var(--card);color:var(--ink)}
.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn.primary:hover,.btn:hover{text-decoration:none;opacity:.92}
.lights{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.litem{border:1px solid var(--line);border-radius:12px;padding:11px 13px}
.lhd{display:flex;align-items:center;gap:7px;font-size:13.5px;font-weight:600;margin-bottom:4px}
.dot{width:9px;height:9px;border-radius:50%;flex:none;background:var(--mute)}
.dot.g{background:var(--g)}.dot.y{background:var(--y)}.dot.r{background:var(--r)}
.lhd em{margin-left:auto;font-style:normal;font-size:12px;color:var(--mute);font-weight:500}
.ltxt{margin:0;font-size:12.5px;color:var(--mute);line-height:1.55}
.twrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13.5px;font-variant-numeric:tabular-nums}
th,td{padding:9px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left;padding-left:0}
th:last-child,td:last-child{padding-right:0}
th{font-size:12px;color:var(--mute);font-weight:500}
tr:last-child td{border-bottom:0}
.peers{display:flex;flex-wrap:wrap;gap:8px}
.peer{display:inline-flex;align-items:center;gap:6px;padding:6px 11px;border-radius:10px;border:1px solid var(--line);background:var(--bg);color:var(--ink);font-size:13px}
.peer b{color:var(--accent);font-variant-numeric:tabular-nums}
.faq{margin:0;padding:0;list-style:none;display:grid;gap:12px}
.faq li{border-bottom:1px solid var(--line);padding-bottom:12px}
.faq li:last-child{border-bottom:0;padding-bottom:0}
.faq h3{margin:0 0 4px;font-size:15px}
.faq p{margin:0;font-size:13.5px;color:var(--mute)}
.foot{margin-top:20px;text-align:center;font-size:12px;color:var(--mute)}
.top .btn{white-space:nowrap;flex-shrink:0}
@media(max-width:640px){.kpis{grid-template-columns:1fr}.lights{grid-template-columns:1fr}h1{font-size:21px}.top .btn{padding:8px 12px;font-size:13px}}
"""


def render_stock_seo_page(st, detail, peers, pool_codes=None):
    code = st["code"]
    name = st["name"]
    ind = st.get("industry", "")
    is_etf = ind == "ETF"
    mkt = "红利 ETF" if is_etf else MKT_NAME.get(st.get("market", "a"), "A 股")
    unit = CCY_UNIT.get(st.get("ccy", "CNY"), "元")
    share_unit = "份" if is_etf else "股"
    raw_px = st.get("price")
    price = fmt_num(raw_px, 3 if (raw_px is not None and abs(raw_px) < 3 and raw_px != 0) else 2)
    yld = fmt_pct(st.get("yield"), 2)
    dps = fmt_num(st.get("ttm_dps"), 3)
    dt = st.get("date") or updated_date
    freq = st.get("freq") or "年度分红"
    consec = st.get("consec")
    consec_txt = f"连续分红 {consec} 年" if consec else freq

    if is_etf:
        title = f"{name}({code})股息率、费率与前十大重仓股 · 收息佬"
        desc = f"{name}({code})最新收盘价 {price} {unit}，股息率 {yld}，每份分红 {dps} {unit}（红利 ETF）。查看{name}基金规模、综合费率、跟踪指数、前十大重仓股与历年分红记录。"
    else:
        title = f"{name}({code})股息率与分红体检 · 收息佬"
        desc = f"{name}({code})最新收盘价 {price} {unit}，股息率 {yld}，每股分红 {dps} {unit}（{ind} · {mkt}）。查看{name}历年分红记录、买入参考价与公司体检五项评级。"
    canonical = f"{SITE_ORIGIN}/stock/{code}/"

    etf_extra_html = ""
    if is_etf:
        ep = detail.get("etf_profile") or {}
        eh = detail.get("etf_holdings") or {}
        eh_items = eh.get("items") or []
        if ep or eh_items:
            top10 = sum(float(x.get("weight") or 0) for x in eh_items) if eh_items else None
            sc = ep.get("scale")
            sc_v = f"{sc:.1f} 亿元" if sc is not None and sc >= 100 else (f"{sc:.2f} 亿元" if sc is not None else "–")
            fee_v = f"{ep['total_fee']:.2f}%/年" if ep.get("total_fee") is not None else "–"
            dc = ep.get("div_count")
            div_v = "累计型（不分红）" if dc == 0 else (f"累计 {dc} 次" if dc else "–")
            prof_cells = [
                ("基金规模", sc_v, f"截至 {ep['scale_date']}" if ep.get("scale_date") else "最新规模"),
                ("综合费率", fee_v, f"管理 {ep['mgmt_fee']:.2f}% + 托管 {ep['cust_fee']:.2f}%" if ep.get("mgmt_fee") is not None and ep.get("cust_fee") is not None else "管理+托管"),
                ("前十集中度", f"{top10:.1f}%" if top10 is not None else "–", "前十大重仓合计"),
                ("成立日期", ep.get("inception") or "–", "基金成立日"),
                ("历史派息", div_v, f"累计派息 {ep['div_total']:.2f} 元" if ep.get("div_total") else "成立以来"),
                ("跟踪指数", ep.get("index_name") or "–", "跟踪标的"),
            ]
            etf_extra_html += (
                '<section class="card"><h2>基金概况</h2><div class="kpis">'
                + "".join(f'<div class="kpi"><div class="k">{esc(k)}</div><div class="v" style="font-size:16px">{esc(v)}</div><div class="s">{esc(s)}</div></div>' for k, v, s in prof_cells)
                + '</div></section>'
            )
        if eh_items:
            q_txt = f"（{eh['quarter']}）" if eh.get("quarter") else ""
            h_rows = []
            for idx, it in enumerate(eh_items, 1):
                ic = it.get("code", "")
                inm = it.get("name", "")
                nm_cell = f'<a href="../{esc(ic)}/">{esc(inm)}</a>' if (pool_codes and ic in pool_codes) else esc(inm)
                h_rows.append(f'<tr><td>{idx}</td><td>{nm_cell}</td><td>{esc(ic)}</td><td>{float(it.get("weight") or 0):.2f}%</td></tr>')
            etf_extra_html += (
                f'<section class="card"><h2>{esc(name)}前十大重仓股{esc(q_txt)}</h2><div class="twrap"><table>'
                f'<thead><tr><th>排名</th><th>股票名称</th><th>代码</th><th>占净值比例</th></tr></thead>'
                f'<tbody>{"".join(h_rows)}</tbody></table></div></section>'
            )

    profile_html = ""
    if not is_etf:
        prof = profile_of(code)
        if prof and prof.get("one"):
            ptags = "".join(f'<span class="pill">{esc(t)}</span>' for t in (prof.get("tags") or [])[:3])
            pboxes = []
            for label, key in (("生意与壁垒", "moat"), ("分红底气", "div_logic"), ("核心风险", "risk")):
                if prof.get(key):
                    pboxes.append(f'<div class="litem"><div class="lhd"><span>{label}</span></div><p class="ltxt">{esc(prof[key])}</p></div>')
            profile_html = (
                f'<section class="card"><h2>公司速览</h2>'
                f'<div class="meta" style="margin-bottom:10px">{ptags}</div>'
                f'<p style="margin:0 0 12px;font-weight:500">{esc(prof["one"])}</p>'
                + (f'<div class="lights">{"".join(pboxes)}</div>' if pboxes else "")
                + '</section>'
            )

    lights = (detail.get("health") or {}).get("lights") or {}
    if lights:
        light_cards = []
        for k in ("div", "earn", "stab", "safe", "val"):
            item = lights.get(k)
            if not item:
                continue
            lv = item.get("lv", "na")
            light_cards.append(
                f'<div class="litem"><div class="lhd"><i class="dot {esc(lv)}"></i>'
                f'<span>{esc(LIGHT_NAME[k])} · {esc(item.get("head",""))}</span>'
                f'<em>{esc(LIGHT_LV.get(lv,""))}</em></div>'
                f'<p class="ltxt">{esc(item.get("text",""))}</p></div>'
            )
        health_html = f'<section class="card"><h2>公司体检五项评级</h2><div class="lights">{"".join(light_cards)}</div></section>'
    else:
        health_html = ""

    annual = (detail.get("annual") or [])[-8:]
    if annual:
        rows = []
        for a in reversed(annual):
            yr = f'{a.get("year","")}{"（未分完）" if a.get("partial") else ""}'
            rows.append(
                f'<tr><td>{esc(yr)}</td><td>{esc(fmt_num(a.get("dps"), 3))} {esc(unit)}</td>'
                f'<td>{esc(a.get("n",""))}</td><td>{esc(fmt_num(a.get("close"), 2))}</td>'
                f'<td>{esc(fmt_pct(a.get("yield"), 2))}</td><td>{esc(fmt_pct(a.get("payout"), 0))}</td></tr>'
            )
        annual_html = (
            f'<section class="card"><h2>{esc(name)}历年分红记录</h2><div class="twrap"><table>'
            f'<thead><tr><th>年份</th><th>每{share_unit}分红</th><th>次数</th><th>年末收盘</th><th>年末股息率</th><th>分红率</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div></section>'
        )
    else:
        annual_html = ""

    if peers:
        peer_links = "".join(
            f'<a class="peer" href="../{esc(p["code"])}/"><span>{esc(p["name"])}</span><b>{esc(fmt_pct(p.get("yield"), 2))}</b></a>'
            for p in peers
        )
        peer_title = "同类红利 ETF 参考" if is_etf else f"同行业红利股参考（{esc(ind)}）"
        peers_html = f'<section class="card"><h2>{peer_title}</h2><div class="peers">{peer_links}</div></section>'
    else:
        peers_html = ""

    pills_html = f'<span class="pill">{esc(mkt)}</span>' if is_etf else f'<span class="pill">{esc(mkt)}</span><span class="pill">{esc(ind)}</span>'

    ld_json = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "收息佬", "item": f"{SITE_ORIGIN}/"},
                {"@type": "ListItem", "position": 2, "name": f"{name} ({code})", "item": canonical},
            ],
        },
        ensure_ascii=False,
    )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="收息佬">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{SITE_ORIGIN}/icon-512.png">
<link rel="icon" type="image/png" href="../../favicon.png">
<style>{SEO_CSS}</style>
<script type="application/ld+json">{ld_json}</script>
</head>
<body>
<div class="wrap">
  <header class="top">
    <a class="brand" href="../../"><img src="../../icon-192.png" alt="收息佬"><span>收息佬<small>股息攒得好，退休晚不了</small></span></a>
    <a class="btn primary" href="../../#/stock/{esc(code)}">打开完整交互版</a>
  </header>
  <nav class="crumb" aria-label="面包屑"><a href="../../">首页</a> / <a href="../../">红利股票池</a> / <span>{esc(name)} {esc(code)}</span></nav>
  <main>
    <section class="card">
      <h1>{esc(name)}（{esc(code)}）股息率与分红分析</h1>
      <div class="meta">{pills_html}<span>行情日期 {esc(dt)}</span><span>{esc(consec_txt)}</span></div>
      <div class="kpis">
        <div class="kpi"><div class="k">最新收盘价</div><div class="v">{esc(price)} <small style="font-size:13px;font-weight:500">{esc(unit)}</small></div><div class="s">日线收盘参考</div></div>
        <div class="kpi"><div class="k">当前股息率</div><div class="v gold">{esc(yld)}</div><div class="s">按最新分红基准测算</div></div>
        <div class="kpi"><div class="k">每{share_unit}分红</div><div class="v">{esc(dps)} <small style="font-size:13px;font-weight:500">{esc(unit)}</small></div><div class="s">{esc(freq)}</div></div>
      </div>
      <div class="cta-row">
        <a class="btn primary" href="../../#/stock/{esc(code)}">在收息佬中查看走势图、买入参考价与持仓测算 →</a>
        <a class="btn" href="../../">浏览全部 {len(pool["stocks"])} 只红利标的</a>
      </div>
    </section>
    {profile_html}
    {etf_extra_html}
    {health_html}
    {annual_html}
    {peers_html}
  </main>
  <footer class="foot">收息佬 v{esc(ver)} · 数据截至 {esc(dt)} · 仅供研究，不构成投资建议 · <a href="../../learn/">红利入门课堂</a></footer>
</div>
</body>
</html>
"""


def render_learn_seo_page():
    title = "红利投资入门课堂：股息率、公司体检、红利税与红利 ETF · 收息佬"
    desc = "收息佬 11 节红利投资入门指南，系统讲解股息率计算、要求股息率与买入参考价、公司体检五个灯、股权登记日与除息日、A 股红利税规则及红利 ETF 选择。"
    canonical = f"{SITE_ORIGIN}/learn/"
    faq_ld = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in SEO_FAQS
            ],
        },
        ensure_ascii=False,
    )
    lessons = [
        ("第 1 课 · 红利投资的核心", "好公司与好位置缺一不可：先用公司体检排除分红不可持续的企业，再用股息率寻找合理买入价。"),
        ("第 2–3 课 · 股息率与买入参考价", "理解买入价 = 每股分红 ÷ 要求股息率（10 年期国债收益率 + 行业风险溢价），低价买入锁定更高股息率。"),
        ("第 4 课 · 公司体检五个灯", "从分红能力、盈利质量、分红稳定、财务安全与估值分位五个维度独立筛查，避开高息陷阱。"),
        ("第 5–6 课 · 行业风格与分散配置", "区分防御型、金融型、成长型与周期型红利股，合理搭配比例，平滑单一行业景气波动。"),
        ("第 7–9 课 · 除息日、红利税与红利 ETF", "掌握股权登记日与除权除息日规则、A 股差别化红利税（≤1 月 20%、1 月–1 年 10%、满 1 年免税）及红利 ETF 工具。"),
        ("第 10–11 课 · 股息再投资复利与常见疑问", "用 30 年复利模拟直观对比股息再投资与消费支出的差距，并解答新手最关心的 8 个实战问题。"),
    ]
    lesson_html = "".join(
        f'<div class="litem"><div class="lhd"><span>{esc(t)}</span></div><p class="ltxt">{esc(b)}</p></div>'
        for t, b in lessons
    )
    faq_html = "".join(f"<li><h3>{esc(q)}</h3><p>{esc(a)}</p></li>" for q, a in SEO_FAQS)
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="收息佬">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{SITE_ORIGIN}/icon-512.png">
<link rel="icon" type="image/png" href="../favicon.png">
<style>{SEO_CSS}</style>
<script type="application/ld+json">{faq_ld}</script>
</head>
<body>
<div class="wrap">
  <header class="top">
    <a class="brand" href="../"><img src="../icon-192.png" alt="收息佬"><span>收息佬<small>股息攒得好，退休晚不了</small></span></a>
    <a class="btn primary" href="../#/learn">进入完整互动课堂</a>
  </header>
  <nav class="crumb" aria-label="面包屑"><a href="../">首页</a> / <span>红利入门课堂</span></nav>
  <main>
    <section class="card">
      <h1>红利投资入门课堂（共 11 课）</h1>
      <p style="margin:0 0 16px;color:var(--mute)">从零看懂股息率、买入参考价、公司体检五个灯、红利税规则与股息复利，配套可交互滑动测算图。</p>
      <div class="lights" style="margin-bottom:18px">{lesson_html}</div>
      <div class="cta-row">
        <a class="btn primary" href="../#/learn">打开完整 11 课互动课堂 →</a>
        <a class="btn" href="../">浏览红利股票池</a>
      </div>
    </section>
    <section class="card">
      <h2>红利投资常见问题</h2>
      <ul class="faq">{faq_html}</ul>
    </section>
  </main>
  <footer class="foot">收息佬 v{esc(ver)} · 仅供研究，不构成投资建议 · <a href="../">返回收息佬首页</a></footer>
</div>
</body>
</html>
"""


# 1. 增强首页 index.html 的 SEO Meta、JSON-LD 与 noscript 爬虫可读摘要（对正常 JS 用户零影响）
html = (out / "index.html").read_text(encoding="utf-8")
html = re.sub(r'(href|src)="/(?!/)', r'\1="./', html)
html = re.sub(r'srcset="([^"]*)"', lambda m: 'srcset="' + re.sub(r'(^|,\s*)/(?!/)', r'\1./', m.group(1)) + '"', html)
html = html.replace('content="/icon-512.png"', f'content="{SITE_ORIGIN}/icon-512.png"')

home_ld = json.dumps(
    [
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": "收息佬",
            "alternateName": "收息佬红利计算器",
            "url": f"{SITE_ORIGIN}/",
            "applicationCategory": "FinanceApplication",
            "operatingSystem": "Web, macOS, Windows, Android",
            "description": "专注红利投资研究的工具，覆盖 A 股、B 股、港股与红利 ETF，提供股息率与买入参考价测算、公司体检五项评级、含息持仓与红利税计算、分红日历及红利入门课堂。",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "CNY"},
        },
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in SEO_FAQS
            ],
        },
    ],
    ensure_ascii=False,
)
seo_head = (
    f'<script src="./pwa.js" defer></script>\n'
    f'<link rel="canonical" href="{SITE_ORIGIN}/">\n'
    f'<link rel="preload" href="./data/pool.json" as="fetch" crossorigin>\n'
    f'<meta property="og:url" content="{SITE_ORIGIN}/">\n'
    f'<script type="application/ld+json">{home_ld}</script>'
)
if '<meta charset="utf-8">' in html:
    html = html.replace('<meta charset="utf-8">', '<meta charset="utf-8">\n' + seo_head, 1)
else:
    html = html.replace("<head>", "<head>\n" + seo_head, 1)

top_links = "".join(
    f'<li><a href="./stock/{esc(s["code"])}/">{esc(s["name"])}（{esc(s["code"])}）— 股息率 {esc(fmt_pct(s.get("yield"), 2))}</a></li>'
    for s in sorted(pool["stocks"], key=lambda x: x.get("yield") or 0, reverse=True)[:24]
)
noscript_block = (
    f'<noscript><section style="max-width:860px;margin:24px auto;padding:16px;font-family:sans-serif">'
    f'<h1>收息佬 · 红利股息率计算器、公司体检与持仓工具</h1>'
    f'<p>覆盖 {len(pool["stocks"])} 只 A 股、B 股、港股与红利 ETF（数据截至 {esc(updated)}），易用无广告，数据只留在本机不上传。</p>'
    f'<p><a href="./learn/">阅读 11 课红利投资入门课堂</a></p>'
    f'<h2>部分红利标的速览</h2><ul>{top_links}</ul></section></noscript>'
)
html = html.replace("</body>", noscript_block + "\n</body>", 1)
(out / "index.html").write_text(html, encoding="utf-8")

# 2. 生成静态个股 SEO 着陆页 (/stock/<code>/index.html) 与红利课堂导览页 (/learn/index.html)
by_ind = {}
for st in pool["stocks"]:
    by_ind.setdefault(st.get("industry", ""), []).append(st)
for lst in by_ind.values():
    lst.sort(key=lambda x: x.get("yield") or 0, reverse=True)

sitemap_urls = [
    (f"{SITE_ORIGIN}/", updated_date, "daily", "1.0"),
    (f"{SITE_ORIGIN}/learn/", updated_date, "weekly", "0.9"),
]
pool_codes = {s["code"] for s in pool["stocks"]}
stock_pages = 0
for st in pool["stocks"]:
    code = st["code"]
    df = d / "stocks" / f"{code}.json"
    detail = json.loads(df.read_text(encoding="utf-8")) if df.exists() else {}
    peers = [p for p in by_ind.get(st.get("industry", ""), []) if p["code"] != code][:8]
    sdir = out / "stock" / code
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "index.html").write_text(render_stock_seo_page(st, detail, peers, pool_codes), encoding="utf-8")
    sitemap_urls.append((f"{SITE_ORIGIN}/stock/{code}/", st.get("date") or updated_date, "daily", "0.8"))
    stock_pages += 1

learn_dir = out / "learn"
learn_dir.mkdir(parents=True, exist_ok=True)
(learn_dir / "index.html").write_text(render_learn_seo_page(), encoding="utf-8")

# 3. 生成 robots.txt 与 sitemap.xml
(out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_ORIGIN}/sitemap.xml\n", encoding="utf-8")
sm_items = "\n".join(
    f"  <url><loc>{esc(loc)}</loc><lastmod>{esc(mod)}</lastmod><changefreq>{freq}</changefreq><priority>{prio}</priority></url>"
    for loc, mod, freq, prio in sitemap_urls
)
(out / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    f"{sm_items}\n"
    "</urlset>\n",
    encoding="utf-8",
)

m = out / "manifest.webmanifest"
m.write_text(
    m.read_text(encoding="utf-8")
    .replace('"start_url": "/"', '"start_url": "./"')
    .replace('"scope": "/"', '"scope": "./"')
    .replace('"/icon-', '"./icon-'),
    encoding="utf-8",
)
# EdgeOne Pages 配置:全站加 HSTS(浏览器之后只走 https),manifest 用正确的类型
(out / "edgeone.json").write_text(
    json.dumps(
        {
            "headers": [
                {"source": "/*", "headers": [{"key": "Strict-Transport-Security", "value": "max-age=31536000"}]},
                {"source": "/manifest.webmanifest", "headers": [{"key": "Content-Type", "value": "application/manifest+json"}]},
            ]
        },
        ensure_ascii=False,
        indent=1,
    ),
    encoding="utf-8",
)
(out / ".nojekyll").write_text("")
print(
    "网页版已生成:",
    out,
    f"({len(pool['stocks'])} 只股票, {stock_pages} 个静态个股 SEO 页, sitemap {len(sitemap_urls)} 条, 数据截至 {updated})",
)
