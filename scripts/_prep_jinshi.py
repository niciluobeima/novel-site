# -*- coding: utf-8 -*-
"""
预处理烬世源文件：复制到临时目录并清理 '---' 分隔线。
源目录保持不变（不污染正式数据）。
"""
import os, re, shutil

SRC = r"E:/烬世-灰域觉醒/长篇版"
DST = r"C:/tmp/烬世-长篇版-导入源"
VOLUMES = ["第一卷-灰籍", "第二卷-烬城", "第三卷-灰潮起源", "第四卷-禁忌之战", "第五卷-星海之门"]

if os.path.exists(DST):
    shutil.rmtree(DST)
os.makedirs(DST)

total_files = 0
cleaned = 0
for vol in VOLUMES:
    src_dir = os.path.join(SRC, vol)
    dst_dir = os.path.join(DST, vol)
    os.makedirs(dst_dir, exist_ok=True)
    files = sorted(f for f in os.listdir(src_dir) if f.endswith(".md"))
    for f in files:
        with open(os.path.join(src_dir, f), "r", encoding="utf-8") as fh:
            content = fh.read()
        # 删除独立成行的 '---'
        new_content = re.sub(r'^---\s*$\n?', '', content, flags=re.M)
        if new_content != content:
            cleaned += 1
        with open(os.path.join(dst_dir, f), "w", encoding="utf-8") as fh:
            fh.write(new_content)
        total_files += 1

print(f"✅ 预处理完成：{total_files} 个文件复制到 {DST}，其中 {cleaned} 个文件清理了 '---' 分隔线")
