# -*- coding: utf-8 -*-
"""
一次性脚本：从 books.source.js 与 novels.js 中删除 wdtfmysx（我的天赋没有上限旧脏数据）
和 wycbzwx（我以残碑镇万仙旧脏数据）两本书的全部数据。
原理同 _remove_jinshi.py：大括号配对定位对象块，整块删除。
"""
import os, re, datetime, shutil

SITE_JS = r"C:/Users/Administrator/Desktop/调屏和项目/novel-site/js"
BOOKS_PATH = os.path.join(SITE_JS, "books.source.js")
NOVELS_PATH = os.path.join(SITE_JS, "novels.js")
DIRTY_SLUGS = ["wdtfmysx", "wycbzwx"]

def backup(path):
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    shutil.copy2(path, path + f".bak.{ts}")
    print(f"  备份 -> {os.path.basename(path)}.bak.{ts}")

def find_obj_end(text, brace_pos):
    """从 { 开始，大括号配对定位对象结束 } 的位置（返回 } 的索引）"""
    depth = 0
    i = brace_pos
    while i < len(text):
        c = text[i]
        if c == '"':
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
                return i
        i += 1
    return -1

# ========== 1. books.source.js ==========
print("=== 清理 books.source.js ===")
with open(BOOKS_PATH, encoding="utf-8") as f:
    text = f.read()

for slug in DIRTY_SLUGS:
    marker = f'window.BOOKS["{slug}"]'
    start = text.find(marker)
    if start == -1:
        print(f"  [{slug}] 未找到，跳过")
        continue
    line_start = text.rfind("\n", 0, start) + 1
    brace_start = text.find("{", start)
    if brace_start == -1:
        print(f"  [{slug}] 未找到对象起始 {{")
        continue
    obj_end = find_obj_end(text, brace_start)
    if obj_end == -1:
        print(f"  [{slug}] 大括号配对失败")
        continue
    semi = text.find(";", obj_end)
    block_end = semi + 1 if semi != -1 else obj_end + 1
    block = text[line_start:block_end]
    print(f"  [{slug}] 删除块: {len(block)} 字节, 开头={block[:50]!r}")
    text = text[:line_start] + text[block_end:]

backup(BOOKS_PATH)
with open(BOOKS_PATH, "w", encoding="utf-8") as f:
    f.write(text)
print(f"  -> books.source.js 清理后 {len(text)} 字节")

# ========== 2. novels.js ==========
print("\n=== 清理 novels.js ===")
with open(NOVELS_PATH, encoding="utf-8") as f:
    ntext = f.read()

for slug in DIRTY_SLUGS:
    pos = ntext.find(f'id: "{slug}"')
    if pos == -1:
        print(f"  [{slug}] novels.js 中未找到，跳过")
        continue
    obj_line_start = ntext.rfind("\n", 0, pos) + 1
    obj_brace = ntext.find("{", obj_line_start)
    if obj_brace == -1:
        continue
    obj_end = find_obj_end(ntext, obj_brace)
    if obj_end == -1:
        continue
    obj_end += 1  # 包含 }
    # 吃掉紧跟的逗号（跳过空白）
    k = obj_end
    while k < len(ntext) and ntext[k] in " \t\r\n":
        k += 1
    if k < len(ntext) and ntext[k] == ",":
        obj_end = k + 1
    block = ntext[obj_line_start:obj_end]
    print(f"  [{slug}] 删除 novels 条目: {len(block)} 字节")
    ntext = ntext[:obj_line_start] + ntext[obj_end:]

backup(NOVELS_PATH)
with open(NOVELS_PATH, "w", encoding="utf-8") as f:
    f.write(ntext)
print(f"  -> novels.js 清理后 {len(ntext)} 字节")

# ========== 3. 删除 chapters/ 分片 ==========
print("\n=== 清理 chapters/ 分片 ===")
CHAPTERS_DIR = os.path.join(SITE_JS, "..", "chapters")
for slug in DIRTY_SLUGS:
    d = os.path.join(CHAPTERS_DIR, slug)
    if os.path.isdir(d):
        n = len(os.listdir(d))
        shutil.rmtree(d)
        print(f"  [{slug}] 删除 chapters/{slug}/ ({n} 个文件)")
    else:
        print(f"  [{slug}] chapters/{slug}/ 不存在，跳过")

print("\n完成！wdtfmysx 和 wycbzwx 已清除。")
