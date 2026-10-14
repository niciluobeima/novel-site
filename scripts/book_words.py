#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统计拾卷站点里某本书的章节数与总字数（直接读 js/books.source.js）。

用法：
    python scripts/book_words.py            # 统计所有书
    python scripts/book_words.py nily       # 只统计 slug = nily 的书

输出示例：
    nily   《逆炼长生》        300 章   514236 字
    jinshi 《烬世：灰域觉醒》  461 章  1205842 字
"""
import re
import os
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "js", "books.source.js")


def read_source():
    if not os.path.exists(SOURCE):
        raise SystemExit(f"❌ 找不到数据源：{SOURCE}")
    with open(SOURCE, encoding="utf-8") as f:
        return f.read()


def match_bracket(text, start):
    """text[start] == '['，返回匹配 ']' 的下标（正确跳过字符串内的括号）。"""
    depth = 0
    in_str = False
    i = start
    n = len(text)
    while i < n:
        c = text[i]
        if in_str:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return -1


def get_book_block(content, slug):
    """截取 window.BOOKS["slug"] = { ... } 的完整块（含嵌套大括号）。"""
    m = re.search(r'window\.BOOKS\["' + re.escape(slug) + r'"\]\s*=\s*\{', content)
    if not m:
        return None
    start = m.start()
    brace = content.index("{", m.end() - 1)
    end = match_bracket(content, brace)
    if end == -1:
        return None
    return content[start:end + 1]


def parse_block(block):
    """解析块 → (title, [(章节标题, 字数)])，兼容 "key": 与 key: 两种写法。"""
    # 切出 volumes 数组范围（没有 volumes 则找 chapters 数组）
    m_vol = re.search(r'"?volumes"?\s*:\s*\[', block)
    m_chap = re.search(r'"?chapters"?\s*:\s*\[', block)

    if m_vol:
        arr_start = m_vol.end() - 1
        arr_end = match_bracket(block, arr_start)
        array_text = block[arr_start:arr_end + 1]
    elif m_chap:
        arr_start = m_chap.end() - 1
        arr_end = match_bracket(block, arr_start)
        array_text = block[arr_start:arr_end + 1]
    else:
        return "", []

    title_m = re.search(r'"?title"?\s*:\s*"((?:[^"\\]|\\.)*)"', block)
    title = title_m.group(1) if title_m else ""

    # 找每个章节对象：title 后紧跟 content 数组
    chap_pat = re.compile(
        r'"?title"?\s*:\s*"((?:[^"\\]|\\.)*)"\s*,\s*"?content"?\s*:\s*\[')
    chapters = []
    for mm in chap_pat.finditer(array_text):
        c_start = mm.end() - 1
        c_end = match_bracket(array_text, c_start)
        if c_end == -1:
            continue
        arr = array_text[c_start:c_end + 1]
        words = sum(len(s) for s in re.findall(r'"((?:[^"\\]|\\.)*)"', arr))
        chapters.append((mm.group(1), words))
    return title, chapters


def main():
    content = read_source()
    slugs = re.findall(r'window\.BOOKS\["([^"]+)"\]\s*=', content)

    if len(sys.argv) > 1:
        want = sys.argv[1]
        if want not in slugs:
            print(f"❌ 未找到 slug「{want}」，现有：{', '.join(slugs)}")
            sys.exit(1)
        slugs = [want]

    print(f"{'slug':<10} {'书名':<20} {'章节':>6} {'字数':>10}")
    print("-" * 50)
    total_c = total_w = 0
    for slug in slugs:
        block = get_book_block(content, slug)
        if not block:
            print(f"{slug:<10} {'（块解析失败）':<20}")
            continue
        title, chapters = parse_block(block)
        c = len(chapters)
        w = sum(n for _, n in chapters)
        total_c += c
        total_w += w
        label = f"《{title}》" if title else slug
        print(f"{slug:<10} {label:<20} {c:>6} {w:>10}")
    print("-" * 50)
    print(f"{'合计':<10} {'':<20} {total_c:>6} {total_w:>10}")


if __name__ == "__main__":
    main()
