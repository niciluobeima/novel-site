# -*- coding: utf-8 -*-
"""检查 books.js 各卷章节列表（标题+数量）"""
import re, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

with open("js/books.js", encoding="utf-8") as f:
    c = f.read()

for slug in ("jinshi-v1", "jinshi-v2"):
    m = re.search(r'window\.BOOKS\["' + slug + r'"\] = \{(.*?)\n\s*\};', c, re.S)
    if not m:
        print(f"❌ 未找到 {slug}")
        continue
    block = m.group(1)
    titles = re.findall(r'title:\s*"((?:[^"\\]|\\.)*)",\s*content', block)
    print(f"\n=== {slug}: {len(titles)} 章 ===")
    for t in titles[:5]:
        print("  前:", t)
    print("  ...")
    for t in titles[-3:]:
        print("  尾:", t)
