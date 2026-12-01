"""Offline differential tests of ACTUAL old/new production financial declarations.

Requires Python 3.10+ and Node.js; no server, browser, npm packages or network.
Usage: python3 tools/financial_regression.py [--baseline /path/to/source]
Functions may live in inline HTML or web/*.js after the redesign. Missing or
ambiguous declarations fail; algorithms are extracted, never reimplemented here.
"""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
BASELINE = Path("/Users/chenjialei/Documents/收息佬-本机归档/1.8.1-源码基线-20261125-211641/source")
NAMES = ["dayDiff", "taxRate", "taxOf", "fxOf", "cnyView", "applySells", "dividendLedger", "portfolioBook", "readMoneyAmount"]


class InlineScripts(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.active = False
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "script":
            attrs = dict(attrs)
            self.active = "src" not in attrs and (attrs.get("type") or "").lower() in {"", "module", "text/javascript", "application/javascript"}

    def handle_data(self, data):
        if self.active:
            self.scripts.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "script":
            self.active = False


def balanced_end(source, start, function):
    """Balance delimiters, excluding quoted strings and comments in core code.

    Financial declarations contain no regex literals or interpolated templates;
    reject those rather than risk silently extracting a different function.
    """
    stack, quote, escaped, comment = [], None, False, None
    body_seen = False
    i = start
    while i < len(source):
        char, pair = source[i], source[i:i + 2]
        if comment == "line":
            if char == "\n":
                comment = None
        elif comment == "block":
            if pair == "*/":
                comment = None
                i += 1
        elif quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
            elif quote == "`" and pair == "${":
                raise ValueError("财务提取器不支持插值模板，请扩展解析器后重跑。")
        elif pair in {"//", "/*"}:
            comment = "line" if pair == "//" else "block"
            i += 1
        elif char in "\"'`":
            quote = char
        elif char in "([{":
            stack.append(char)
            if function and char == "{" and len(stack) == 1:
                body_seen = True
        elif char in ")]}":
            if not stack or stack.pop() != {")": "(", "]": "[", "}": "{"}[char]:
                raise ValueError("财务函数括号不平衡。")
            if function and body_seen and not stack:
                return i + 1
        elif char == ";" and not stack and not function:
            return i + 1
        i += 1
    raise ValueError("未找到完整财务声明。")


def extract(root):
    sources = []
    for path in sorted((root / "web").rglob("*.html")):
        parser = InlineScripts()
        parser.feed(path.read_text(encoding="utf-8"))
        sources.extend((str(path.relative_to(root)), script) for script in parser.scripts)
    sources.extend((str(path.relative_to(root)), path.read_text(encoding="utf-8")) for path in sorted((root / "web").rglob("*.js")))
    declarations, origins = [], {}
    for name in NAMES:
        matches = []
        pattern = re.compile(r"(?m)^[ \t]*(?:(function)\s+" + re.escape(name) + r"\s*\(|(?:const|let)\s+" + re.escape(name) + r"\s*=)")
        for label, source in sources:
            for match in pattern.finditer(source):
                end = balanced_end(source, match.start(), bool(match.group(1)))
                matches.append((label, source[match.start():end].strip()))
        if len(matches) != 1:
            raise ValueError(f"{root}: {name} 必须有且只有一个生产声明，找到 {len(matches)} 个。")
        origins[name] = matches[0][0]
        declarations.append(matches[0][1])
    return "\n".join(declarations), origins


HARNESS = r"""
function cases() {
  const results = {};
  const fail = message => {throw new Error(message)};
  const equal = (actual, expected, label) => {
    if(JSON.stringify(actual)!==JSON.stringify(expected)) fail(label+': '+JSON.stringify(actual)+' != '+JSON.stringify(expected));
  };
  const close = (actual, expected, label) => {
    if(typeof actual!=='number'||!Number.isFinite(actual)||Math.abs(actual-expected)>1e-9) fail(label+': '+actual+' != '+expected);
  };
  const save = (label,value) => {results[label]=value};
  const A={code:'A',market:'a',industry:'通信',fx:1};
  const B={code:'B',market:'b',industry:'制造',fx:7.2};
  const H={code:'H',market:'hk',industry:'通信',fx:.92};
  const E={code:'E',market:'a',industry:'ETF',fx:1};
  const now='2025-02-10';
  const boundaries=[31,32,365,366];
  equal(boundaries.map(taxRate),[.2,.1,.1,0],'31/32/365/366税率');
  for(const [d,want] of [[A,[.2,.1,.1,0]],[B,[.1,.1,.1,.1]],[H,[0,0,0,0]],[E,[0,0,0,0]]]) {
    const actual=boundaries.map(n=>taxOf(d,n)); equal(actual,want,d.code+'税率'); save('tax '+d.code,actual);
  }
  equal(['2024-02-01','2024-02-02','2024-12-31','2025-01-01'].map(d=>dayDiff('2024-01-01',d)),boundaries,'闰年天数边界');
  save('leap days',boundaries.map(n=>taxOf(A,n)));

  const fifoInput={lots:[
    {id:'future',code:'A',date:'2025-04-01',price:30,shares:50},
    {id:'new',code:'A',date:'2025-02-01',price:20,shares:100},
    {id:'old',code:'A',date:'2025-01-01',price:10,shares:100},
    {id:'other',code:'B',date:'2025-01-01',price:5,shares:200}],
    sells:[{id:'second',code:'A',date:'2025-03-01',price:30,shares:100},{id:'first',code:'A',date:'2025-02-15',price:25,shares:150}]};
  const frozen=JSON.stringify(fifoInput), fifo=applySells(fifoInput);
  equal(JSON.stringify(fifoInput),frozen,'FIFO不得改写原始持仓');
  equal(fifo.real.map(s=>[s.id,s.portions.map(p=>[p.price,p.shares]),s.short]),
    [['first',[[10,100],[20,50]],0],['second',[[20,50]],50]],'FIFO按日期、跨批次、超卖缺口');
  equal(fifo.active.map(l=>[l.id,l.shares,l.orig]),[['future',50,50],['other',200,200]],'不可卖未来买入和其他代码');
  save('FIFO unsorted and short',fifo);

  const record={reg:'2025-01-31',ex:'2025-02-01',cash10:10};
  const active=[{date:'2025-01-31',shares:10},{date:'2025-02-01',shares:20}];
  const sales=[
    {id:'record-day',date:'2025-01-31',portions:[{date:'2025-01-01',shares:30}]},
    {id:'ex-day',date:'2025-02-01',portions:[{date:'2025-01-01',shares:40}]},
    {id:'after-ex',date:'2025-02-02',portions:[{date:'2025-01-01',shares:50}]},
    {id:'future',date:'2025-12-31',portions:[{date:'2025-01-01',shares:60}]}];
  const stock={...A,records:[record]};
  const summary=ledger=>({events:[...ledger.events].map(([ex,event])=>[ex,event.gross]),
    totals:[...ledger.totals].map(([key,total])=>[key===null?'active':key.id,total])});
  let ledger=dividendLedger(stock,active,sales,[],now);
  equal(ledger.events.get(record.ex).gross,100,'登记日归属合计');
  equal([...ledger.totals].map(([key,t])=>[key===null?'active':key.id,t.gross,t.tax,t.n]),
    [['active',10,2,1],['record-day',0,0,0],['ex-day',40,8,1],['after-ex',50,5,1]],'登记日买入、除息日卖出、31/32税率');
  save('register and ex date',summary(ledger));
  ledger=dividendLedger({...stock,records:[{...record,reg:null}]},active,sales,[],now);
  equal(ledger.events.get(record.ex).gross,100,'无登记日时用除息日前持有');
  save('missing register date fallback',summary(ledger));
  for(const [label,adjustments] of [
      ['actual zero',[{ex:record.ex,date:'2025-02-05',amount:0}]],
      ['future actual ignored',[{ex:record.ex,date:'2025-02-11',amount:1000}]],
      ['negative actual ignored',[{ex:record.ex,date:'2025-02-05',amount:-1}]]]) {
    ledger=dividendLedger(stock,active,sales,adjustments,now);
    const totals=[...ledger.totals.values()];
    equal(totals.map(t=>t.gross),label==='actual zero'?[0,0,0,0]:[10,0,40,50],label);
    equal(totals.map(t=>t.actual),label==='actual zero'?[1,0,1,1]:[0,0,0,0],label+'匹配笔数');
    equal(totals.map(t=>t.tax),[2,0,8,5],label+'A股补税保持估算口径');
    save(label,summary(ledger));
  }
  const portions=[{date:'2025-01-01',shares:1}];
  const partialSales=[{id:'s1',date:'2025-02-02',portions},{id:'s2',date:'2025-02-03',portions}];
  for(const [amount,want] of [[.01,[0,.01,0]],[.02,[.01,0,.01]]]) {
    ledger=dividendLedger(stock,portions,partialSales,[{ex:record.ex,date:'2025-02-05',amount}],now);
    const totals=[...ledger.totals.values()];
    equal(totals.map(t=>t.gross),want,'部分卖出累计舍入 '+amount);
    close(totals.reduce((sum,t)=>sum+t.gross,0),amount,'分摊后严格守恒');
    save('partial round '+amount,summary(ledger));
  }
  ledger=dividendLedger({...stock,records:[{...record,cash10:5},{...record,cash10:5},
    {ex:'2025-02-05',reg:'2025-02-04',cash10:10},{ex:'2025-02-11',cash10:10},{ex:'2025-02-07',cash10:0}]},portions,[],[],now);
  equal([...ledger.totals.values()].map(t=>[t.gross,t.n]),[[2,2]],'同除息日合并、未来及无现金事件不计');
  save('event aggregation',summary(ledger));

  const rawB={...B,price:2,ttm_dps:.1,avg3_dps:.09,histBuyPx:1.5,
    zones:{heavy:1,buy:2,hold:3,profit:4,y:{'50':.05}},forward:[{date:'2025-02-01',cash:.1}],records:[record]};
  const rawBefore=JSON.stringify(rawB), converted=cnyView(rawB);
  close(converted.price,14.4,'B股价格折算'); close(converted.records[0].cash10,72,'B股分红折算');
  close(converted.zones.buy,14.4,'B股区间折算'); close(converted.forward[0].cash,.72,'预计分红折算');
  equal(JSON.stringify(rawB),rawBefore,'折算不得改写原数据');
  ledger=dividendLedger(converted,portions,partialSales,[{ex:record.ex,date:'2025-02-05',amount:.01}],now,7.2);
  close([...ledger.totals.values()].reduce((s,t)=>s+t.gross,0),.072,'B股实收只折算一次');
  equal([...ledger.totals.values()].map(t=>t.tax),[0,0,0],'B股已实收不得重复扣税');
  save('B FX and actual withholding',summary(ledger));
  ledger=dividendLedger(converted,portions,partialSales,[],now,7.2);
  close([...ledger.totals.values()].reduce((s,t)=>s+t.tax,0),2.16,'B股估算固定10%税');
  save('B estimated withholding',summary(ledger));

  const pos=[{d:A,mv:120,cost:100,rc:{gross:0,tax:0}}];
  for(const input of [undefined,null,'',-1,'bad',Infinity]) {
    const book=portfolioBook(input,pos,[],{},false);
    equal(book,{principal:null,stock:120,issue:'unset'},'本金缺失或无效');
  }
  save('portfolio unset',portfolioBook(undefined,pos,[],{},false));
  equal(portfolioBook(0,[],[],{},false),{principal:0,stock:0,cash:0,assets:0,gain:0,weight:null,returnRate:null},'零本金零资产');
  save('portfolio zero',portfolioBook(0,[],[],{},false));
  equal(portfolioBook(10,pos,[],{},false),{principal:10,stock:120,cash:-90,issue:'negative'},'负现金隐藏总资产');
  save('portfolio negative cash',portfolioBook(10,pos,[],{},false));
  equal(portfolioBook(1000,pos,[],{},true),{principal:1000,stock:120,issue:'incomplete'},'不完整记录不估算总资产');
  save('portfolio incomplete',portfolioBook(1000,pos,[],{},true));
  const mix=[{d:A,mv:120,cost:100,rc:{gross:10,tax:2}},
    {d:H,mv:200,cost:150,rc:{gross:8,tax:0}}, {d:B,mv:72,cost:60,rc:{gross:7.2,tax:.72}}];
  const book=portfolioBook(1000,mix,[{code:'A',total:5},{code:'H',total:10},{code:'B',total:2}],{A,B,H},false);
  for(const [key,want] of Object.entries({stock:376,cash:742.04,assets:1118.04,gain:118.04,returnRate:.11804})) close(book[key],want,'混合市场组合 '+key);
  close(book.weight,376/1118.04,'仓位按总资产'); save('portfolio mixed A B H',book);
  close(portfolioBook('1000.006',[],[],{},false).cash,1000.01,'现金保留分');
  equal([0,'',-1,'abc','12.345'].map(readMoneyAmount),[0,null,null,null,12.35],'金额零值及无效值');
  save('money parsing',[0,'',-1,'abc','12.345'].map(readMoneyAmount));

  // Integrated FIFO -> calibrated dividend -> sale return -> portfolio cash.
  const integrated=applySells({lots:[{code:'A',date:'2025-01-01',price:10,shares:100}],
    sells:[{id:'integrated',code:'A',date:'2025-02-02',price:12,shares:40}]});
  ledger=dividendLedger(stock,integrated.active,integrated.real,[{ex:record.ex,date:'2025-02-05',amount:80}],now);
  const remaining=ledger.totals.get(null), sold=ledger.totals.get(integrated.real[0]);
  equal([remaining.gross,remaining.tax,sold.gross,sold.tax],[48,6,32,4],'综合部分卖出与实收分配');
  const integratedBook=portfolioBook(1000,[{d:A,mv:900,cost:600,rc:remaining}],
    [{code:'A',total:80+sold.gross-sold.tax}],{A},false);
  equal([integratedBook.cash,integratedBook.assets,integratedBook.gain],[556,1456,456],'综合财务账本');
  save('integrated FIFO dividend portfolio',{ledger:summary(ledger),book:integratedBook});
  return results;
}
const vm=require('node:vm');
const assert=require('node:assert/strict');
const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const run=(label,code)=>{
  try {
    return JSON.parse(vm.runInNewContext(code+'\nJSON.stringify(('+cases.toString()+')())',{}, {timeout:5000}));
  } catch(error) {throw new Error(label+': '+error.message, {cause:error})}
};
const old=run('baseline',input.old), current=run('new',input.current);
assert.deepStrictEqual(current,old,'新版与基线实际算法输出必须一致');
console.log('财务差分通过：'+Object.keys(old).length+'组明确预期 + 新旧输出逐项一致');
for(const name of Object.keys(old)) console.log('PASS '+name);
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    args = parser.parse_args()
    if not shutil.which("node"):
        sys.exit("缺少 Node.js；本测试不需要 Playwright 或服务。")
    try:
        old, old_origins = extract(args.baseline.resolve())
        current, current_origins = extract(ROOT)
    except (OSError, ValueError) as exc:
        sys.exit(f"财务核心提取失败：{exc}")
    for label, code, origins in [("baseline", old, old_origins), ("new", current, current_origins)]:
        print(f"{label}: SHA256 {hashlib.sha256(code.encode()).hexdigest()[:16]}，{len(origins)} 个真实生产声明", flush=True)
        print("  " + ", ".join(f"{name}@{origin}" for name, origin in origins.items()), flush=True)
    result = subprocess.run(["node", "-e", HARNESS], input=json.dumps({"old": old, "current": current}), text=True)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
