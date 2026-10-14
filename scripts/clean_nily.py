#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
安全清理 js/books.source.js 中 nily 块的 '---' 段落，并更新 novels.js。
策略：解析整个 nily 块的所有章节 → 清理 → 整体重建 nily 块 → 替换。
结束时自动执行 split_books.js 重建目录索引与正文分片。
"""
import os
import re
import json
import shutil
import datetime
import sys

SITE_JS = r"C:/Users/Administrator/Desktop/调屏和项目/novel-site/js"
BOOKS_PATH = os.path.join(SITE_JS, "books.source.js")
NOVELS_PATH = os.path.join(SITE_JS, "novels.js")
SOURCE_BASE = r"E:/逆炼长生/长篇版"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_book as ib  # noqa: E402  （复用 run_split）


def get_latest_chapter_title():
    """从第二卷目录中找到最新章节的 md 标题"""
    vol_dir = os.path.join(SOURCE_BASE, "第二卷-白骨仙途")
    files = [f for f in os.listdir(vol_dir) if f.endswith(".md") and re.search(r'第\s*\d+\s*章', f)]
    def num(f):
        m = re.search(r'(\d+)', f)
        return int(m.group(1)) if m else 0
    files.sort(key=num)
    if not files:
        return "未知"
    latest = files[-1]
    # 读取 md 内的 # 标题
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            with open(os.path.join(vol_dir, latest), encoding=enc) as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("# "):
                        return line.lstrip("#").strip()
            break
        except (UnicodeDecodeError, UnicodeError):
            continue
    # 回退：用文件名
    return os.path.splitext(latest)[0]

def backup(path):
    if os.path.exists(path):
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(path, path + f".bak.{ts}")

def decode_json_string(text, pos):
    dec = json.JSONDecoder()
    while pos < len(text) and text[pos] in ' \t\r\n':
        pos += 1
    val, end = dec.raw_decode(text, pos)
    return val, end

def main():
    with open(BOOKS_PATH, encoding="utf-8") as f:
        text = f.read()

    nily_marker = 'window.BOOKS["nily"]'
    nily_start = text.find(nily_marker)
    iife = text.rfind('})();')
    if nily_start == -1 or iife == -1 or nily_start > iife:
        raise RuntimeError("books.js 中未找到 nily 块或 IIFE 标记")

    # 定位 nily 块的结束：下一个 window.BOOKS[ 或 IIFE
    next_book = text.find('window.BOOKS["', nily_start + len(nily_marker))
    if next_book != -1 and next_book < iife:
        nily_end = next_book
    else:
        nily_end = iife

    nily_block = text[nily_start:nily_end]

    # 解析整个 nily 块：找出所有 content 数组
    dec = json.JSONDecoder()
    # 收集 (content数组起始'['位置, 数组结束位置, 新数组字符串)
    # 注意：这些位置是相对 nily_block 的原始位置
    replacements = []
    total_chapters = 0
    cleaned_chapters = 0
    removed_dashes = 0

    # 用正则找所有 "content": [
    pat = re.compile(r'"content"\s*:\s*\[')
    for m in pat.finditer(nily_block):
        arr_start = m.end() - 1  # '[' 的位置
        try:
            paras, arr_end = decode_json_string(nily_block, arr_start)
        except (json.JSONDecodeError, ValueError):
            continue
        if not isinstance(paras, list):
            continue
        total_chapters += 1
        new_paras = [p for p in paras if p != '---']
        if len(new_paras) != len(paras):
            cleaned_chapters += 1
            removed_dashes += len(paras) - len(new_paras)
        new_arr_str = json.dumps(new_paras, ensure_ascii=False)
        replacements.append((arr_start, arr_end, new_arr_str))

    # 从后往前替换
    for arr_start, arr_end, new_arr_str in sorted(replacements, key=lambda x: -x[0]):
        nily_block = nily_block[:arr_start] + new_arr_str + nily_block[arr_end:]

    print(f"共 {total_chapters} 章，清理 {cleaned_chapters} 章中的 {removed_dashes} 个 '---' 段落")

    # 写回 books.js
    new_text = text[:nily_start] + nily_block + text[nily_end:]
    backup(BOOKS_PATH)
    with open(BOOKS_PATH, "w", encoding="utf-8") as f:
        f.write(new_text)
    print(f"[已更新] {BOOKS_PATH}（{len(new_text)} 字节）")

    # 更新 novels.js
    with open(NOVELS_PATH, encoding="utf-8") as f:
        novels_text = f.read()

    # 更新 chapters / words / latest
    def update_field(pattern, repl_func):
        nonlocal novels_text
        m = re.search(pattern, novels_text)
        if m:
            old = m.group(1)
            new = repl_func(old)
            novels_text = novels_text[:m.start(1)] + new + novels_text[m.end(1):]
            print(f"[novels.js] {pattern} {old} -> {new}")
        else:
            print(f"[警告] 未匹配 {pattern}")

    # 由于 novels.js 中 nily 对象是多行，用 slug 定位
    # 先找到 nily 对象整体
    nily_obj_start = novels_text.find('slug: "nily"')
    if nily_obj_start == -1:
        raise RuntimeError("novels.js 中未找到 nily")
    # 向后找到 chapters: 字段
    m_ch = re.search(r'chapters:\s*(\d+)', novels_text[nily_obj_start:])
    m_w = re.search(r'words:\s*(\d+)', novels_text[nily_obj_start:])
    m_l = re.search(r'latest:\s*"[^"]*"', novels_text[nily_obj_start:])

    if m_ch:
        old_ch = m_ch.group(1)
        # 相对偏移
        abs_start = nily_obj_start + m_ch.start(1)
        abs_end = nily_obj_start + m_ch.end(1)
        novels_text = novels_text[:abs_start] + str(total_chapters) + novels_text[abs_end:]
        print(f"[novels.js] chapters: {old_ch} -> {total_chapters}")
    if m_w:
        old_w = m_w.group(1)
        new_w = str(total_chapters * 1800)
        abs_start = nily_obj_start + m_w.start(1)
        abs_end = nily_obj_start + m_w.end(1)
        novels_text = novels_text[:abs_start] + new_w + novels_text[abs_end:]
        print(f"[novels.js] words: {old_w} -> {new_w}")
    if m_l:
        old_l = m_l.group(0)
        new_l = '"第146章 ' + latest_title + '"'
        abs_start = nily_obj_start + m_l.start(0)
        abs_end = nily_obj_start + m_l.end(0)
        novels_text = novels_text[:abs_start] + new_l + novels_text[abs_end:]
        print(f"[novels.js] latest: {old_l} -> {new_l}")

    backup(NOVELS_PATH)
    with open(NOVELS_PATH, "w", encoding="utf-8") as f:
        f.write(novels_text)
    print(f"[已更新] {NOVELS_PATH}")

    ib.run_split()

if __name__ == "__main__":
    latest_title = get_latest_chapter_title()
    print(f"[最新] 最新章节: {latest_title}")
    main()