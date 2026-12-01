"""Create fresh synthetic review HOME and source data/ for an isolated PWA build.

No app imports, network, source data reads, holdings copies, backups or access files.
Existing destinations (including symlinks) are refused; this tool never resets data.
Usage: python3 tools/prepare_review.py [--check]
"""
import argparse
import csv
from datetime import date
import io
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
REVIEW_HOME = ROOT / ".review" / "home"
SEED_DATA = ROOT / "data"
AS_OF = "2026-11-20"
MARKER = {"synthetic": True, "purpose": "NEW SYNTHETIC REVIEW DATA ONLY; NOT REAL HOLDINGS", "as_of": AS_OF,
          "generator": "tools/prepare_review.py", "network": False}
STOCKS = [
    ("600941", "合成通信", "通信", "a", "CNY", 1, 96),
    ("601088", "合成能源", "煤炭", "a", "CNY", 1, 32),
    ("601398", "合成银行", "银行", "a", "CNY", 1, 6.8),
    ("00941", "合成港股通信", "通信", "hk", "HKD", 0.92, 78),
    ("01088", "合成港股能源", "煤炭", "hk", "HKD", 0.92, 26),
    ("563020", "合成红利ETF", "ETF", "a", "CNY", 1, 1.25),
    ("900905", "合成美元B股", "制造", "b", "USD", 7.2, 0.65),
    ("000333", "合成多风险制造", "制造", "a", "CNY", 1, 65),
    ("00700", "合成超长名称用于手机窄屏换行与风险文字排版验证的互联网股份", "互联网", "hk", "HKD", 0.92, 320),
    ("601318", "合成资料缺失保险", "保险", "a", "CNY", 1, 42),
]


def synthetic_holdings():
    return {
        "_synthetic": True,
        "settings": {"capital": 800000, "portfolioPrincipal": 800000, "maxPct": 15,
                     "guideHide": True, "autoRefresh": False,
                     "favorites": ["600941", "601318", "00700", "000333"],
                     "overrides": {"000333": 6}, "removed": []},
        "lots": [
            {"id": "syn-a1", "code": "600941", "date": "2025-02-01", "price": 88, "shares": 1000},
            {"id": "syn-a2", "code": "600941", "date": "2025-05-20", "price": 90, "shares": 300},
            {"id": "syn-a3", "code": "601088", "date": "2024-03-15", "price": 27.5, "shares": 2000},
            {"id": "syn-a4", "code": "601398", "date": "2025-08-05", "price": 6.1, "shares": 10000},
            {"id": "syn-h1", "code": "00941", "date": "2025-04-02", "price": 73, "shares": 1000},
            {"id": "syn-h2", "code": "01088", "date": "2024-03-01", "price": 20, "shares": 2000},
            {"id": "syn-e1", "code": "563020", "date": "2025-05-01", "price": 1.1, "shares": 20000},
            {"id": "syn-b1", "code": "900905", "date": "2025-06-01", "price": 0.5, "shares": 5000},
        ],
        "sells": [
            {"id": "syn-s1", "code": "601088", "date": "2025-06-01", "price": 40, "shares": 500},
            {"id": "syn-s2", "code": "600941", "date": "2025-07-10", "price": 98, "shares": 400},
        ],
        "divs": [
            {"id": "syn-d1", "code": "600941", "ex": "2025-07-10", "date": "2025-07-15", "amount": 1234.51, "note": "合成部分卖出校准"},
            {"id": "syn-d2", "code": "601398", "ex": "2026-07-10", "date": "2026-07-15", "amount": 0, "note": "合成实收零值"},
            {"id": "syn-d3", "code": "900905", "ex": "2026-07-10", "date": "2026-07-15", "amount": 90.01, "note": "合成B股税后美元"},
        ],
    }


def detail_for(row):
    code, name, industry, market, ccy, fx, price = row
    missing, risky, etf = code == "601318", code == "000333", industry == "ETF"
    dps = round(price * 0.055, 6)
    ys = {"15": 0.035, "30": 0.045, "50": 0.055, "70": 0.065, "85": 0.075}
    zones = {"heavy": dps / .075, "buy": dps / .065, "hold": dps / .045, "profit": dps / .035, "y": ys}
    months = [f"{y}-{m:02d}" for y in range(2021, 2027) for m in range(1, 13) if f"{y}-{m:02d}" <= "2026-10"]
    monthly = [[m, round(85 + i * .45, 2), round(85 + i * .7, 2), round(price * (.8 + i * .003), 4)] for i, m in enumerate(months)]
    yseries = [[m, round(.045 + (i % 12) * .002, 5)] for i, m in enumerate(months)]
    annual = [{"year": y, "dps": round(dps * (1 + (y - 2025) * .03), 6), "n": 2,
               "close": round(price * .9, 4), "yield": .055, "payout": 1.25 if risky else .55, "partial": False} for y in range(2021, 2026)]
    records = [{"period": f"{y-1}-12-31", "plan": "合成每10股派息", "cash10": round(dps * 5, 6), "bonus10": 0,
                "reg": f"{y}-07-09", "ex": f"{y}-07-10", "progress": "实施"} for y in range(2021, 2027)]
    fin = [{"year": y, "np": 100 + (y - 2021) * 5, "np_yoy": -.3 if risky else .05, "roe": .12, "debt": .45,
            "eps": round(dps / .55, 5), "bvps": price / 1.2, "ocf_ps": dps * 1.5,
            "cash_conv": .4 if risky else 1.2, "dps": dps, "payout": 1.25 if risky else .55, "cover": .7 if risky else 1.5} for y in range(2021, 2026)]
    lights = {k: {"lv": "r" if risky and k in {"div", "earn", "safe"} else "g", "head": "合成风险" if risky else "合成正常",
                  "text": "合成案例：分红率超过100%、盈利下滑且现金流覆盖不足，用于长风险文字和多红灯验证。" if risky else "固定合成财务指标，仅供界面验收。"}
              for k in ["div", "earn", "stab", "safe", "val"]}
    health = {"fin": fin, "pe": {"now": 12, "pct": .4, "med": 15, "series": [[m, 12 + i % 3] for i, m in enumerate(months)]},
              "pb": {"now": 1.2, "pct": .4, "med": 1.5, "series": [[m, 1.2 + (i % 3) * .1] for i, m in enumerate(months)]},
              "ttm_eps": dps / .55, "bvps": price / 1.2, "lights": lights,
              "latest": {"period": "2026-09-30", "ytd_yoy": .05, "ttm_np": 125, "ttm_yoy": -.3 if risky else .05},
              "basis": "PB" if industry in {"银行", "保险"} else "PE", "is_fin": industry in {"银行", "保险"}}
    tech = {k: {"close": price, "mid": price * 1.05, "up": price * 1.2, "low": price * .9, "pos": .4,
                "to_low": -.1, "to_mid": .05, "ma60": price * 1.03, "to_ma60": .03, "squeeze": False} for k in ["d", "w", "m"]}
    return {"_synthetic": True, "code": code, "name": name, "industry": industry, "market": market, "ccy": ccy, "fx": fx,
            "price": price, "date": AS_OF, "ttm_dps": 0 if missing else dps, "yield": None if missing else .055,
            "zones": None if missing else zones, "status": "无足够数据" if missing else "持有区", "pct_rank": None if missing else .5,
            "freq": "无规律" if missing else "年2次 · 3月、7月", "freq_n": 0 if missing else 2, "months": [] if missing else [3, 7],
            "consec": 0 if missing else 5, "annual": [] if missing else annual, "records": [] if missing else records, "pending": [],
            "monthly": monthly, "yield_series": [] if missing else yseries,
            "ret": {"years": 5.8, "price": .2, "total": .5, "price_cagr": .032, "total_cagr": .072},
            "dps_cagr": None if missing else .03, "last_events": [] if missing else [[r["ex"], r["cash10"] / 10] for r in records],
            "forward": [], "base_year": None if missing or etf or market != "a" else 2025,
            "avg3_dps": 0 if missing else dps * .95, "zones_avg_y": None if missing else ys,
            "yield_series_avg": [] if missing else yseries, "health": None if missing or etf else health,
            "tech": None if missing else tech}


def build_fixture():
    details = [detail_for(row) for row in STOCKS]
    keys = ["code", "name", "industry", "market", "ccy", "fx", "price", "date", "ttm_dps", "base_year", "avg3_dps", "zones_avg_y", "yield",
            "status", "pct_rank", "zones", "freq", "consec", "dps_cagr"]
    summaries = []
    for d in details:
        health = d["health"]
        summaries.append({**{k: d[k] for k in keys}, "_synthetic": True, "lights": {k: v["lv"] for k, v in health["lights"].items()} if health else None,
                          "payout": health["fin"][-1]["payout"] if health else None,
                          "price_cagr": d["ret"]["price_cagr"], "total_cagr": d["ret"]["total_cagr"], "pending": 0})
    pool = {"_synthetic": True, "updated": AS_OF + " 16:00", "stocks": summaries}
    return details, pool, synthetic_holdings()


def assert_past_dates(value):
    if isinstance(value, dict):
        for item in value.values():
            assert_past_dates(item)
    elif isinstance(value, list):
        for item in value:
            assert_past_dates(item)
    elif isinstance(value, str) and re.match(r"^\d{4}-\d{2}-\d{2}(?:$|[ T])", value):
        if date.fromisoformat(value[:10]) >= date.today():
            raise ValueError(f"合成日期必须早于今天：{value}")


def outputs():
    details, pool, holdings = build_fixture()
    assert_past_dates([details, pool, holdings, MARKER])
    data_files = {".synthetic-review.json": MARKER, "pool.json": pool,
                  "status.json": {"running": False, "done": len(details), "total": len(details), "current": "", "errors": {}, "finished": AS_OF + " 16:00:00"}}
    data_files.update({f"stocks/{d['code']}.json": d for d in details})
    files = {base / name: json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
             for base in [REVIEW_HOME / "data", SEED_DATA] for name, value in data_files.items()}
    files[REVIEW_HOME / "holdings.json"] = json.dumps(holdings, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    files[REVIEW_HOME / ".synthetic-review.json"] = json.dumps(MARKER, ensure_ascii=False, indent=2) + "\n"
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["code", "name", "industry"])
    writer.writerows((row[0], row[1], row[2]) for row in STOCKS)
    files[REVIEW_HOME / "stocks.csv"] = buf.getvalue()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify generated files exactly; never write")
    args = parser.parse_args()
    files = outputs()
    if args.check:
        mismatches = [str(p.relative_to(ROOT)) for p, text in files.items() if p.is_symlink() or not p.is_file() or p.read_text(encoding="utf-8") != text]
        if mismatches:
            sys.exit("夹具有差异或缺失（服务写入后可能正常变化）：" + ", ".join(mismatches))
        print(f"合成夹具一致：{len(files)} 个文件，10 只 A/B/H/ETF 案例，全部日期早于今天。")
        return
    if (ROOT / ".review").is_symlink():
        sys.exit("拒绝：.review 不能为符号链接。")
    for destination in [REVIEW_HOME, SEED_DATA]:
        if destination.exists() or destination.is_symlink():
            sys.exit(f"拒绝覆盖已有目录：{destination}。请人工核对；本工具不会删除或重置数据。")
    REVIEW_HOME.mkdir(parents=True, exist_ok=False)
    SEED_DATA.mkdir(exist_ok=False)
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8") as stream:
            stream.write(text)
    print(f"已新建纯合成 HOME：{REVIEW_HOME}\n已新建纯合成 PWA 数据：{SEED_DATA}\n共 {len(files)} 个文件；未读取真实持仓、备份、密码或联网。")


if __name__ == "__main__":
    main()
