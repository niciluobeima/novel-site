# -*- coding: utf-8 -*-
"""将 icons/candidates/ 下的某张候选图应用为拾卷 PWA 正式图标。

用法:
    python scripts/apply_icon_candidate.py <候选图路径> [--bg-color #RRGGBB]

行为:
- 源图按比例缩放(cover)到目标尺寸，居中裁剪，输出:
  icon-192.png / icon-512.png / favicon-32.png / apple-touch-icon-180.png
- maskable 变体: 内容收缩到中心 80% 直径圆内(安全区)，四周填充背景色，
  输出 icon-maskable-192.png / icon-maskable-512.png
- 自动读取 manifest.webmanifest 中的 background_color 作为默认背景色，
  也可用 --bg-color 覆盖。
"""
import argparse
import json
import os
from PIL import Image, ImageOps

SITE = r"C:/Users/Administrator/Desktop/调屏和项目/novel-site"
ICONS_DIR = os.path.join(SITE, "icons")
MANIFEST = os.path.join(SITE, "manifest.webmanifest")

OUTPUTS = {
    "icon-192.png": 192,
    "icon-512.png": 512,
    "favicon-32.png": 32,
    "apple-touch-icon-180.png": 180,
}
MASKABLE = {
    "icon-maskable-192.png": 192,
    "icon-maskable-512.png": 512,
}


def load_bg_color(manifest_path, override=None):
    if override:
        c = override.lstrip("#")
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
    try:
        with open(manifest_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        hex_color = data.get("background_color", "#FBF7EF").lstrip("#")
        return tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4)) + (255,)
    except Exception:
        return (251, 247, 239, 255)  # 默认暖白


def fit_cover(img, target_size):
    """把图片 cover 到 target_size×target_size，居中裁剪，返回 RGBA"""
    w, h = img.size
    scale = max(target_size / w, target_size / h)
    nw, nh = int(round(w * scale)), int(round(h * scale))
    resized = img.resize((nw, nh), Image.LANCZOS)
    left = (nw - target_size) // 2
    top = (nh - target_size) // 2
    return resized.crop((left, top, left + target_size, top + target_size)).convert("RGBA")


def make_maskable(img, target_size, bg):
    """内容收缩到中心 80% 直径圆内，四周填充背景色"""
    # 先 cover 到 target_size
    base = fit_cover(img, target_size)
    # 在中心 80% 区域内再缩放一次
    inner = int(target_size * 0.80)
    inner_img = fit_cover(img, inner)
    canvas = Image.new("RGBA", (target_size, target_size), bg)
    offset = (target_size - inner) // 2
    canvas.paste(inner_img, (offset, offset))
    return canvas


def main():
    parser = argparse.ArgumentParser(description="应用候选图为 PWA 正式图标")
    parser.add_argument("src", help="候选图路径，如 icons/candidates/candidate-5-gold-white.png")
    parser.add_argument("--bg-color", default=None, help="背景色 #RRGGBB，默认取 manifest")
    args = parser.parse_args()

    src = os.path.join(SITE, args.src) if not os.path.isabs(args.src) else args.src
    img = Image.open(src).convert("RGB")
    bg = load_bg_color(MANIFEST, args.bg_color)

    for name, size in OUTPUTS.items():
        out = os.path.join(ICONS_DIR, name)
        fit_cover(img, size).save(out, "PNG")
        print(f"  ✅ {name} ({size}x{size})")

    for name, size in MASKABLE.items():
        out = os.path.join(ICONS_DIR, name)
        make_maskable(img, size, bg).save(out, "PNG")
        print(f"  ✅ {name} ({size}x{size}, maskable, bg={args.bg_color or 'manifest'})")

    print("\n完成！输出目录:", ICONS_DIR)


if __name__ == "__main__":
    main()