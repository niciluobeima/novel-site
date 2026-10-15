# -*- coding: utf-8 -*-
"""
一次性脚本：为 wdtfmysx（我的天赋没有上限）和 wycbzwx（我以残碑镇万仙）
准备只含真章节文件的干净临时目录（剔除大纲/计划/目录/设定文件）。
输出到 source/clean_import/<slug>/<卷名>/ 下。
"""
import os, shutil

DEST_ROOT = r"C:/Users/Administrator/Desktop/调屏和项目/novel-site/source/clean_import"

# 源 -> slug 映射
BOOKS = {
    "我的天赋没有上限": "wdtfmysx",
    "我以残碑镇万仙": "wycbzwx",
}

# 排除文件名关键词
DIRTY_KEYWORDS = ["大纲", "计划", "目录", "设定", "说明", "README", "卷名", "推进"]

def is_dirty(filename):
    return any(kw in filename for kw in DIRTY_KEYWORDS)

for book_name, slug in BOOKS.items():
    src = f"E:/{book_name}/长篇版"
    dest = os.path.join(DEST_ROOT, slug)
    if not os.path.isdir(src):
        print(f"[{slug}] 源目录不存在: {src}")
        continue
    # 清理旧目标
    if os.path.isdir(dest):
        shutil.rmtree(dest)
    os.makedirs(dest, exist_ok=True)
    total = 0
    for item in sorted(os.listdir(src)):
        sdir = os.path.join(src, item)
        if not os.path.isdir(sdir):
            # 顶层非目录文件（如 00-小说设定.md），跳过
            continue
        vname = item
        vdest = os.path.join(dest, vname)
        os.makedirs(vdest, exist_ok=True)
        count = 0
        for fname in sorted(os.listdir(sdir)):
            if not fname.endswith(".md"):
                continue
            if is_dirty(fname):
                print(f"  [{slug}/{vname}] 跳过脏文件: {fname}")
                continue
            shutil.copy2(os.path.join(sdir, fname), os.path.join(vdest, fname))
            count += 1
        total += count
        print(f"  [{slug}/{vname}] 复制 {count} 章")
    print(f"  >>> {slug} 共 {total} 章")
    print()

print("干净导入目录准备完成！")
print(f"目录: {DEST_ROOT}")
