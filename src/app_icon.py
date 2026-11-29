# -*- coding: utf-8 -*-
"""应用图标生成模块。

用 Pillow 绘制一个简洁矢量风图标：暖色圆角方形底 + 图片符号（山 + 太阳）
+ 箭头 + "ICO" 字样；先按 4 倍尺寸绘制再 LANCZOS 缩小，保证边缘平滑。
字体优先使用微软雅黑（msyh.ttc），其次 segoeui.ttf，都找不到时退化为纯图形。
"""

from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFont

#: 放大绘制倍数（抗锯齿）
SS = 4
#: 基准画布尺寸
BASE = 256

#: 字体候选路径（按优先级）
FONT_CANDIDATES: tuple[str, ...] = (
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\msyh.ttf",
)

#: ICO 内嵌尺寸
ICON_SIZES: list[int] = [16, 24, 32, 48, 64, 128, 256]

# 配色（暖色系，与界面主色 #B34700 呼应）
_GRADIENT_TOP = (199, 91, 23)      # 顶部暖橙
_GRADIENT_BOTTOM = (138, 50, 0)    # 底部深棕橙
_SUN_COLOR = (255, 213, 77)        # 太阳
_MOUNTAIN_COLOR = (255, 255, 255, 242)   # 主山（近白）
_MOUNTAIN_FAR_COLOR = (255, 227, 192, 235)  # 远山（暖肤色）


def _load_font(px: int) -> ImageFont.FreeTypeFont | None:
    """按优先级加载字体，失败返回 None。"""
    for path in FONT_CANDIDATES:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, px)
            except OSError:
                continue
    return None


def _draw_rounded_gradient(size: int) -> Image.Image:
    """绘制圆角方形 + 垂直渐变填充的底图（RGBA，圆角外透明）。"""
    w = h = size
    # 逐行插值生成垂直渐变
    gradient = Image.new("RGBA", (w, h))
    draw = ImageDraw.Draw(gradient)
    for y in range(h):
        t = y / max(1, h - 1)
        color = tuple(
            round(_GRADIENT_TOP[i] + (_GRADIENT_BOTTOM[i] - _GRADIENT_TOP[i]) * t)
            for i in range(3)
        )
        draw.line([(0, y), (w, y)], fill=(*color, 255))

    # 圆角蒙版
    mask = Image.new("L", (w, h), 0)
    mask_draw = ImageDraw.Draw(mask)
    radius = round(size * 0.215)
    mask_draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    gradient.putalpha(mask)
    return gradient


def _draw_symbols(draw: ImageDraw.ImageDraw, s: int) -> None:
    """在底图上绘制图片符号（太阳 + 山）与箭头。"""
    # 太阳（左上）
    sun_cx, sun_cy, sun_r = round(s * 0.34), round(s * 0.29), round(s * 0.105)
    draw.ellipse(
        [sun_cx - sun_r, sun_cy - sun_r, sun_cx + sun_r, sun_cy + sun_r],
        fill=_SUN_COLOR,
    )

    # 主山（左中大三角）
    draw.polygon(
        [
            (round(s * 0.16), round(s * 0.66)),
            (round(s * 0.45), round(s * 0.26)),
            (round(s * 0.73), round(s * 0.66)),
        ],
        fill=_MOUNTAIN_COLOR,
    )
    # 远山（右侧小三角）
    draw.polygon(
        [
            (round(s * 0.58), round(s * 0.66)),
            (round(s * 0.75), round(s * 0.40)),
            (round(s * 0.93), round(s * 0.66)),
        ],
        fill=_MOUNTAIN_FAR_COLOR,
    )

    # 箭头（右上，指向右侧，寓意「转成」）
    arrow_y = round(s * 0.185)
    x0, x1 = round(s * 0.545), round(s * 0.88)
    width = round(s * 0.045)
    draw.line([(x0, arrow_y), (x1, arrow_y)], fill=(255, 255, 255, 255), width=width)
    head = round(s * 0.075)
    draw.polygon(
        [
            (x1, arrow_y),
            (x1 - head, arrow_y - head),
            (x1 - head, arrow_y + head),
        ],
        fill=(255, 255, 255, 255),
    )


def _draw_text(draw: ImageDraw.ImageDraw, s: int, font: ImageFont.FreeTypeFont | None) -> None:
    """绘制 "ICO" 字样；无可用字体时跳过（退化为纯图形）。"""
    if font is None:
        return
    text = "ICO"
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    text_w, text_h = right - left, bottom - top
    # 居中放置在右下区域
    cx = round(s * 0.72)
    cy = round(s * 0.86)
    draw.text(
        (cx - text_w / 2 - left, cy - text_h / 2 - top),
        text,
        font=font,
        fill=(255, 255, 255, 255),
    )


def render_icon(base: int = BASE) -> Image.Image:
    """渲染指定基准尺寸的应用图标（RGBA）。"""
    s = base * SS
    canvas = _draw_rounded_gradient(s)
    draw = ImageDraw.Draw(canvas)
    _draw_symbols(draw, s)
    font_px = round(s * 0.19)
    font = _load_font(font_px)
    _draw_text(draw, s, font)
    if s != base:
        canvas = canvas.resize((base, base), Image.LANCZOS)
    return canvas


def generate_app_ico(out_path: str) -> str:
    """生成应用图标并保存为多尺寸 .ico 文件。

    Args:
        out_path: 输出 .ico 路径（父目录需已存在）。

    Returns:
        输出文件路径。
    """
    icon = render_icon(BASE)
    buffer_path = out_path
    icon.save(
        buffer_path,
        format="ICO",
        sizes=[(size, size) for size in ICON_SIZES],
    )
    return out_path


if __name__ == "__main__":  # 命令行用法：python app_icon.py <输出路径>
    import sys

    target = sys.argv[1] if len(sys.argv) > 1 else "app.ico"
    os.makedirs(os.path.dirname(os.path.abspath(target)), exist_ok=True)
    result = generate_app_ico(target)
    print(f"已生成应用图标：{result}")
