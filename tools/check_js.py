"""Check every production web/**/*.js and executable inline HTML script with Node.

Usage: python3 tools/check_js.py (requires node on PATH; no server or npm packages).
JSON/importmap script blocks are data and are intentionally excluded.
"""
from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
JS_TYPES = {"", "module", "text/javascript", "application/javascript", "text/ecmascript", "application/ecmascript"}


class Scripts(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.current = None
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "script":
            attrs = dict(attrs)
            kind = (attrs.get("type") or "").strip().lower()
            self.current = [self.getpos()[0], kind, [], "src" in attrs]

    def handle_data(self, data):
        if self.current is not None:
            self.current[2].append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self.current is not None:
            line, kind, chunks, external = self.current
            if not external and kind in JS_TYPES:
                self.scripts.append((line, kind, "".join(chunks)))
            self.current = None


def main():
    if not shutil.which("node"):
        sys.exit("缺少 node：请安装 Node.js 后重试。")
    failures, count = [], 0
    for file in sorted((ROOT / "web").rglob("*.js")):
        count += 1
        result = subprocess.run(["node", "--check", str(file)], capture_output=True, text=True)
        if result.returncode:
            failures.append((str(file.relative_to(ROOT)), result.stderr.strip()))
    for file in sorted((ROOT / "web").rglob("*.html")):
        parser = Scripts()
        parser.feed(file.read_text(encoding="utf-8"))
        if parser.current is not None:
            failures.append((str(file.relative_to(ROOT)), "未闭合的 script 标签"))
        for line, kind, script in parser.scripts:
            count += 1
            args = ["node", "--check"]
            if kind == "module":
                args.append("--input-type=module")
            result = subprocess.run(args, input=script, capture_output=True, text=True)
            if result.returncode:
                failures.append((f"{file.relative_to(ROOT)}:{line} inline", result.stderr.strip()))
    if not count:
        sys.exit("失败：未找到任何生产 JavaScript。")
    for label, error in failures:
        print(f"FAIL {label}\n{error}")
    print(f"JS 语法检查：{count} 个文件/内联脚本，{len(failures)} 个失败")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
