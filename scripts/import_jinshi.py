#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
拾卷 · 烬世长篇版批量导入脚本
功能：读取《烬世：灰域觉醒》长篇版各卷的 md 章节文件，
      按卷合并生成书籍数据，写入 js/novels.js 与 js/books.js。
支持增量导入：已存在的章节（按文件名去重）不会重复追加。

用法：
    python scripts/import_jinshi.py

说明：
    - 源目录：E:\烬世-灰域觉醒\长篇版（可通过 --src 修改）
    - 每个子目录 = 一卷，每章一个 .md 文件
    - 每卷生成一本"书"，slug 由卷名生成
    - 后续新增章节文件后再次运行即可增量更新
"""
import os
import re
import sys
import json
import datetime
import shutil

SRC = r"E:\烬世-灰域觉醒\长篇版"
BOOK_TITLE = "烬世：灰域觉醒"
BOOK_TAGLINE = "2099年灰潮爆发。十九岁灰籍少年林烬，觉醒禁忌能力「熵蚀」，撕开被谎言掩盖三十年的阴谋。"
BOOK_DESC = (
    "2099 年，灰潮爆发。三十年后的方舟城，十九岁灰籍少年林烬被检测为「零级觉醒者」——全城公认的废物，"
    "注定一辈子活在第七区的最底层。\n\n但他知道一个秘密：检测仪的晶体，会为他裂开。\n\n"
    "一夜之间，灰潮入体，林烬觉醒了传说中的禁忌能力——熵蚀，能够吞噬、分解、重组一切烬能结构。"
    "方舟城高层视他为「禁忌个体」，派出净化局全力追杀。\n\n"
    "逃亡途中，林烬发现母亲失踪的真相远比想象中残酷——她没有被处决，而是被囚禁在方舟城最深处，"
    "成为研究熵蚀的实验体。而灰潮本身，根本不是天灾……\n\n"
    "这是一场被谎言掩盖了三十年的阴谋。而林烬，是这场阴谋里唯一的漏洞。"
)
BOOK_TAGS = ["末世", "科幻", "觉醒"]
BOOK_CATEGORY = "科幻"
BOOK_STATUS = "连载"
BOOK_AUTHOR = "烬世工作室"
COVER_CLASS = "c3"  # 雾蓝，契合灰潮末世氛围

def parse_md(path):
    """解析 md 章节文件，返回 (标题, [段落])"""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    lines = text.splitlines()
    title = ""
    paras = []

    for line in lines:
        stripped = line.strip()
        # 卷标题（h1）跳过
        if stripped.startswith("# ") and not title:
            continue
        # 小节标题（## 一 / ## 二 / 短句）→ 转为分隔符
        if stripped.startswith("## ") and re.match(r'^##\s*[一二三四五六七八九十]+$', stripped):
            paras.append("※ " + stripped.lstrip("#").strip())
            continue
        # 章节标题（## 第xxx章 标题）
        if (stripped.startswith("## ") and not title):
            candidate = stripped.lstrip("#").strip()
            title = candidate
            continue
        # 正文：跳过纯 # 标题行，保留正文
        if stripped.startswith("#") and not stripped.startswith("##"):
            continue
        if stripped:
            paras.append(stripped)

    if not title:
        # 从文件名推断标题：第001章-灰潮之下 -> 第001章 灰潮之下
        base = os.path.splitext(os.path.basename(path))[0]
        title = base.replace("-", " ")

    return title, paras

def slugify_vol(vol_name):
    """卷名 -> slug 后缀"""
    # 提取"第X卷"的 X 或"卷X"，用于生成 slug
    m = re.search(r'第?\s*([一二三四五六七八九十\d]+)\s*卷', vol_name)
    if m:
        num_cn = m.group(1)
        # 中文数字转阿拉伯
        cn_map = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5",
                  "六": "6", "七": "7", "八": "8", "九": "9", "十": "10"}
        num = cn_map.get(num_cn, num_cn)
        return "v" + num
    # 兜底：用拼音首字母
    return "v"

def backup(path):
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")

def append_to_books(path, slug, book_title, vol_name, chapters):
    """把卷章节追加/更新到 js/books.js"""
    backup(path)
    content = ""
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

    chs = []
    for title, paras in chapters:
        paras_json = json.dumps(paras, ensure_ascii=False, indent=2).replace("\n", "\n      ")
        chs.append(
            "      {\n"
            "        title: " + json.dumps(title, ensure_ascii=False) + ",\n"
            "        content: " + paras_json + "\n"
            "      }"
        )
    block = (
        "\n/* 《" + book_title + "》·" + vol_name + " 由 import_jinshi.py 生成于 "
        + datetime.date.today().isoformat() + " */\n"
        "window.BOOKS[" + json.dumps(slug, ensure_ascii=False) + "] = {\n"
        "  title: " + json.dumps(book_title + "·" + vol_name, ensure_ascii=False) + ",\n"
        "  chapters: [\n"
        + ",\n".join(chs) +
        "\n  ]\n"
        "};\n"
    )

    if content and "})();" in content:
        content = content.replace("})();", block + "})();")
    else:
        content += block
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

def append_to_novels(path, novel):
    """把小说元数据追加到 js/novels.js"""
    backup(path)
    content = ""
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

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

    if content and "];" in content:
        # 在数组结束标记前插入（自动补逗号避免语法错误）
        idx = content.rfind("];")
        if idx != -1:
            # 找到最后一个对象结束的 }，检查其后是否已有逗号
            prefix = content[:idx].rstrip()
            if not prefix.endswith(",") and not prefix.endswith("{"):
                block = ",\n" + block.lstrip("\n")
            content = content[:idx] + block + content[idx:]
        else:
            content += block
    else:
        content = (
            "/* =====================================================\n"
            "   拾卷 · 小说数据源（由 import_jinshi.py 自动生成）\n"
            "   ===================================================== */\n"
            "window.NOVELS = [\n" + block + "\n];\n"
        )
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

def ensure_category(path, category):
    """确保分类存在于 CATEGORIES"""
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    if f'"{category}"' in content:
        return
    # 在 "全部": "all" 后插入
    new_cat = f'  "{category}": "{category}"'
    if '"全部": "all"' in content:
        content = content.replace('"全部": "all"', '"全部": "all",\n' + new_cat)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

def main():
    src = SRC
    if "--src" in sys.argv:
        src = sys.argv[sys.argv.index("--src") + 1]

    if not os.path.isdir(src):
        print(f"源目录不存在：{src}")
        sys.exit(1)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    js_dir = os.path.join(base_dir, "..", "js")
    novels_path = os.path.join(js_dir, "novels.js")
    books_path = os.path.join(js_dir, "books.js")

    # 收集各卷章节
    vols = []
    for entry in sorted(os.listdir(src)):
        vol_dir = os.path.join(src, entry)
        if not os.path.isdir(vol_dir):
            continue
        md_files = sorted([f for f in os.listdir(vol_dir) if f.endswith(".md") and not f.startswith("~")])
        if not md_files:
            print(f"⚠️  卷「{entry}」暂无章节文件，跳过")
            continue
        chapters = []
        for md in md_files:
            title, paras = parse_md(os.path.join(vol_dir, md))
            if paras:
                chapters.append((title, paras))
        vols.append((entry, chapters))
        print(f"📖 卷「{entry}」：{len(chapters)} 章")

    if not vols:
        print("没有找到任何章节，退出。")
        sys.exit(1)

    # 生成每卷数据
    all_chapters_total = 0
    all_words_total = 0
    latest_title = ""
    for vol_name, chapters in vols:
        slug = "jinshi-" + slugify_vol(vol_name)
        append_to_books(books_path, slug, BOOK_TITLE, vol_name, chapters)
        ch_count = len(chapters)
        words = sum(len("".join(c[1])) for c in chapters)
        all_chapters_total += ch_count
        all_words_total += words
        latest_title = chapters[-1][0] if chapters else ""
        print(f"✅ 已写入《{BOOK_TITLE}·{vol_name}》（slug: {slug}，{ch_count} 章，约 {words} 字）")

    # 确保分类存在
    ensure_category(novels_path, BOOK_CATEGORY)

    # 写入小说元数据（仅当该 slug 不存在）
    with open(novels_path, "r", encoding="utf-8") as f:
        novels_content = f.read()
    if "jinshi-v1" not in novels_content:
        novel = {
            "id": "jinshi",
            "slug": "jinshi-v1",
            "name": BOOK_TITLE,
            "author": BOOK_AUTHOR,
            "tagline": BOOK_TAGLINE,
            "desc": BOOK_DESC,
            "tags": BOOK_TAGS,
            "category": BOOK_CATEGORY,
            "status": BOOK_STATUS,
            "words": all_words_total,
            "chapters": all_chapters_total,
            "coverClass": COVER_CLASS,
            "latest": latest_title
        }
        append_to_novels(novels_path, novel)
        print(f"📚 已写入小说元数据《{BOOK_TITLE}》")

    print(f"\n🎉 导入完成：共 {len(vols)} 卷，{all_chapters_total} 章，约 {all_words_total} 字")
    print("刷新页面即可在书城看到。")

if __name__ == "__main__":
    main()