# -*- coding: utf-8 -*-
"""检查 books.js 合并书《烬世：灰域觉醒》各卷章节列表（标题+数量）

用 Node 的 JS 引擎加载 books.js，读取 volumes 结构，输出各卷章节标题。
"""
import subprocess, sys, json, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
books_js = os.path.join(ROOT, "js", "books.js")

node_script = r"""
const fs = require('fs');
const vm = require('vm');
const ctx = { window: {} };
ctx.window.BOOKS = {};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx);
const book = ctx.window.BOOKS['jinshi'];
if (!book) { console.log(JSON.stringify({ error: 'no jinshi' })); process.exit(1); }
if (!book.volumes) { console.log(JSON.stringify({ error: 'no volumes' })); process.exit(1); }
const vols = book.volumes.map((v, i) => ({
  index: i,
  name: v.name,
  count: v.chapters.length,
  first: v.chapters.slice(0, 5).map(c => c.title),
  last: v.chapters.slice(-3).map(c => c.title)
}));
const total = vols.reduce((s, v) => s + v.count, 0);
console.log(JSON.stringify({ volumes: vols, total }));
"""

try:
    proc = subprocess.run(
        ["node", "-e", node_script, books_js],
        capture_output=True, text=True, encoding="utf-8", timeout=30
    )
except Exception as e:
    print(f"❌ 调用 Node 失败: {e}")
    sys.exit(1)

if proc.returncode != 0:
    print("❌ Node 执行失败:")
    print(proc.stderr)
    sys.exit(1)

data = json.loads(proc.stdout)
if "error" in data:
    print(f"❌ {data['error']}")
    sys.exit(1)

for v in data["volumes"]:
    print(f"\n=== 第{v['index']+1}卷 {v['name']}: {v['count']} 章 ===")
    for t in v["first"]:
        print("  前:", t)
    print("  ...")
    for t in v["last"]:
        print("  尾:", t)

print(f"\n✅ 共 {len(data['volumes'])} 卷，{data['total']} 章")

# 校验 novels.js 声明章节数
novels_js = os.path.join(ROOT, "js", "novels.js")
with open(novels_js, encoding="utf-8") as f:
    n = f.read()
import re
nm = re.search(r'chapters:\s*(\d+)', n)
if nm:
    expected = int(nm.group(1))
    ok = expected == data["total"]
    print(f"novels.js 声明章节数: {expected} → {'✅ 一致' if ok else '❌ 不一致！'}")
else:
    print("⚠️ novels.js 未找到 chapters 字段")