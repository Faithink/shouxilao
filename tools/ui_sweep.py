"""Sweep a running *synthetic sandbox* on desktop and mobile.

Requires: pip install playwright; playwright install chromium.
Usage: python3 tools/ui_sweep.py http://127.0.0.1:8897
Overwrites sandbox holdings. Explicit loopback URL, non-8890 port and strict
/api/version sandbox=true are mandatory BEFORE any PUT. Never starts a service.
"""
import json
import sys
from urllib.parse import urlsplit

from prepare_review import synthetic_holdings
from review_guard import UnsafeReviewTarget, require_sandbox

SAMPLE = synthetic_holdings()

JS = r"""
async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const probs = [], lessons = [];
  const need = selector => {
    const element = document.querySelector(selector);
    if (!element) throw new Error('缺少关键 DOM: ' + selector + ' (' + location.hash + ')');
    return element;
  };
  const until = async (test, label) => {
    for (let i=0;i<150;i++) { if(test()) return; await wait(40); }
    throw new Error('页面状态超时: ' + label);
  };
  const dup = root => { const m = {}; root.querySelectorAll('[id]').forEach(e => m[e.id] = (m[e.id] || 0) + 1); return Object.entries(m).filter(([k, v]) => v > 1).map(([k]) => k) };
  const bad = t => (t.match(/undefined|NaN|Infinity|\[object|null%/g) || []);
  const chk = label => { const m = need('#main'); const b = bad(m.innerText); if (b.length) probs.push([label, '坏文本', b.slice(0, 3).join()]); const d = dup(m); if (d.length) probs.push([label, '重复id', d.join()]) };
  const overflow = label => {
    const root = need('#main'); let n = 0, ex = '';
    root.querySelectorAll('*').forEach(e => {
      if (e.closest('.tablewrap,.sx-hscroll,svg,.chips,.indstrip,.tabbar,.zonebar,.ruler')) return;
      const cs = getComputedStyle(e); if (cs.display === 'none' || cs.visibility === 'hidden') return;
      const r = e.getBoundingClientRect(); if (!r.width || !r.height) return;
      if (![...e.childNodes].some(x => x.nodeType === 3 && x.nodeValue.trim())) return;
      if (r.right > innerWidth + 1 || r.left < -1) { n++; ex = ex || e.className + ':' + e.textContent.trim().slice(0, 16) }
    });
    if (n) probs.push([label, '溢出屏幕', n + ' 处,如 ' + ex]);
    if (document.documentElement.scrollWidth > innerWidth+1) probs.push([label, '整页横向溢出', document.documentElement.scrollWidth]);
  };
  if (!state.pool || !Array.isArray(state.pool.stocks) || !state.pool.stocks.length) throw new Error('股票池为空或未加载');
  const codes=state.pool.stocks.map(s=>s.code);
  for(const code of ['600941','601088','601398','00941','01088','563020','900905','000333','00700','601318']) {
    if(!codes.includes(code)) throw new Error('缺少合成市场案例: '+code);
  }
  for (const c of codes) {
    location.hash = '#/stock/' + c;
    await until(()=>{const cr=document.querySelector('#main .crumb'), m=document.querySelector('#main'); return cr && m && m.innerText.includes(c)}, 'stock '+c);
    chk('stock ' + c); overflow('stock '+c);
  }
  location.hash = '#/';
  await until(()=>document.querySelector('#mkseg'), '股票池筛选');
  for (const mk of ['a', 'hk', 'etf', '']) {
    need('#mkseg [data-mk="' + mk + '"]').click(); await wait(250);
    for (const st of ['focus', 'pick', '', 's0', 's1', 's2', 's3', 's4']) {
      need('.chip[data-st="' + st + '"]').click(); await wait(150); chk('pool ' + mk + '/' + st); overflow('pool '+mk+'/'+st);
    }
  }
  for (const [hash, selector] of [['#/hold','#portfolio-settings'], ['#/learn','#toc'], ['#/settings','#rf']]) {
    location.hash = hash;
    await until(()=>document.querySelector(selector), hash);
    document.querySelectorAll('#main details').forEach(d => d.open = true);
    await wait(200); chk(hash); overflow(hash);
  }
  // Query links only AFTER returning to learn. Re-query every click; route renders replace nodes.
  location.hash = '#/learn';
  await until(()=>document.querySelector('#toc .tdots a[data-lesson]'), '课堂目录');
  const expected=['sec-0','sec-1','sec-2','sec-12','sec-5','sec-4','sec-13','sec-9','sec-6','sec-8','sec-faq'];
  const found=[...document.querySelectorAll('#toc .tdots a[data-lesson]')].map(a=>a.dataset.lesson);
  if(JSON.stringify(found)!==JSON.stringify(expected)) throw new Error('必须找到全部11课，实际: '+JSON.stringify(found));
  for (const id of expected) {
    need('#toc .tdots a[data-lesson="'+id+'"]').click();
    await until(()=>state.lesson===id && getComputedStyle(need('#'+id)).display!=='none', '课堂 '+id);
    await wait(100); chk('learn ' + id); overflow('learn '+id); lessons.push(id);
  }
  return {problems:probs, lessons, stocks:codes.length};
}
"""


def main():
    try:
        base = require_sandbox(sys.argv[1] if len(sys.argv) == 2 else None)
    except UnsafeReviewTarget as exc:
        sys.exit(str(exc))
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit('缺少 Playwright：pip install playwright && playwright install chromium')
    errors, out = [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for name, viewport in (("桌面", {"width": 1280, "height": 900}), ("手机", {"width": 375, "height": 812})):
            context = browser.new_context(viewport=viewport, service_workers="block")
            def route(request_route):
                target = urlsplit(request_route.request.url)
                origin = urlsplit(base)
                if (target.scheme, target.hostname, target.port) != (origin.scheme, origin.hostname, origin.port):
                    request_route.abort()
                elif target.path == "/api/update":
                    # Prevent automatic version polling from causing backend outbound requests.
                    request_route.fulfill(status=200, content_type="application/json", body='{"newer":false,"version":"synthetic-review"}')
                elif target.path in {"/api/refresh", "/api/lookup"}:
                    errors.append((name, "禁止联网接口", target.path))
                    request_route.abort()
                else:
                    request_route.continue_()
            context.route("**/*", route)
            page = context.new_page()
            page.on("pageerror", lambda error, n=name: errors.append((n, "pageerror", str(error)[:200])))
            page.on("console", lambda message, n=name: errors.append((n, "console.error", message.text[:200])) if message.type == "error" else None)
            try:
                # Re-confirm immediately before each write; API requests do not follow redirects.
                require_sandbox(base)
                result = context.request.put(base + "/api/holdings", data=json.dumps(SAMPLE),
                                             headers={"Content-Type": "application/json"}, max_redirects=0)
                if not result.ok:
                    raise RuntimeError("保存合成持仓失败: %s" % result.status)
                page.goto(base + "/#/")
                page.wait_for_selector("#main .sx-pool-head", timeout=15000)
                report = page.evaluate(JS)
                out += [(name,) + tuple(problem) for problem in report["problems"]]
                print(f'{name}：已扫描 {report["stocks"]} 只详情、32组筛选、3个主页面、{len(report["lessons"])}课')
            except Exception as exc:
                errors.append((name, "扫描失败", str(exc)[:500]))
            finally:
                context.close()
        browser.close()
    for error in errors + out:
        print("问题:", *error)
    print("\n扫描完成:%d 个问题" % (len(errors) + len(out)))
    return 1 if errors or out else 0


if __name__ == "__main__":
    sys.exit(main())
