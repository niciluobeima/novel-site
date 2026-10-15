# -*- coding: utf-8 -*-
"""
一次性脚本：清空站点旧烬世数据。
1. books.source.js 中删除 window.BOOKS["jinshi"] 整块（第15行起，到下一个 window.BOOKS["nily"] 或 IIFE 前）
2. novels.js 中删除 id: "jinshi" 的整个对象条目
"""
import os, re, json, shutil, datetime

SITE_JS = r"C:/Users/Administrator/Desktop/调屏和项目/novel-site/js"
BOOKS_PATH = os.path.join(SITE_JS, "books.source.js")
NOVELS_PATH = os.path.join(SITE_JS, "novels.js")

def backup(path):
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    shutil.copy2(path, path + f".bak.{ts}")
    print(f"  备份 -> {path}.bak.{ts}")

# ========== 1. books.source.js ==========
print("=== 清理 books.source.js ===")
with open(BOOKS_PATH, encoding="utf-8") as f:
    text = f.read()

marker = 'window.BOOKS["jinshi"]'
start = text.find(marker)
iife = text.rfind('})();')
if start == -1 or iife == -1 or start > iife:
    raise RuntimeError("未找到 jinshi 块或 IIFE 标记")

# 找下一个 window.BOOKS[ 块（即 nily）
next_marker = 'window.BOOKS["nily"]'
next_pos = text.find(next_marker, start + len(marker))
# 同时检查工具函数位置（工具函数在 jinshi 块之后、nily 块之前）
# 从 start 往回找块起始：jinshi 块的起始就是 marker 所在行的行首
line_start = text.rfind("\n", 0, start) + 1
# 块结束：找 marker 后的第一个 "};\n" 后紧跟工具函数的位置
# 更稳健：找下一个 window.BOOKS[ 或 IIFE 前最近的 "};" 结束
if next_pos != -1:
    end_search_zone = text[next_pos:next_pos+50]
    # 找 start 到 next_pos 之间最后出现的 "};" —— 那是 jinshi 块结束
    seg = text[start:next_pos]
    # 工具函数可能在 jinshi 块与 nily 之间，需保留工具函数
    # 定位 jinshi 块的 "};" 结束：从 start 开始找 "};" 后面紧跟空行或注释（工具函数前）
    # 用大括号配对更安全
    pass

# 用大括号配对定位 jinshi 对象的结束
brace_start = text.find("{", start)
depth = 0
i = brace_start
while i < len(text):
    c = text[i]
    if c == '"':
        # 跳过字符串
        i += 1
        while i < len(text):
            if text[i] == "\\":
                i += 2
                continue
            if text[i] == '"':
                break
            i += 1
    elif c == "{":
        depth += 1
    elif c == "}":
        depth -= 1
        if depth == 0:
            break
    i += 1

# 现在 i 指向 jinshi 对象的结束 "}"，后面应跟 ";" 
semi = text.find(";", i)
block_end = semi + 1  # 包含分号

jinshi_block = text[line_start:block_end]
print(f"  定位 jinshi 块: 行 {text[:line_start].count(chr(10))+1} ~ 字符 {line_start}~{block_end}")
print(f"  块内容长度: {len(jinshi_block)} 字节")
print(f"  块开头: {jinshi_block[:60]!r}")
print(f"  块结尾: {jinshi_block[-40:]!r}")

# 删除该块
new_text = text[:line_start] + text[block_end:]
backup(BOOKS_PATH)
with open(BOOKS_PATH, "w", encoding="utf-8") as f:
    f.write(new_text)
print(f"  ✅ 已删除 jinshi 块，新文件 {len(new_text)} 字节（原 {len(text)} 字节）")

# ========== 2. novels.js ==========
print("\n=== 清理 novels.js ===")
with open(NOVELS_PATH, encoding="utf-8") as f:
    ntext = f.read()

# 找到 jinshi 对象：从 id: "jinshi" 开始，用大括号配对定位
jpos = ntext.find('id: "jinshi"')
if jpos == -1:
    raise RuntimeError("novels.js 中未找到 jinshi 条目")
# 从该位置往回找到对象起始 "{"（行首）
obj_line_start = ntext.rfind("\n", 0, jpos) + 1
# 找对象起始 {
obj_brace = ntext.find("{", obj_line_start)
depth = 0
i = obj_brace
while i < len(ntext):
    c = ntext[i]
    if c == '"':
        i += 1
        while i < len(ntext):
            if ntext[i] == "\\":
                i += 2
                continue
            if ntext[i] == '"':
                break
            i += 1
    elif c == "{":
        depth += 1
    elif c == "}":
        depth -= 1
        if depth == 0:
            break
    i += 1
obj_end = i + 1  # 包含 "}"
# 对象后面可能有逗号
comma = ntext.find(",", obj_end)
# 只吃掉紧跟的逗号（如果是同一行或仅空白后）
after = ntext[obj_end:obj_end+5]
print(f"  对象后内容: {after!r}")
if after.lstrip().startswith(","):
    # 找到逗号位置（跳过空白）
    k = obj_end
    while k < len(ntext) and ntext[k] in " \t\r\n":
        k += 1
    comma_pos = k if ntext[k] == "," else None
    if comma_pos is not None:
        obj_end2 = comma_pos + 1
    else:
        obj_end2 = obj_end
else:
    obj_end2 = obj_end

# 从行首到 obj_end2 删除
new_ntext = ntext[:obj_line_start] + ntext[obj_end2:]
backup(NOVELS_PATH)
with open(NOVELS_PATH, "w", encoding="utf-8") as f:
    f.write(new_ntext)
print(f"  ✅ 已删除 jinshi 条目，新文件 {len(new_ntext)} 字节（原 {len(ntext)} 字节）")
print("\n完成")
