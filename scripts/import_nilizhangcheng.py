#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《逆炼长生》专用导入脚本
将 E:/逆炼长生/长篇版 下的分卷 md 章节解析为拾卷 volumes 结构，
合并为一本《逆炼长生》写入 js/books.source.js（唯一正文源），
并更新 js/novels.js；结束时自动执行 split_books.js 重建索引与分片。
"""
import os
import re
import sys
import json
import shutil
import datetime

BASE = r"E:/逆炼长生/长篇版"
SITE_JS = r"C:/Users/Administrator/Desktop/调屏和项目/novel-site/js"

BOOKS_PATH = os.path.join(SITE_JS, "books.source.js")
NOVELS_PATH = os.path.join(SITE_JS, "novels.js")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_book as ib  # noqa: E402  （复用 run_split）

# 卷目录 -> 卷名
VOLUMES = [
    ("第一卷-丹炉余烬", "第一卷·丹炉余烬"),
    ("第二卷-白骨仙途", "第二卷·白骨仙途"),
    ("第三卷-焚天证道", "第三卷·焚天证道"),
]

# 需要排除的重复/错误编号文件（保留正确的那个）
EXCLUDE_FILES = {
    "第084章-突破筑基.md",  # 与「第084章-守炉人再现.md」重复，剧情不连贯，排除
}

MD_CHAPTER_RE = re.compile(
    r'^\s*#{1,3}\s*(第\s*[0-9一二三四五六七八九十百千万零〇两]+\s*[章回节卷部篇])'
)
MD_SUBSECTION_RE = re.compile(r'^\s*##+\s*[一二三四五六七八九十]+$')


def read_text(path):
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk", "big5"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read(), enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    raise RuntimeError(f"无法识别文件编码：{path}")


def parse_md_file(path):
    """解析单个 md 文件 → (章节标题, 段落数组)"""
    text, enc = read_text(path)
    lines = text.splitlines()
    cur_title = None
    paras = []
    h1_seen = False
    for line in lines:
        s = line.strip()
        if not s:
            continue
        # 跳过文件头的书名一级标题（# 《...》）
        if s.startswith("# ") and not MD_CHAPTER_RE.match(s) and not h1_seen:
            h1_seen = True
            continue
        # 小节标题 → ※ 分隔符
        if MD_SUBSECTION_RE.match(s):
            paras.append("※ " + s.lstrip("#").strip())
            continue
        # 章节标题
        if MD_CHAPTER_RE.match(s):
            cur_title = s.lstrip("#").strip()
            continue
        if s.startswith("#"):
            if cur_title is None:
                cur_title = s.lstrip("#").strip()
            continue
        if cur_title is None:
            cur_title = "第一章"
        paras.append(s)
    if cur_title is None:
        cur_title = os.path.splitext(os.path.basename(path))[0]
    return cur_title, paras


def convert_quotes(text):
    """ASCII 双引号转中文弯引号"""
    out = []
    open_q = False
    for ch in text:
        if ch == '"':
            if not open_q:
                out.append('\u201c')
                open_q = True
            else:
                out.append('\u201d')
                open_q = False
        else:
            out.append(ch)
    return ''.join(out)


def extract_existing_chapters(block):
    """从已有 books.js 块中提取章节 → [(title, paras)]，用于去重"""
    chapters = []
    dec = json.JSONDecoder()
    for cm in re.finditer(r'\bcontent:\s*\[', block):
        title_pos = block.rfind('title:', 0, cm.start())
        if title_pos == -1:
            continue
        t_start = title_pos + len('title:')
        try:
            title, after_title = decode_json_string(block, t_start)
        except (json.JSONDecodeError, ValueError):
            continue
        between = block[after_title:cm.start()]
        if not re.match(r'^[,，]\s*$', between):
            continue
        c_start = cm.end() - 1
        try:
            paras, _ = decode_json_string(block, c_start)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(title, str) and isinstance(paras, list):
            chapters.append((title, paras))
    return chapters


def decode_json_string(text, pos):
    dec = json.JSONDecoder()
    while pos < len(text) and text[pos] in ' \t\r\n':
        pos += 1
    val, end = dec.raw_decode(text, pos)
    return val, end


def backup(path):
    if os.path.exists(path):
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(path, path + f".bak.{ts}")


def collect_volumes():
    """解析各卷章节，返回 (all_volumes, total_chapters)"""
    all_volumes = []
    total_chapters = 0
    for dirname, vol_name in VOLUMES:
        vol_dir = os.path.join(BASE, dirname)
        if not os.path.isdir(vol_dir):
            print(f"[跳过] 卷目录不存在：{dirname}")
            continue
        files = [f for f in os.listdir(vol_dir) if f.endswith(".md")]
        # 排除已知重复/错误文件
        files = [f for f in files if f not in EXCLUDE_FILES]
        # 只保留章节文件（含"第X章"）
        files = [f for f in files if MD_CHAPTER_RE.search(f) or re.search(r'第\s*\d+\s*章', f)]
        # 按章节号排序
        def chap_num(f):
            m = re.search(r'(\d+)', f)
            return int(m.group(1)) if m else 0
        files.sort(key=chap_num)
        chapters = []
        for fn in files:
            title, paras = parse_md_file(os.path.join(vol_dir, fn))
            paras = [convert_quotes(p) for p in paras]
            chapters.append({"title": title, "content": paras})
        print(f"[卷] {vol_name}: {len(chapters)} 章")
        all_volumes.append({"name": vol_name, "chapters": chapters})
        total_chapters += len(chapters)
    print(f"合计 {total_chapters} 章")
    return all_volumes, total_chapters


def main():
    dry_run = "--dry-run" in sys.argv
    all_volumes, total_chapters = collect_volumes()
    if dry_run:
        print("[dry-run] 不写入文件")
        return

    # 读取 books.js
    with open(BOOKS_PATH, encoding="utf-8") as f:
        books_text = f.read()

    # 构造新书块
    def js_dump(obj):
        return json.dumps(obj, ensure_ascii=False, indent=2)

    book_block = f'''
window.BOOKS["nily"] = {{
  title: "逆炼长生",
  volumes: {js_dump(all_volumes)}
}};
'''

    # 检查是否已存在 nily 块，若存在则替换
    nily_marker = 'window.BOOKS["nily"]'
    if nily_marker in books_text:
        # 定位旧 nily 块的起止：从 marker 开始，到下一个 "window.BOOKS[" 或 "})();" 之前
        start = books_text.find(nily_marker)
        # 找块结束：下一个 window.BOOKS[ 或 IIFE
        next_book = books_text.find('window.BOOKS["', start + len(nily_marker))
        iife = books_text.rfind("})();")
        if next_book != -1 and next_book < iife:
            end = next_book
        else:
            end = iife
        new_text = books_text[:start] + book_block + "\n" + books_text[end:]
        print("[替换] 已替换旧 nily 块")
    else:
        # 插入到 IIFE 之前
        marker = "})();"
        idx = books_text.rfind(marker)
        if idx == -1:
            raise RuntimeError("books.js 中未找到 IIFE 结束标记")
        new_text = books_text[:idx] + book_block + "\n" + books_text[idx:]
        print("[新增] 插入新 nily 块")

    backup(BOOKS_PATH)
    with open(BOOKS_PATH, "w", encoding="utf-8") as f:
        f.write(new_text)
    print(f"[写入] {BOOKS_PATH} 完成（新增 nily）")

    # 更新 novels.js
    with open(NOVELS_PATH, encoding="utf-8") as f:
        novels_text = f.read()
    # 检查是否已有 nily
    if '"nily"' in novels_text:
        print("[提示] novels.js 已有 nily，请手动核对")
    else:
        # 在 window.NOVELS = [ 后插入
        novel_entry = f'''  {{
    id: "nily",
    slug: "nily",
    name: "逆炼长生",
    author: "拾卷子",
    tagline: "前世被师尊炼成丹药、挚爱剜走灵根，重生回拜师之夜。废柴逆灵根，步步为营，逆炼长生。",
    desc: "大衍历，仙人绝迹三千年，修仙界进入末法时代。青州少年秦烈，前世被师尊玄机子炼成丹药、被挚爱苏婉儿剜走灵根，含恨而终。\\n\\n一梦重生，他回到十六岁拜师之夜。眼前是前世将他炼成丹药的师尊，与后来背叛他的女子。他压下滔天杀意，以废柴之姿重头再来。\\n\\n凭前世记忆布局，抢夺机缘、结交盟友，从外门杂役一路逆袭。随着真相层层剥开，他发现所谓「飞升」，不过是上界收割下界灵根的养蛊场。\\n\\n这一世，他要掀翻宗门、踏破九州、直面上界，以自身为炉，逆炼天道。\\n\\n全书共三卷：\\n· 第一卷·丹炉余烬：重生开局，宗门逆袭，复仇起势。\\n· 第二卷·白骨仙途：踏出宗门，九州争锋，真相渐显。\\n· 第三卷·焚天证道：直面天道，终极对决，轮回收束。",
    tags: ["玄幻", "修仙", "重生"],
    category: "玄幻",
    status: "连载",
    words: {total_chapters * 1800},
    chapters: {total_chapters},
    coverClass: "c1",
    latest: "第131章 结盟"
  }}
];'''
        # 替换 "window.NOVELS = [" 到 "];" 之间的内容
        start = novels_text.find("window.NOVELS = [")
        end = novels_text.find("];", start)
        if start == -1 or end == -1:
            raise RuntimeError("novels.js 结构异常")
        new_novels = novels_text[:start + len("window.NOVELS = [")] + "\n" + novel_entry + novels_text[end:]
        backup(NOVELS_PATH)
        with open(NOVELS_PATH, "w", encoding="utf-8") as f:
            f.write(new_novels)
        print(f"[写入] {NOVELS_PATH} 完成（新增 nily）")

    ib.run_split()


if __name__ == "__main__":
    main()