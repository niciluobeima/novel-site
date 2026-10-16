# -*- coding: utf-8 -*-
"""从 sensenova 工具结果文件中提取 b64_json 并保存为 PNG 候选图标"""
import json, base64, sys, os

def extract(src_path, out_path):
    with open(src_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    b64 = data.get("b64_json") or data.get("image") or data.get("data")
    if isinstance(b64, list):
        b64 = b64[0]
    if isinstance(b64, dict):
        b64 = b64.get("b64_json") or b64.get("image")
    if not b64:
        print("未找到 b64_json 字段，可用键:", list(data.keys()))
        return False
    raw = base64.b64decode(b64)
    with open(out_path, "wb") as f:
        f.write(raw)
    print(f"✅ {os.path.basename(out_path)}: {len(raw)} 字节")
    return True

if __name__ == "__main__":
    src = sys.argv[1]
    out = sys.argv[2]
    extract(src, out)