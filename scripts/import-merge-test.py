#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""拾卷 · 导入合并逻辑测试

验证 import_book.append_to_books 在 volumes 结构下的行为：
  1. 按卷名定位（"第四卷-禁忌之战" → "第四卷·禁忌之战"）
  2. 卷不存在时新建卷
  3. 章节标题去重（重复导入返回 False，不改文件）
  4. 产物仍是合法 JS，且原书其它内容不受影响

用法：python scripts/import-merge-test.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import import_book as ib  # noqa: E402

SRC = os.path.join(ROOT, "js", "books.source.js")
NODE = ib._find_node()

PASS, FAIL = 0, 0


def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        print(f"  ❌ {name} {extra}")


def load_books(path):
    """用 node 解析 js 文件，返回 {slug: {title, volumes:[{name, titles:[]}]}}"""
    js = (
        'const fs=require("fs"),vm=require("vm");'
        'const s={window:{}};vm.createContext(s);'
        'vm.runInContext(fs.readFileSync(process.argv[1],"utf8"),s);'
        'const B=s.window.BOOKS||{};const out={};'
        'for(const k of Object.keys(B)){'
        'const v=(B[k].volumes&&B[k].volumes.length)?B[k].volumes:[{name:"",chapters:B[k].chapters||[]}];'
        'out[k]={title:B[k].title,volumes:v.map(x=>({name:x.name,titles:(x.chapters||[]).map(c=>c.title)}))};}'
        'process.stdout.write(JSON.stringify(out));'
    )
    r = subprocess.run([NODE, "-e", js, path], capture_output=True, encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError("node 解析失败：" + r.stderr)
    return json.loads(r.stdout)


def main():
    if not NODE:
        print("⚠️  未找到 node，跳过测试")
        return 0

    tmpdir = tempfile.mkdtemp(prefix="shijuan-merge-")
    work = os.path.join(tmpdir, "books.source.js")
    shutil.copy2(SRC, work)

    before = load_books(work)
    base_count = sum(len(v["titles"]) for v in before["jinshi"]["volumes"])
    print(f"📚 原始 jinshi：{len(before['jinshi']['volumes'])} 卷 / {base_count} 章\n")

    # ---------- 1. 按卷名插入 ----------
    print("[1] 按卷名定位插入（第四卷-禁忌之战）")
    ok = ib.append_to_books(
        work, "jinshi", "烬世：灰域觉醒",
        [("第900章 测试甲", ["甲段一", "甲段二"]), ("第901章 测试乙", ["乙段"])],
        "test", volume_name="第四卷-禁忌之战",
    )
    check("返回 True（有写入）", ok is True)
    after = load_books(work)
    vols = {v["name"]: v["titles"] for v in after["jinshi"]["volumes"]}
    v4 = [n for n in vols if "禁忌之战" in n]
    check("第四卷仍存在", len(v4) == 1, str(list(vols)))
    if v4:
        check("新章节进入第四卷", "第900章 测试甲" in vols[v4[0]] and "第901章 测试乙" in vols[v4[0]])
        check("新章节未混入第一卷", "第900章 测试甲" not in vols.get("第一卷·灰籍", []))
    check("总卷数未变", len(after["jinshi"]["volumes"]) == len(before["jinshi"]["volumes"]))
    check("总章数 +2", sum(len(v["titles"]) for v in after["jinshi"]["volumes"]) == base_count + 2)

    # ---------- 2. 卷不存在 → 新建卷 ----------
    print("\n[2] 不存在的卷 → 自动新建")
    ok2 = ib.append_to_books(
        work, "jinshi", "烬世：灰域觉醒",
        [("第902章 测试丙", ["丙段"])],
        "test", volume_name="第六卷-新纪元",
    )
    check("返回 True", ok2 is True)
    after2 = load_books(work)
    v6 = [v for v in after2["jinshi"]["volumes"] if "新纪元" in v["name"]]
    check("新卷已创建", len(v6) == 1)
    if v6:
        check("新卷含新章节", "第902章 测试丙" in v6[0]["titles"])
    check("卷数 +1", len(after2["jinshi"]["volumes"]) == len(before["jinshi"]["volumes"]) + 1)

    # ---------- 3. 去重 ----------
    print("\n[3] 重复导入去重")
    size_before = os.path.getsize(work)
    ok3 = ib.append_to_books(
        work, "jinshi", "烬世：灰域觉醒",
        [("第900章 测试甲", ["甲段一", "甲段二"])],
        "test", volume_name="第四卷-禁忌之战",
    )
    check("返回 False（全部已存在）", ok3 is False)
    check("文件未被改写", os.path.getsize(work) == size_before)

    # ---------- 4. 其它书 / 原内容不受影响 ----------
    print("\n[4] 其它内容完整性")
    after3 = load_books(work)
    check("nily 仍存在", "nily" in after3)
    check("nily 卷数不变", len(after3["nily"]["volumes"]) == len(before["nily"]["volumes"]))
    check("jinshi 标题不变", after3["jinshi"]["title"] == "烬世：灰域觉醒")
    check("第一卷章数不变",
          len([v for v in after3["jinshi"]["volumes"] if v["name"] == "第一卷·灰籍"][0]["titles"])
          == len([v for v in before["jinshi"]["volumes"] if v["name"] == "第一卷·灰籍"][0]["titles"]))
    check("无多余反斜杠", work and "\\\\\\" not in open(work, encoding="utf-8").read())

    shutil.rmtree(tmpdir, ignore_errors=True)
    print(f"\n{'=' * 46}\n通过 {PASS} / {PASS + FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
