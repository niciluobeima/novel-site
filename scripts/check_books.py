# -*- coding: utf-8 -*-
"""数据完整性检查：books.js 各卷章节列表（标题+数量）与 novels.js 声明章节数逐一比对

用 Node 的 JS 引擎加载 books.js 与 novels.js：
- 输出《烬世：灰域觉醒》(jinshi) 各卷章节标题与数量；
- 遍历 novels.js 中每一本书，将其声明的 chapters 与实际章节数比对。
"""
import subprocess, sys, json, io, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
books_js = os.path.join(ROOT, "js", "books.js")
novels_js = os.path.join(ROOT, "js", "novels.js")

node_script = r"""
const fs = require('fs');
const vm = require('vm');
const ctx = { window: {} };
ctx.window.BOOKS = {};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), ctx); // books.js
vm.runInContext(fs.readFileSync(process.argv[2], 'utf8'), ctx); // novels.js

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

// 遍历所有书：novels.js 声明的章节数 vs books.js 实际章节数
const novels = ctx.window.NOVELS || [];
const checks = novels.map(n => {
  const b = ctx.window.BOOKS[n.slug];
  let actual = 0;
  if (b && b.volumes) actual = b.volumes.reduce((s, v) => s + (v.chapters || []).length, 0);
  else if (b && b.chapters) actual = b.chapters.length;
  return { slug: n.slug, name: n.name, declared: n.chapters, actual };
});

console.log(JSON.stringify({ volumes: vols, total, checks }));
"""

try:
    proc = subprocess.run(
        ["node", "-e", node_script, books_js, novels_js],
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

print(f"\n✅ 《烬世：灰域觉醒》共 {len(data['volumes'])} 卷，{data['total']} 章")

# 逐本书校验 novels.js 声明章节数
print("\n---- novels.js 声明 vs 实际 ----")
all_ok = True
for c in data["checks"]:
    ok = c["declared"] == c["actual"]
    all_ok = all_ok and ok
    print(f"{c['slug']}（{c['name']}）: 声明 {c['declared']} 章 / 实际 {c['actual']} 章 → {'✅ 一致' if ok else '❌ 不一致！'}")

if not all_ok:
    print("\n⚠️ 存在不一致的书籍，请检查 novels.js 的 chapters 字段。")
    sys.exit(1)
else:
    print("\n✅ 全部书籍章节数一致")