# -*- coding: utf-8 -*-
"""生成拾卷 PWA 图标（绿底白字"拾"），输出 PNG 192 / 512 / maskable / favicon-32/180。
品牌色 #6FAF8B，白色"拾"字，黑体。
"""
import os
from PIL import Image, ImageDraw, ImageFont

OUT = r"C:/Users/Administrator/Desktop/调屏和项目/novel-site/icons"
os.makedirs(OUT, exist_ok=True)

GREEN = (111, 175, 139, 255)       # #6FAF8B
GREEN_LIGHT = (139, 199, 162, 255) # 顶部渐变浅色
WHITE = (255, 253, 248, 255)       # #FFFDF8 暖白

FONT_PATH = r"C:/Windows/Fonts/simhei.ttf"
FALLBACKS = [FONT_PATH, r"C:/Windows/Fonts/msyh.ttc", r"C:/Windows/Fonts/simsun.ttc"]

def load_font(size):
    for p in [FONT_PATH, *FALLBACKS[1:]]:
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()

def draw_icon(size, radius_ratio=0.22, text_ratio=0.58, gradient=True):
    """绘制一张图标"""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # 圆角矩形背景（带垂直渐变）
    radius = int(size * radius_ratio)
    # 先生成一张渐变图
    if gradient:
        grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        for y in range(size):
            t = y / max(size - 1, 1)
            r = int(GREEN_LIGHT[0] + (GREEN[0] - GREEN_LIGHT[0]) * t)
            g = int(GREEN_LIGHT[1] + (GREEN[1] - GREEN_LIGHT[1]) * t)
            b = int(GREEN_LIGHT[2] + (GREEN[2] - GREEN_LIGHT[2]) * t)
            gd.line([(0, y), (size, y)], fill=(r, g, b, 255))
    else:
        grad = Image.new("RGBA", (size, size), GREEN)
    # 用圆角矩形 mask 裁剪
    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    img.paste(grad, (0, 0), mask)

    # 文字"拾"
    font = load_font(int(size * text_ratio))
    text = "拾"
    # 用 textbbox 居中
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    # 视觉微调：汉字略下压一点显得稳
    x = (size - tw) / 2 - bbox[0]
    y = (size - th) / 2 - bbox[1] + int(size * 0.02)
    # 绘制带轻微阴影增强立体感
    shadow_offset = max(2, int(size * 0.015))
    d.text((x + shadow_offset, y + shadow_offset), text, font=font, fill=(0, 0, 0, 40))
    d.text((x, y), text, font=font, fill=WHITE)

    return img

# ---- 输出 ----
sizes = {
    "icon-192.png": 192,
    "icon-512.png": 512,
    "icon-maskable-192.png": 192,
    "icon-maskable-512.png": 512,
    "favicon-32.png": 32,
    "apple-touch-icon-180.png": 180,
}

for name, size in sizes.items():
    radius = 0.22 if "maskable" not in name else 0.5  # maskable 用满圆
    text_ratio = 0.58 if "maskable" not in name else 0.50  # maskable 留安全区
    img = draw_icon(size, radius_ratio=radius, text_ratio=text_ratio)
    img.save(os.path.join(OUT, name), "PNG")
    print(f"  ✅ {name} ({size}x{size})")

print("\n完成！输出目录:", OUT)