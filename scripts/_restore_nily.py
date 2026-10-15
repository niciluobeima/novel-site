# -*- coding: utf-8 -*-
"""
修复 novels.js：从备份中提取 nily 对象，恢复到当前 novels.js。
当前 novels.js 只剩空数组 window.NOVELS = [];
"""
import os, re, shutil, datetime

SITE_JS = r"C:/Users/Administrator/Desktop/调屏和项目/novel-site/js"
NOVELS_PATH = os.path.join(SITE_JS, "novels.js")
BAK = os.path.join(SITE_JS, "novels.js.bak.20261014_151926")

with open(BAK, encoding="utf-8") as f:
    bak = f.read()

# 提取 nily 对象：从 id: "nily" 行首的 { 到匹配的 }
jpos = bak.find('id: "nily"')
assert jpos != -1, "备份中找不到 nily"
line_start = bak.rfind("\n", 0, jpos) + 1
# 对象从 { 开始（该行以 { 开头，可能带缩进）
brace = bak.find("{", line_start)
depth = 0
i = brace
while i < len(bak):
    c = bak[i]
    if c == '"':
        i += 1
        while i < len(bak):
            if bak[i] == "\\":
                i += 2
                continue
            if bak[i] == '"':
                break
            i += 1
    elif c == "{":
        depth += 1
    elif c == "}":
        depth -= 1
        if depth == 0:
            break
    i += 1
obj_end = i + 1  # 包含 }
nily_obj = bak[line_start:obj_end]
print("提取的 nily 对象：")
print(nily_obj[:300])
print("...")
print(nily_obj[-100:])

# 当前 novels.js 结构：window.NOVELS = [];
with open(NOVELS_PATH, encoding="utf-8") as f:
    cur = f.read()

new = cur.replace("window.NOVELS = [];", "window.NOVELS = [\n" + nily_obj + "\n];")
assert new != cur, "替换失败"

shutil.copy2(NOVELS_PATH, NOVELS_PATH + ".bak.fix")
with open(NOVELS_PATH, "w", encoding="utf-8") as f:
    f.write(new)
print("\n✅ 已恢复 nily 条目")
