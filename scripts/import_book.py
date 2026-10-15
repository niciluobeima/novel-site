#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
拾卷 · 统一小说导入脚本
功能：无论小说源是 txt / md / 目录，一条命令完成「拆章 → 写入数据 → 可上线」。
支持 3 种输入模式：
  1. 单个 txt 文件       —— 按「第X章/序章/楔子…」自动拆章
  2. 单个 md 文件        —— 按「## 第X章」或「# 第X章」自动拆章
  3. 目录                —— 自动识别两种结构：
     a. 分卷结构（烬世模式）：目录下每个子目录=一卷，子目录内每章一个 md 文件
        → 每卷生成一本「书」，slug = 前缀+卷号
     b. 平铺结构：目录下直接放多个 md 文件（每文件一章）
        → 合并为一本书

用法：
    python scripts/import_book.py <源路径> [--slug 标识] [--name 书名]
          [--author 作者] [--category 分类] [--status 连载|完结]
          [--tagline 一句话简介] [--desc 完整简介] [--prefix slug前缀(分卷用)]

示例：
    单个 txt：   python scripts/import_book.py "E:\\小说\\我的书.txt" --name 我的书
    单个 md：    python scripts/import_book.py "E:\\小说\\第1章.md" --name 我的书
    平铺目录：   python scripts/import_book.py "E:\\小说\\我的书md版"
    分卷目录：   python scripts/import_book.py "E:\\烬世-灰域觉醒\\长篇版" --prefix jinshi
    （分卷模式每卷生成一本书：jinshi-v1、jinshi-v2……书名=《烬世：灰域觉醒·第一卷-灰籍》；
      如需合并为一本含多卷的书，用 --volume 指定卷名，会写入已有书的对应卷）

说明：
    - 自动尝试 utf-8 / gbk / big5 编码
    - 同一 slug 重复导入时按「章节标题」去重，仅追加新章节（可增量更新）
    - 写入 js/books.source.js（全量正文·唯一数据源）与 js/novels.js，自动备份 .bak
    - 写完后自动执行 node scripts/split_books.js，
      重新生成 js/books.js（目录索引）与 chapters/（正文分片）
    - 之后只需 git add . && git commit && git push 即可上线
"""

import os
import re
import sys
import json
import datetime
import shutil
import subprocess

# ---------- 章节标题识别 ----------
CHAPTER_RE = re.compile(
    r'^\s*(第\s*[0-9一二三四五六七八九十百千万零〇两]+\s*[章回节卷部篇]'
    r'|序章|楔子|引子|番外|尾声|后记|前言|自序|终章|正文)'
)
MD_CHAPTER_RE = re.compile(
    r'^\s*#{1,3}\s*(第\s*[0-9一二三四五六七八九十百千万零〇两]+\s*[章回节卷部篇]'
    r'|序章|楔子|引子|番外|尾声|后记|前言|自序|终章|正文)'
)
MD_SUBSECTION_RE = re.compile(r'^\s*##+\s*[一二三四五六七八九十]+$')

def read_text(path):
    """尝试多种编码读取文件"""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk", "big5"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read(), enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    raise RuntimeError(f"无法识别文件编码：{path}")

# ---------- 拆章 ----------
def split_txt(text):
    """txt 文本按章节标题拆分为 [(标题, [段落])]"""
    lines = text.splitlines()
    chapters = []
    cur_title, cur_paras = None, []

    def flush():
        nonlocal cur_title, cur_paras
        if cur_title and cur_paras:
            chapters.append((cur_title, cur_paras))
        cur_title, cur_paras = None, []

    for line in lines:
        s = line.strip()
        if not s:
            continue
        if CHAPTER_RE.match(s) and len(s) < 30:
            flush()
            cur_title = s
        else:
            if cur_title is None:
                cur_title = "第一章"
            cur_paras.append(s)
    flush()

    if not chapters:
        chapters.append(("第一章", [l for l in lines if l.strip()]))
    return chapters

def split_md(text, filename):
    """md 文本按章节标题拆分为 [(标题, [段落])]，小节标题转为 ※ 分隔符"""
    lines = text.splitlines()
    chapters = []
    cur_title, cur_paras = None, []
    h1_seen = False

    def flush():
        nonlocal cur_title, cur_paras
        if cur_title and cur_paras:
            chapters.append((cur_title, cur_paras))
        cur_title, cur_paras = None, []

    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.startswith("# ") and not h1_seen and not MD_CHAPTER_RE.match(s):
            h1_seen = True
            continue
        if MD_SUBSECTION_RE.match(s):
            cur_paras.append("※ " + s.lstrip("#").strip())
            continue
        if MD_CHAPTER_RE.match(s):
            flush()
            cur_title = s.lstrip("#").strip()
            continue
        if s.startswith("#"):
            if cur_title is None:
                cur_title = s.lstrip("#").strip()
            continue
        if cur_title is None:
            cur_title = "第一章"
        cur_paras.append(s)
    flush()

    if not chapters:
        base = os.path.splitext(os.path.basename(filename))[0]
        chapters.append((base.replace("-", " "), [l for l in lines if l.strip()]))
    return chapters

def chapters_from_file(path):
    """从单个文件解析章节"""
    text, enc = read_text(path)
    if path.lower().endswith(".txt"):
        return split_txt(text), enc
    if path.lower().endswith(".md"):
        return split_md(text, path), enc
    raise RuntimeError(f"不支持的文件类型：{path}（支持 .txt / .md）")

# ---------- 数据写入 ----------
def convert_quotes(text):
    """把段落中的 ASCII 直引号 " 成对转换为中文弯引号 " "。

    仅对 ASCII 双引号处理；中文弯引号、单引号原样保留。
    转换后 JSON 序列化时无需转义引号，杜绝反斜杠累积。
    """
    out = []
    open_q = False
    for ch in text:
        if ch == '"':
            if not open_q:
                out.append('\u201c')  # "
                open_q = True
            else:
                out.append('\u201d')  # "
                open_q = False
        else:
            out.append(ch)
    return ''.join(out)

def backup(path):
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")

def decode_json_string(text, pos):
    """从 text[pos] 位置开始解码一个 JSON 值（字符串/数组），返回 (值, 结束位置)。

    用 json.JSONDecoder.raw_decode 正确处理所有转义（含连续反斜杠），
    彻底避免旧实现中正则解析导致的反斜杠指数累积。
    """
    dec = json.JSONDecoder()
    while pos < len(text) and text[pos] in ' \t\r\n':
        pos += 1
    val, end = dec.raw_decode(text, pos)
    return val, end


def extract_existing_chapters(block):
    """解析已有 books.js 块中的所有章节 → [(标题, 段落数组)]。

    策略：定位每个 "content: [" 数组，向前回溯最近的 "title:"，
    用 raw_decode 解码标题与数组，能正确处理连续反斜杠等转义。
    由于书对象的 title 与卷的 content 之间隔着 volumes 结构，
    最近的 title 一定是该 content 所属章节的标题。
    """
    chapters = []
    for cm in re.finditer(r'\bcontent:\s*\[', block):
        # 从 content 位置向前找最近的 title:
        title_pos = block.rfind('title:', 0, cm.start())
        if title_pos == -1:
            continue
        t_start = title_pos + len('title:')
        try:
            title, after_title = decode_json_string(block, t_start)
        except (json.JSONDecodeError, ValueError):
            continue
        # 确保 title 与 content 在同一对象：title 结束到 content 开始之间只能有 ", 空白"
        between = block[after_title:cm.start()]
        if not re.match(r'^[,，]\s*$', between):
            continue
        # 让 raw_decode 从 '[' 开始解码整个数组
        c_start = cm.end() - 1
        try:
            paras, _ = decode_json_string(block, c_start)
        except (json.JSONDecodeError, ValueError):
            continue
        if isinstance(title, str) and isinstance(paras, list):
            chapters.append((title, paras))
    return chapters


def _skip_js_string(text, i):
    """text[i] 为双引号时，返回字符串结束后的下标。"""
    i += 1
    n = len(text)
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == '"':
            return i + 1
        i += 1
    return i


def _match_close_bracket(text, open_pos):
    """text[open_pos] == '['，返回与之匹配的 ']' 下标（忽略字符串内的括号）。"""
    depth = 0
    i = open_pos
    n = len(text)
    while i < n:
        c = text[i]
        if c == '"':
            i = _skip_js_string(text, i)
            continue
        if c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _array_tail(block, open_pos, close_pos):
    """返回数组内容末尾（最后一个非空白字符）下标；空数组返回 open_pos。"""
    k = close_pos - 1
    while k > open_pos and block[k] in " \t\r\n":
        k -= 1
    return k


def _line_indent(text, pos):
    """返回 pos 所在行的前导空白字符串。"""
    ls = text.rfind("\n", 0, pos) + 1
    n = 0
    while ls + n < len(text) and text[ls + n] in " \t":
        n += 1
    return text[ls:ls + n]


def chapter_obj_text(title, paras, indent):
    """生成一个章节对象的 JS 文本（title / content 均为双引号字符串）。"""
    title_json = json.dumps(title, ensure_ascii=False)
    paras_json = json.dumps(paras, ensure_ascii=False, indent=2)
    inner = indent + "  "
    paras_json = paras_json.replace("\n", "\n" + inner)
    return (
        indent + "{\n"
        + indent + "  title: " + title_json + ",\n"
        + indent + "  content: " + paras_json + "\n"
        + indent + "}"
    )


def _norm_vol(name):
    """卷名归一化：忽略「第/卷/-/·/空格/标点」差异，便于匹配。"""
    s = re.sub(r'[\s\-—–·.．,，、()（）]', '', name or "")
    for w in ("第", "卷", "部", "篇", "章"):
        s = s.replace(w, "")
    return s


def _find_volume_chapters(block, target_name):
    """在 volumes 结构中定位卷名匹配的 chapters 数组 → (open_pos, close_pos)。

    - 指定 target_name 时按归一化卷名匹配（"第四卷-禁忌之战" 可匹配 "第四卷·禁忌之战"）；
      找不到返回 None，由调用方决定是否新建卷。
    - 未指定 target_name 时返回最后一个卷（增量续写默认追加到末卷）。
    """
    pat = re.compile(
        r'"?name"?\s*:\s*"((?:[^"\\]|\\.)*)"\s*,\s*"?chapters"?\s*:\s*\[', re.S
    )
    key = _norm_vol(target_name) if target_name else None
    last = None
    for m in pat.finditer(block):
        open_pos = m.end() - 1
        close_pos = _match_close_bracket(block, open_pos)
        if close_pos == -1:
            continue
        last = (open_pos, close_pos)
        if key:
            try:
                raw = json.loads('"' + m.group(1) + '"')
            except (json.JSONDecodeError, ValueError):
                raw = m.group(1)
            if _norm_vol(raw) == key:
                return (open_pos, close_pos)
    return None if key else last


def _insert_into_array(block, open_pos, close_pos, obj_texts):
    """把 obj_texts 追加到 block[open_pos, close_pos] 表示的数组末尾（结构安全）。"""
    k = _array_tail(block, open_pos, close_pos)
    has_content = k > open_pos
    sep = ",\n" if has_content else "\n"
    return (
        block[:k + 1] + sep + ",\n".join(obj_texts)
        + block[k + 1:close_pos] + block[close_pos:]
    )


def append_to_books(path, slug, book_title, chapters, source_note, volume_name=None):
    """把章节数据追加/更新到 js/books.source.js（按章节标题去重，合并进已有块）。

    修复说明：
    - 旧章节块【原样保留】——不再整体反序列化后重新序列化，
      从根源上避免反斜杠指数累积。
    - 新章节写入前统一把 ASCII 直引号转为中文弯引号（convert_quotes），
      生成的数据无需转义引号。
    - volumes 结构下按【卷名】定位插入（volume_name），找不到则新建卷；
      旧扁平 chapters 结构仍兼容。
    """
    backup(path)
    content = ""
    existed = False
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        existed = True

    # 写入前统一把 ASCII 直引号转为中文弯引号（杜绝反斜杠转义）
    chapters = [(convert_quotes(t), [convert_quotes(p) for p in paras]) for t, paras in chapters]

    # 查找该 slug 是否已有块
    existing_block = None
    block_start = None
    block_end = None
    if existed:
        # 匹配 window.BOOKS["slug"] = { ... };  块（注意跨行，兼容扁平 chapters 与 volumes 结构）
        pat = re.compile(
            r'(window\.BOOKS\["' + re.escape(slug) + r'"\]\s*=\s*\{.*?\n\s*\};)',
            re.S
        )
        m = pat.search(content)
        if m:
            existing_block = m.group(1)
            block_start = m.start()
            block_end = m.end()

    if existing_block:
        # ---------- 合并进已有块 ----------
        # 仅解析标题做去重；旧章节对象文本保持不动
        old_chs = extract_existing_chapters(existing_block)
        old_titles = {t for t, _ in old_chs}
        new_chs = [(t, p) for t, p in chapters if t not in old_titles]
        if not new_chs:
            print(f"  ℹ️  章节全部已存在（{len(chapters)} 章），跳过写入")
            return False

        if re.search(r'\bvolumes\s*:\s*\[', existing_block):
            loc = _find_volume_chapters(existing_block, volume_name)
            if loc is not None:
                open_pos, close_pos = loc
                indent = _line_indent(existing_block, close_pos) + "  "
                objs = [chapter_obj_text(t, p, indent) for t, p in new_chs]
                new_block = _insert_into_array(existing_block, open_pos, close_pos, objs)
                print(f"  ↳ 追加 {len(new_chs)} 章到卷「{volume_name or '（末卷）'}」")
            else:
                # 目标卷不存在 → 在 volumes 数组末尾新建一个卷
                mvol = re.search(r'\bvolumes\s*:\s*\[', existing_block)
                base = len(_line_indent(existing_block, mvol.start()))
                vol_indent = " " * (base + 2)
                ch_indent = " " * (base + 6)
                objs = [chapter_obj_text(t, p, ch_indent) for t, p in new_chs]
                vol_obj = (
                    vol_indent + "{\n"
                    + vol_indent + "  name: " + json.dumps(volume_name or book_title, ensure_ascii=False) + ",\n"
                    + vol_indent + "  chapters: [\n"
                    + ",\n".join(objs) + "\n"
                    + vol_indent + "  ]\n"
                    + vol_indent + "}"
                )
                open_pos = mvol.end() - 1
                close_pos = _match_close_bracket(existing_block, open_pos)
                new_block = _insert_into_array(existing_block, open_pos, close_pos, [vol_obj])
                print(f"  ↳ 新建卷「{volume_name or book_title}」，写入 {len(new_chs)} 章")
        else:
            # 旧扁平 chapters 结构
            m = re.search(r'\bchapters\s*:\s*\[', existing_block)
            if m:
                open_pos = m.end() - 1
                close_pos = _match_close_bracket(existing_block, open_pos)
                indent = _line_indent(existing_block, close_pos) + "  "
                objs = [chapter_obj_text(t, p, indent) for t, p in new_chs]
                new_block = _insert_into_array(existing_block, open_pos, close_pos, objs)
            else:
                new_block = existing_block

        content = content[:block_start] + new_block + content[block_end:]
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return True

    # ---------- 新增块 ----------
    existing_titles = set()
    if existed:
        for t, _ in extract_existing_chapters(content):
            existing_titles.add(t)

    new_chs = [(t, p) for t, p in chapters if t not in existing_titles]
    if not new_chs:
        print(f"  ℹ️  章节全部已存在（{len(chapters)} 章），跳过写入")
        return False

    if volume_name:
        chs = [chapter_obj_text(t, p, "        ") for t, p in new_chs]
        body = (
            "  title: " + json.dumps(book_title, ensure_ascii=False) + ",\n"
            "  volumes: [\n"
            "    {\n"
            "      name: " + json.dumps(volume_name, ensure_ascii=False) + ",\n"
            "      chapters: [\n"
            + ",\n".join(chs) + "\n"
            "      ]\n"
            "    }\n"
            "  ]\n"
        )
    else:
        chs = [chapter_obj_text(t, p, "      ") for t, p in new_chs]
        body = (
            "  title: " + json.dumps(book_title, ensure_ascii=False) + ",\n"
            "  chapters: [\n"
            + ",\n".join(chs) + "\n"
            "  ]\n"
        )

    block = (
        "\n/* 《" + book_title + "》 由 import_book.py 生成于 "
        + datetime.date.today().isoformat() + "，来源：" + source_note + " */\n"
        "window.BOOKS[" + json.dumps(slug, ensure_ascii=False) + "] = {\n"
        + body +
        "};\n"
    )

    if existed:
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
            "   拾卷 · 章节数据源（由 import_book.py 自动生成）\n"
            "   结构：window.BOOKS[slug] = { title, volumes: [{ name, chapters: [{ title, content }] }] }\n"
            "   本文件是唯一正文数据源；js/books.js 与 chapters/ 由 split_books.js 生成。\n"
            "   ===================================================== */\n"
            "window.BOOKS = window.BOOKS || {};\n\n"
            "(function(){\n  \"use strict\";\n\n"
        )
        with open(path, "w", encoding="utf-8") as f:
            f.write(header + block + "\n})();\n")
    return True

def append_to_novels(path, novel):
    """把小说元数据追加/更新到 js/novels.js（按 slug 去重更新）。

    更新已有条目时：只刷新 words / chapters / latest 三个字段，
    其余字段（name / author / tagline / desc / tags / category /
    status / coverClass / id）一律保留文件中的原值——避免增量导入把
    手工编写的品牌信息覆盖掉，也避免解析长文本（desc 等）出错。
    """
    backup(path)
    existed = False
    content = ""
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        existed = True

    # 找到该 slug 的完整对象块：从 { 到匹配的 }
    slug_pattern = re.compile(
        r'(\n\s*\{\n\s*id:\s*"[^"]*",\n\s*slug:\s*"' + re.escape(novel["slug"]) + r'")(.*?)(\n\s*\})',
        re.S
    )
    m = slug_pattern.search(content)
    if existed and m:
        # ---------- 更新已有条目：仅刷新三个统计字段 ----------
        head, body, tail = m.groups()

        def repl(field, value):
            nonlocal body
            if field == "latest":
                body = re.sub(
                    r'\blatest:\s*"(?:[^"\\]|\\.)*"',
                    "latest: " + json.dumps(value, ensure_ascii=False),
                    body, count=1
                )
            else:
                body = re.sub(
                    r'\b' + field + r':\s*\d+',
                    field + ": " + str(value),
                    body, count=1
                )

        repl("words", novel["words"])
        repl("chapters", novel["chapters"])
        repl("latest", novel["latest"])

        new_block = head + body + tail
        content = content[:m.start()] + new_block + content[m.end():]
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        return True

    block = novel_block(novel)
    if existed:
        marker = "];"
        if marker in content:
            # 在数组结束标记前插入：确保前一个对象后有逗号
            idx = content.rfind(marker)
            prefix = content[:idx].rstrip()
            if not prefix.endswith(","):
                last_brace = prefix.rfind("}")
                if last_brace != -1 and not prefix[last_brace:].lstrip().startswith(","):
                    content = content[:last_brace + 1] + "," + content[last_brace + 1:]
            content = content.replace(marker, block + "\n" + marker)
        else:
            content += block
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
    else:
        header = (
            "/* =====================================================\n"
            "   拾卷 · 小说数据源（由 import_book.py 自动生成）\n"
            "   ===================================================== */\n"
            "window.NOVELS = [\n"
        )
        with open(path, "w", encoding="utf-8") as f:
            f.write(header + block + "\n];\n")
    return True

def novel_block(novel):
    """构造 novels.js 中一条对象文本"""
    return (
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

def slugify(base):
    """书名/文件名 → slug 兜底"""
    s = re.sub(r'[^\w\u4e00-\u9fa5-]', '-', base)
    return s.strip("-") or "book"

def cn2num(s):
    """中文数字转阿拉伯数字"""
    cn_map = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5",
              "六": "6", "七": "7", "八": "8", "九": "9", "十": "10"}
    return cn_map.get(s, s)

def vol_suffix(vol_name):
    """从卷名提取卷号后缀，如 第一卷-灰籍 → v1；第二卷 → v2"""
    m = re.search(r'第?\s*([一二三四五六七八九十\d]+)\s*卷', vol_name)
    if m:
        return "v" + str(cn2num(m.group(1)))
    return "v" + re.sub(r'[^\w\u4e00-\u9fa5]', '', vol_name)[:4]

def count_words(chapters):
    return sum(len("".join(paras)) for _, paras in chapters)

def _find_node():
    """定位可用的 node 可执行文件（PATH 优先，其次托管目录）。"""
    cands = [
        shutil.which("node"),
        r"C:\Users\Administrator\.workbuddy\binaries\node\versions\22.22.2-6\node.exe",
    ]
    for c in cands:
        if c and os.path.exists(c):
            return c
    return None

def run_split():
    """调用 node scripts/split_books.js，从 books.source.js 重建索引与分片。"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    script = os.path.join(root, "scripts", "split_books.js")
    if not os.path.exists(script):
        print("  ⚠️  未找到 scripts/split_books.js，请手动运行：node scripts/split_books.js")
        return
    node = _find_node()
    if not node:
        print("  ⚠️  未找到 node，请手动运行：node scripts/split_books.js")
        return
    print("\n🔧 正在重新生成目录索引与正文分片 ...")
    rc = subprocess.call([node, script], cwd=root)
    if rc != 0:
        print("  ❌ split_books.js 执行失败，请检查上面的输出")

# ---------- 主流程 ----------
def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    src = sys.argv[1]
    if not os.path.exists(src):
        print(f"❌ 路径不存在：{src}")
        sys.exit(1)

    args = sys.argv[2:]
    params = {}
    i = 0
    while i < len(args):
        if args[i].startswith("--") and i + 1 < len(args):
            params[args[i][2:]] = args[i + 1]
            i += 2
        else:
            print(f"未知参数：{args[i]}")
            sys.exit(1)

    slug = params.get("slug")
    name = params.get("name")
    prefix = params.get("prefix", "")
    volume = params.get("volume")
    author = params.get("author", "拾卷子")
    category = params.get("category", "科幻")
    status = params.get("status", "连载")
    tagline = params.get("tagline", "")
    desc = params.get("desc", "")

    base_dir = os.path.dirname(os.path.abspath(__file__))
    js_dir = os.path.join(base_dir, "..", "js")
    novels_path = os.path.join(js_dir, "novels.js")
    source_path = os.path.join(js_dir, "books.source.js")  # 唯一正文数据源

    is_dir = os.path.isdir(src)
    src_disp = src.replace("\\", "/")

    # ---------- 模式 1/2：单文件 ----------
    if not is_dir:
        if not (src.lower().endswith(".txt") or src.lower().endswith(".md")):
            print(f"❌ 仅支持 .txt / .md 文件，或目录：{src}")
            sys.exit(1)
        chapters, enc = chapters_from_file(src)
        base = os.path.splitext(os.path.basename(src))[0]
        if not slug:
            slug = slugify(base).replace(" ", "-").lower()
        if not name:
            name = base
        words = count_words(chapters)
        latest = chapters[-1][0] if chapters else ""
        novel = {
            "id": "n" + datetime.datetime.now().strftime("%H%M%S"),
            "slug": slug,
            "name": name,
            "author": author,
            "tagline": tagline or f"《{name}》— 一键导入的小说，简介待补充。",
            "desc": desc or f"《{name}》由导入脚本自动生成，可编辑 js/novels.js 补充简介。",
            "tags": [category],
            "category": category,
            "status": status,
            "words": words,
            "chapters": len(chapters),
            "coverClass": "c1",
            "latest": latest
        }
        ok = append_to_books(source_path, slug, name, chapters, src_disp,
                             volume_name=volume)
        if ok:
            append_to_novels(novels_path, novel)
        print(f"\n✅ 导入完成（单文件 · {enc}）")
        print(f"   书名：{name} | slug：{slug}")
        print(f"   章节：{len(chapters)} 章 | 字数：约 {words}")
        run_split()
        return

    # ---------- 模式 3：目录 ----------
    subdirs = sorted([d for d in os.listdir(src)
                      if os.path.isdir(os.path.join(src, d)) and not d.startswith(".")])
    md_files = sorted([f for f in os.listdir(src)
                       if f.lower().endswith(".md") and not f.startswith("~")])

    if subdirs:
        # 3a：分卷结构 —— 每个子目录 = 一卷
        vols = []
        for vol_dir in subdirs:
            md_list = sorted([f for f in os.listdir(os.path.join(src, vol_dir))
                              if f.lower().endswith(".md") and not f.startswith("~")])
            if not md_list:
                print(f"⚠️  卷「{vol_dir}」暂无章节文件，跳过")
                continue
            chapters = []
            for md in md_list:
                chs, enc = chapters_from_file(os.path.join(src, vol_dir, md))
                for t, p in chs:
                    chapters.append((t, p))
            vols.append((vol_dir, chapters))
            print(f"📖 卷「{vol_dir}」：{len(chapters)} 章")

        if not vols:
            print("没有找到任何章节，退出。")
            sys.exit(1)

        total_chapters = sum(len(c) for _, c in vols)
        total_words = sum(count_words(c) for _, c in vols)

        if slug:
            # ---------- 合并进【一本书】的多卷（推荐：多卷长篇增量续写） ----------
            book_title = name if name else os.path.basename(src)
            changed = False
            for vol_name, chapters in vols:
                ok = append_to_books(source_path, slug, book_title, chapters,
                                     src_disp + "/" + vol_name, volume_name=vol_name)
                changed = changed or ok
            if changed:
                latest = vols[-1][1][-1][0] if vols and vols[-1][1] else ""
                append_to_novels(novels_path, {
                    "id": slug,
                    "slug": slug,
                    "name": book_title,
                    "author": author,
                    "tagline": tagline or f"《{book_title}》— 一键导入，简介待补充。",
                    "desc": desc or f"《{book_title}》由导入脚本自动生成，可编辑 js/novels.js 补充简介。",
                    "tags": [category],
                    "category": category,
                    "status": status,
                    "words": total_words,
                    "chapters": total_chapters,
                    "coverClass": "c1",
                    "latest": latest,
                })
            print(f"\n🎉 导入完成（合并进《{book_title}》，slug: {slug}）")
            print(f"   共 {len(vols)} 卷，{total_chapters} 章，约 {total_words} 字")
            run_split()
            return

        # ---------- 旧行为：每卷生成一本独立书 ----------
        latest_all = ""
        for vol_name, chapters in vols:
            vol_slug = (prefix + "-" if prefix else "") + vol_suffix(vol_name)
            vol_title = (name if name else os.path.basename(src)) + "·" + vol_name
            words = count_words(chapters)
            latest_all = chapters[-1][0] if chapters else latest_all
            ok = append_to_books(source_path, vol_slug, vol_title, chapters,
                                 src_disp + "/" + vol_name, volume_name=vol_name)
            if ok:
                vol_novel = {
                    "id": "n" + datetime.datetime.now().strftime("%H%M%S") + vol_suffix(vol_name),
                    "slug": vol_slug,
                    "name": vol_title,
                    "author": author,
                    "tagline": tagline or f"《{vol_title}》— 一键导入，简介待补充。",
                    "desc": desc or f"《{vol_title}》由导入脚本自动生成，可编辑 js/novels.js 补充简介。",
                    "tags": [category],
                    "category": category,
                    "status": status,
                    "words": words,
                    "chapters": len(chapters),
                    "coverClass": "c1",
                    "latest": chapters[-1][0] if chapters else ""
                }
                append_to_novels(novels_path, vol_novel)
                print(f"✅ 已写入《{vol_title}》（slug: {vol_slug}，{len(chapters)} 章，约 {words} 字）")

        print(f"\n🎉 导入完成（分卷目录）：共 {len(vols)} 卷，{total_chapters} 章，约 {total_words} 字")
        run_split()
        return

    # 3b：平铺目录 —— 目录下多个 md 文件，每文件一章，合并为一本书
    if md_files:
        chapters = []
        for md in md_files:
            chs, enc = chapters_from_file(os.path.join(src, md))
            for t, p in chs:
                chapters.append((t, p))
        if not chapters:
            print("目录内没有可解析的章节，退出。")
            sys.exit(1)
        base = os.path.basename(src.rstrip("/\\"))
        if not slug:
            slug = slugify(base).replace(" ", "-").lower()
        if not name:
            name = base
        words = count_words(chapters)
        latest = chapters[-1][0] if chapters else ""
        novel = {
            "id": "n" + datetime.datetime.now().strftime("%H%M%S"),
            "slug": slug,
            "name": name,
            "author": author,
            "tagline": tagline or f"《{name}》— 一键导入的小说，简介待补充。",
            "desc": desc or f"《{name}》由导入脚本自动生成，可编辑 js/novels.js 补充简介。",
            "tags": [category],
            "category": category,
            "status": status,
            "words": words,
            "chapters": len(chapters),
            "coverClass": "c1",
            "latest": latest
        }
        ok = append_to_books(source_path, slug, name, chapters, src_disp,
                             volume_name=volume)
        if ok:
            append_to_novels(novels_path, novel)
        print(f"\n✅ 导入完成（平铺目录 · {enc}）")
        print(f"   书名：{name} | slug：{slug}")
        print(f"   章节：{len(chapters)} 章 | 字数：约 {words}")
        run_split()
        return

    print(f"❌ 目录「{src}」下既没有子目录（分卷），也没有 md 文件，无法导入。")
    sys.exit(1)

if __name__ == "__main__":
    main()
