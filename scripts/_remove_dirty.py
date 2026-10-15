# -*- coding: utf-8 -*-
"""
一次性脚本：从 books.source.js 和 novels.js 中删除指定 slug 的整块数据。
用法：python scripts/_remove_dirty.py jinshi nily   （可传多个 slug）
复用 _remove_jinshi.py 的大括号配对逻辑。
"""
import os, re, sys, shutil, datetime

SITE_JS = r"C:/Users/Administrator/Desktop/调屏和项目/novel-site/js"
BOOKS_PATH = os.path.join(SITE_JS, "books.source.js")
NOVELS_PATH = os.path.join(SITE_JS, "novels.js")

def backup(path):
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    shutil.copy2(path, path + f".bak.{ts}")
    print(f"  备份 -> {os.path.basename(path)}.bak.{ts}")

def find_brace_end(text, brace_pos):
    """从 { 位置开始，用大括号配对找到匹配的 }"""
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

def remove_from_books_source(slug):
    """删除 books.source.js 中 window.BOOKS["slug"] = {...}; 整块"""
    with open(BOOKS_PATH, encoding="utf-8") as f:
        text = f.read()
    marker = f'window.BOOKS["{slug}"]'
    start = text.find(marker)
    if start == -1:
        print(f"  [{slug}] books.source.js 中未找到，跳过")
        return False
    line_start = text.rfind("\n", 0, start) + 1
    brace_pos = text.find("{", start)
    if brace_pos == -1:
        print(f"  [{slug}] 未找到 {{ 起始")
        return False
    brace_end = find_brace_end(text, brace_pos)
    if brace_end == -1:
        print(f"  [{slug}] 大括号配对失败")
        return False
    semi = text.find(";", brace_end)
    block_end = semi + 1
    block = text[line_start:block_end]
    print(f"  [{slug}] 定位块: 字符 {line_start}~{block_end} ({len(block)} 字节)")
    new_text = text[:line_start] + text[block_end:]
    with open(BOOKS_PATH, "w", encoding="utf-8") as f:
        f.write(new_text)
    print(f"  [{slug}] books.source.js 删除完成 ({len(text)} -> {len(new_text)} 字节)")
    return True

def remove_from_novels(slug):
    """删除 novels.js 中 id: "slug" 的整个对象条目"""
    with open(NOVELS_PATH, encoding="utf-8") as f:
        text = f.read()
    marker = f'id: "{slug}"'
    pos = text.find(marker)
    if pos == -1:
        print(f"  [{slug}] novels.js 中未找到，跳过")
        return False
    obj_line_start = text.rfind("\n", 0, pos) + 1
    obj_brace = text.find("{", obj_line_start)
    if obj_brace == -1:
        print(f"  [{slug}] novels.js 未找到 {{ 起始")
        return False
    obj_end = find_brace_end(text, obj_brace)
    if obj_end == -1:
        print(f"  [{slug}] novels.js 大括号配对失败")
        return False
    obj_end += 1  # 包含 "}"
    # 吃掉紧跟的逗号
    k = obj_end
    while k < len(text) and text[k] in " \t\r\n":
        k += 1
    if k < len(text) and text[k] == ",":
        obj_end = k + 1
    new_text = text[:obj_line_start] + text[obj_end:]
    with open(NOVELS_PATH, "w", encoding="utf-8") as f:
        f.write(new_text)
    print(f"  [{slug}] novels.js 删除完成 ({len(text)} -> {len(new_text)} 字节)")
    return True

def main():
    slugs = sys.argv[1:] if len(sys.argv) > 1 else ["wdtfmysx", "wycbzwx"]
    print(f"=== 清理脏数据：{', '.join(slugs)} ===\n")
    backup(BOOKS_PATH)
    backup(NOVELS_PATH)
    for slug in slugs:
        print(f"--- {slug} ---")
        remove_from_books_source(slug)
        remove_from_novels(slug)
        print()
    print("完成。")

if __name__ == "__main__":
    main()
