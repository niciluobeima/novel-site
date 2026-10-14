#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《烬世：灰域觉醒》源重建脚本：从源 md 重新生成干净的 jinshi 块

背景：
    import_book.py 早期增量合并时，正则未正确处理连续反斜杠，
    导致 ASCII 直引号 " 被反复转义，反斜杠指数累积（1→3→7…）。
    本脚本从 E:/烬世-灰域觉醒/长篇版 的 461 个源 md 重新生成，
    并把 ASCII 对话引号成对转换为中文弯引号 " "，
    从根源上消除反斜杠转义问题。

输出：
    js/books.source.js（唯一正文源）中 window.BOOKS["jinshi"] 的块
    （五卷合并，volumes 内联结构）。
    - 若该文件已存在，只【替换 jinshi 块】，其它书（如 nily）原样保留；
    - 旧文件自动备份为 .bak.regenerate。
    写完后自动执行 scripts/split_books.js 重建 js/books.js 与 chapters/。
"""

import os
import re
import json
import shutil
import datetime
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import import_book as ib  # noqa: E402  （复用 run_split）

SRC = r"E:/烬世-灰域觉醒/长篇版"
BOOK_SLUG = "jinshi"
BOOK_TITLE = "烬世：灰域觉醒"

# 卷目录顺序（按书名卷序）
VOL_ORDER = ["第一卷-灰籍", "第二卷-烬城", "第三卷-灰潮起源", "第四卷-禁忌之战", "第五卷-星海之门"]

CHAPTER_RE = re.compile(r'^##\s*(第\s*[0-9一二三四五六七八九十百千万零〇两]+\s*章.*)$')
SUBSECTION_RE = re.compile(r'^#{2,4}\s*[一二三四五六七八九十]+$')


def convert_quotes(text):
    """把段落中的 ASCII 直引号 " 成对转换为中文弯引号 " "。

    算法：按字符扫描，遇 " 时根据当前状态切换为左引号或右引号。
    仅对 ASCII 双引号处理；中文弯引号、单引号原样保留。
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


def parse_md(path):
    """解析单个 md 文件 → (章节标题, [段落])。

    - 跳过 # 书名头
    - ## 第X章 … 作为章节标题（仅首个）
    - ### 一/二/三 小节 → 段落 "※ 一"
    - 其余非空行作为正文段落（引号按段转换）
    """
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    title = None
    paras = []
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.startswith('# ') and not s.startswith('## '):
            continue  # 书名头
        m = CHAPTER_RE.match(s)
        if m:
            if title is None:
                title = m.group(1).strip()
            continue  # 后续同名标题忽略
        if SUBSECTION_RE.match(s):
            label = s.lstrip('#').strip()
            paras.append('※ ' + label)
            continue
        if s.startswith('#'):
            continue  # 其他标题行跳过
        paras.append(convert_quotes(s))

    if title is None:
        base = os.path.splitext(os.path.basename(path))[0]
        title = base.replace('-', ' ')
    return title, paras


def load_volumes():
    """按卷顺序读取全部章节 → [(卷名, [(章名, [段落])])]"""
    volumes = []
    for vol_name in VOL_ORDER:
        vol_dir = os.path.join(SRC, vol_name)
        if not os.path.isdir(vol_dir):
            print(f"⚠️  卷目录不存在：{vol_dir}")
            continue
        md_files = sorted(f for f in os.listdir(vol_dir) if f.lower().endswith('.md') and not f.startswith('~'))
        chapters = []
        for fn in md_files:
            title, paras = parse_md(os.path.join(vol_dir, fn))
            chapters.append((title, paras))
        volumes.append((vol_name, chapters))
        print(f"📖 {vol_name}：{len(chapters)} 章")
    return volumes


def chapter_obj(title, paras, indent='        '):
    """生成一个章节对象的 JS 文本（indent 为 title 行的缩进）。"""
    title_json = json.dumps(title, ensure_ascii=False)
    paras_json = json.dumps(paras, ensure_ascii=False, indent=2)
    # 将 paras_json 的多行缩进统一为与 title 对齐
    inner_indent = indent + '  '
    paras_json = paras_json.replace('\n', '\n' + inner_indent)
    return (
        indent + '{\n'
        + indent + '  title: ' + title_json + ',\n'
        + indent + '  content: ' + paras_json + '\n'
        + indent + '}'
    )


def build_jinshi_block(volumes):
    """构造 window.BOOKS["jinshi"] = {...}; 块文本（不含文件头 / 工具函数）。"""
    lines = []
    lines.append('window.BOOKS["' + BOOK_SLUG + '"] = {')
    lines.append('  title: ' + json.dumps(BOOK_TITLE, ensure_ascii=False) + ',')
    lines.append('  volumes: [')
    for vi, (vol_name, chapters) in enumerate(volumes):
        vol_display = vol_name.replace('-', '·')
        # 卷名如 第一卷·灰籍
        lines.append('    {')
        lines.append('      name: ' + json.dumps(vol_display, ensure_ascii=False) + ',')
        lines.append('      chapters: [')
        ch_objs = [chapter_obj(t, p) for t, p in chapters]
        lines.append(',\n'.join(ch_objs))
        lines.append('      ]')
        lines.append('    }' if vi == len(volumes) - 1 else '    },')
    lines.append('  ]')
    lines.append('};')
    return '\n'.join(lines)


def build_books_js(volumes):
    """构造【完整】books.source.js 内容（仅当目标文件不存在时使用）。"""
    lines = []
    lines.append('/* =====================================================')
    lines.append('   拾卷 · 章节数据源（唯一正文来源）')
    lines.append('   结构：window.BOOKS[slug] = { title, volumes: [{ name, chapters: [{ title, content }] }] }')
    lines.append('   content 使用数组表示段落，每项一段。')
    lines.append('   本文件由 scripts/_regenerate_books.py 从源 md 重新生成，')
    lines.append('   对话引号已规范为中文弯引号，无转义反斜杠。')
    lines.append('   生成时间：' + datetime.date.today().isoformat())
    lines.append('   ===================================================== */')
    lines.append('window.BOOKS = window.BOOKS || {};')
    lines.append('')
    lines.append('(function(){')
    lines.append('  "use strict";')
    lines.append('')
    lines.append(build_jinshi_block(volumes))
    lines.append('')
    lines.append('/* 工具函数：展平合并书的所有章节（带卷信息） */')
    lines.append('window.getFlatChapters = function(slug) {')
    lines.append('  const book = window.BOOKS && window.BOOKS[slug];')
    lines.append('  if (!book) return [];')
    lines.append('  if (book.volumes && book.volumes.length) {')
    lines.append('    const flat = [];')
    lines.append('    book.volumes.forEach((vol, vi) => {')
    lines.append('      (vol.chapters || []).forEach((ch, ci) => {')
    lines.append('        flat.push({ volumeIndex: vi, volumeName: vol.name, chapterIndexInVolume: ci, title: ch.title, content: ch.content });')
    lines.append('      });')
    lines.append('    });')
    lines.append('    return flat;')
    lines.append('  }')
    lines.append('  // 兼容旧结构（扁平 chapters）')
    lines.append('  return book.chapters.map((ch, ci) => ({ volumeIndex: 0, volumeName: book.title || "", chapterIndexInVolume: ci, title: ch.title, content: ch.content }));')
    lines.append('};')
    lines.append('window.getBookTotalChapters = function(slug) {')
    lines.append('  return window.getFlatChapters(slug).length;')
    lines.append('};')
    lines.append('})();')
    lines.append('')
    return '\n'.join(lines)


def main():
    if not os.path.isdir(SRC):
        print(f"❌ 源目录不存在：{SRC}")
        return 1

    volumes = load_volumes()
    total = sum(len(ch) for _, ch in volumes)
    print(f"\n共 {len(volumes)} 卷，{total} 章")

    full = build_books_js(volumes)
    m = re.search(r'window\.BOOKS\["' + BOOK_SLUG + r'"\]\s*=\s*\{.*?\n\s*\};', full, re.S)
    block = m.group(0) if m else full

    out = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)), '..', 'js', 'books.source.js'))

    if os.path.exists(out):
        with open(out, encoding='utf-8') as f:
            text = f.read()
        shutil.copy2(out, out + '.bak.regenerate')
        print("已备份 → " + os.path.basename(out) + ".bak.regenerate")
        m2 = re.search(r'window\.BOOKS\["' + BOOK_SLUG + r'"\]\s*=\s*\{.*?\n\s*\};', text, re.S)
        if m2:
            text = text[:m2.start()] + block + text[m2.end():]
            print("[替换] 已更新 books.source.js 中的 jinshi 块（其它书保留）")
        else:
            idx = text.rfind("})();")
            if idx != -1:
                text = text[:idx] + block + "\n\n" + text[idx:]
            else:
                text = text + "\n" + block + "\n"
            print("[新增] 未找到 jinshi 块，已插入")
        with open(out, 'w', encoding='utf-8') as f:
            f.write(text)
    else:
        with open(out, 'w', encoding='utf-8') as f:
            f.write(full)
        print("✅ 已新建 " + out)

    print("   books.source.js 大小：" + str(os.path.getsize(out)) + " 字节")
    ib.run_split()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
