#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
拾卷 · txt 小说导入脚本
功能：读取 txt 小说，按「第x章」标题自动拆分章节，
      生成 novels.js 与 books.js 数据（或追加到现有文件）。

用法：
    python scripts/import_txt.py source/你的小说.txt [--slug 英文标识] [--name 书名]

示例：
    python scripts/import_txt.py source/山海拾遗录.txt --slug shanhai-shiyi --name 山海拾遗录

说明：
    - 脚本自动识别「第X章」「第X节」「序章」「楔子」等标题行
    - 生成的章节数据写入 js/books.js（追加到 window.BOOKS）
    - 小说元数据写入 js/novels.js（追加到 window.NOVELS）
    - 生成前会自动备份原文件为 .bak
"""

import os
import re
import sys
import json
import datetime
import shutil

# 章节标题识别：第X章 / 第X节 / 序章 / 楔子 / 番外 / 尾声 / 引子
CHAPTER_RE = re.compile(
    r'^\s*(第\s*[0-9一二三四五六七八九十百千万零〇两]+\s*[章回节卷部篇]'
    r'|序章|楔子|引子|番外|尾声|后记|前言|自序|终章)'
)

def read_txt(path):
    """尝试多种编码读取 txt 文件"""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk", "big5"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read(), enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    raise RuntimeError(f"无法识别文件编码：{path}")

def split_chapters(text):
    """按章节标题拆分文本，返回 [(标题, [段落])]"""
    lines = text.splitlines()
    chapters = []
    current_title = None
    current_paras = []

    def flush():
        nonlocal current_title, current_paras
        if current_title and current_paras:
            chapters.append((current_title, current_paras))
        current_title = None
        current_paras = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if CHAPTER_RE.match(stripped) and len(stripped) < 30:
            flush()
            current_title = stripped
        else:
            if current_title is None:
                # 开头没有章节标题，归入「第一章」
                current_title = "第一章"
            current_paras.append(stripped)

    flush()

    # 如果没有识别到任何章节，整本作为一章
    if not chapters:
        chapters.append(("第一章", [l for l in lines if l.strip()]))

    return chapters

def slugify(name):
    """中文书名转拼音 slug：这里保留英文/数字，中文用拼音占位，建议 --slug 手动指定"""
    # 去掉扩展名与特殊字符
    base = re.sub(r'\.txt$', '', name, flags=re.I)
    base = re.sub(r'[^\w\u4e00-\u9fa5-]', '-', base)
    return base

def make_book_id():
    return "n" + datetime.datetime.now().strftime("%H%M%S")

def backup(path):
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")

def append_to_books(path, slug, book_title, chapters):
    """把章节数据追加/更新到 js/books.js"""
    backup(path)
    existed = False
    content = ""
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        existed = True

    # 统一路径为 / 便于写入 JS 注释
    path_disp = path.replace("\\", "/")

    # 构造 JS 对象文本
    chs = []
    for title, paras in chapters:
        paras_json = json.dumps(paras, ensure_ascii=False, indent=2)
        # 缩进为 6 空格以对齐对象层级
        paras_json = paras_json.replace("\n", "\n      ")
        chs.append(
            "      {\n"
            "        title: " + json.dumps(title, ensure_ascii=False) + ",\n"
            "        content: " + paras_json + "\n"
            "      }"
        )
    block = (
        "\n/* 《" + book_title + "》 由 import_txt.py 生成于 "
        + datetime.date.today().isoformat() + "，来源：" + path_disp + " */\n"
        "window.BOOKS[" + json.dumps(slug, ensure_ascii=False) + "] = {\n"
        "  title: " + json.dumps(book_title, ensure_ascii=False) + ",\n"
        "  chapters: [\n"
        + ",\n".join(chs) +
        "\n  ]\n"
        "};\n"
    )

    if existed:
        # 在末尾的结束标记前插入
        marker = "})();"
        if marker in content:
            content = content.replace(marker, block + marker)
        else:
            content += block
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
    else:
        header = (
            "/* =====================================================\n"
            "   拾卷 · 章节数据（由 import_txt.py 自动生成）\n"
            "   结构：window.BOOKS[slug] = { title, chapters: [{ title, content }] }\n"
            "   ===================================================== */\n"
            "window.BOOKS = window.BOOKS || {};\n\n"
        )
        with open(path, "w", encoding="utf-8") as f:
            f.write(header + block + "\n")

def append_to_novels(path, novel):
    """把小说元数据追加到 js/novels.js"""
    backup(path)
    existed = False
    content = ""
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        existed = True

    block = (
        "\n  {\n"
        "    id: " + json.dumps(novel["id"], ensure_ascii=False) + ",\n"
        "    slug: " + json.dumps(novel["slug"], ensure_ascii=False) + ",\n"
        "    name: " + json.dumps(novel["name"], ensure_ascii=False) + ",\n"
        "    author: " + json.dumps(novel["author"], ensure_ascii=False) + ",\n"
        "    tagline: " + json.dumps(novel["tagline"], ensure_ascii=False) + ",\n"
        "    desc: " + json.dumps(novel["desc"], ensure_ascii=False) + ",\n"
        "    tags: " + json.dumps(novel["tags"], ensure_ascii=False) + ",\n"
        "    category: " + json.dumps(novel["category"], ensure_ascii=False) + ",\n"
        "    status: " + json.dumps(novel["status"], ensure_ascii=False) + ",\n"
        "    words: " + str(novel["words"]) + ",\n"
        "    chapters: " + str(novel["chapters"]) + ",\n"
        "    coverClass: " + json.dumps(novel["coverClass"], ensure_ascii=False) + ",\n"
        "    latest: " + json.dumps(novel["latest"], ensure_ascii=False) + "\n"
        "  }"
    )

    if existed:
        # 在数组结束的 "];" 前插入
        marker = "];"
        if marker in content:
            content = content.replace(marker, block + "\n" + marker)
        else:
            content += block
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
    else:
        header = (
            "/* =====================================================\n"
            "   拾卷 · 小说数据源（由 import_txt.py 自动生成）\n"
            "   ===================================================== */\n"
            "window.NOVELS = [\n"
        )
        with open(path, "w", encoding="utf-8") as f:
            f.write(header + block + "\n];\n")

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    txt_path = sys.argv[1]
    if not os.path.exists(txt_path):
        print(f"文件不存在：{txt_path}")
        sys.exit(1)

    # 参数解析
    slug = None
    name = None
    author = "拾卷子"
    category = "玄幻"
    status = "连载"
    tagline = ""
    desc = ""
    args = sys.argv[2:]
    i = 0
    while i < len(args):
        if args[i] == "--slug" and i + 1 < len(args):
            slug = args[i + 1]; i += 2
        elif args[i] == "--name" and i + 1 < len(args):
            name = args[i + 1]; i += 2
        elif args[i] == "--author" and i + 1 < len(args):
            author = args[i + 1]; i += 2
        elif args[i] == "--category" and i + 1 < len(args):
            category = args[i + 1]; i += 2
        elif args[i] == "--status" and i + 1 < len(args):
            status = args[i + 1]; i += 2
        elif args[i] == "--tagline" and i + 1 < len(args):
            tagline = args[i + 1]; i += 2
        elif args[i] == "--desc" and i + 1 < len(args):
            desc = args[i + 1]; i += 2
        else:
            print(f"未知参数：{args[i]}")
            sys.exit(1)

    text, enc = read_txt(txt_path)
    chapters = split_chapters(text)
    print(f"读取成功（编码：{enc}），共拆分 {len(chapters)} 章")

    base = os.path.splitext(os.path.basename(txt_path))[0]
    if not slug:
        slug = slugify(base)
    if not name:
        name = base

    word_count = sum(len("".join(paras)) for _, paras in chapters)
    latest = chapters[-1][0] if chapters else ""

    novel = {
        "id": make_book_id(),
        "slug": slug,
        "name": name,
        "author": author,
        "tagline": tagline or f"《{name}》— 一键导入的小说，简介待补充。",
        "desc": desc or f"《{name}》由 txt 导入脚本自动生成，可在管理后台补充完整简介。",
        "tags": [category],
        "category": category,
        "status": status,
        "words": word_count,
        "chapters": len(chapters),
        "coverClass": "c1",
        "latest": latest
    }

    # 写入数据文件（相对脚本路径定位 js 目录）
    base_dir = os.path.dirname(os.path.abspath(__file__))
    js_dir = os.path.join(base_dir, "..", "js")

    append_to_books(os.path.join(js_dir, "books.js"), slug, name, chapters)
    append_to_novels(os.path.join(js_dir, "novels.js"), novel)

    print(f"✅ 已完成：")
    print(f"   - 书名：{name}")
    print(f"   - slug：{slug}")
    print(f"   - 章节：{len(chapters)} 章")
    print(f"   - 字数：约 {word_count} 字")
    print(f"   - 数据已写入 js/books.js 与 js/novels.js（原文件已备份 .bak）")
    print(f"   刷新页面即可在书城看到新书。")

if __name__ == "__main__":
    main()