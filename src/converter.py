# -*- coding: utf-8 -*-
"""图片转 ICO 核心转换模块。

职责：
- 读取并校验源图片（支持 PNG/JPG/JPEG/BMP/GIF/WebP/TIFF，GIF 取第一帧）；
- 按适配方式生成各尺寸的 RGBA 帧（LANCZOS 高质量重采样）；
- 组装标准 ICO 文件（256x256 自动 PNG 压缩，全部 32bpp 带 Alpha）；
- 按导出方式输出到指定目录。

本模块不依赖任何 GUI 框架，可在界面线程之外的工作线程中安全调用。
"""

from __future__ import annotations

import io
import os
import struct
from dataclasses import dataclass, field
from typing import Callable

from PIL import Image

from resources import (
    BG_BLACK,
    BG_TRANSPARENT,
    BG_WHITE,
    EXPORT_MERGED_ICO,
    EXPORT_PER_SIZE_ICO,
    EXPORT_PER_SIZE_PNG,
    FIT_CONTAIN,
    FIT_COVER,
    FIT_STRETCH,
    UPSCALE_WARNING_FACTOR,
    UPSCALE_WARNING_MESSAGE,
)

#: 进度回调签名：接收中文进度文本
ProgressCallback = Callable[[str], None]

#: ICO 目录项固定字节数（ICONDIRENTRY）
_ICO_DIR_ENTRY_SIZE = 16
#: ICO 文件头字节数（ICONDIR）
_ICO_HEADER_SIZE = 6

#: 背景色 -> RGBA 元组
_BG_RGBA_MAP: dict[str, tuple[int, int, int, int]] = {
    BG_WHITE: (255, 255, 255, 255),
    BG_BLACK: (0, 0, 0, 255),
    BG_TRANSPARENT: (0, 0, 0, 0),
}


@dataclass
class ImageInfo:
    """源图片的基本信息。"""

    path: str
    width: int
    height: int
    format: str
    size_bytes: int
    has_alpha: bool

    @property
    def size_text(self) -> str:
        """形如「800 x 400」的尺寸文本。"""
        return f"{self.width} x {self.height}"

    @property
    def format_text(self) -> str:
        """格式描述，带透明通道说明。"""
        alpha_text = "有透明通道" if self.has_alpha else "无透明通道"
        return f"{self.format}（{alpha_text}）"

    @property
    def size_bytes_text(self) -> str:
        """人类可读的文件大小。"""
        return format_file_size(self.size_bytes)


@dataclass
class Frame:
    """单个尺寸的转换结果帧（RGBA 方形图）。"""

    size: int
    image: Image.Image


@dataclass
class ConversionRequest:
    """一次转换的全部参数。"""

    source_path: str
    sizes: list[int]
    fit_mode: str = FIT_CONTAIN
    bg_color: str = BG_WHITE
    export_mode: str = EXPORT_MERGED_ICO
    output_dir: str = ""
    base_name: str = ""


@dataclass
class ConversionResult:
    """一次转换的产出。"""

    output_dir: str
    files: list[str] = field(default_factory=list)
    frames: list[Frame] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    merged_ico_path: str | None = None

    @property
    def size_list_text(self) -> str:
        """形如「16 / 32 / 48」的尺寸列表文本。"""
        return " / ".join(str(frame.size) for frame in self.frames)


def format_file_size(size_bytes: int) -> str:
    """把字节数格式化为中文可读的文件大小。

    Args:
        size_bytes: 文件字节数。

    Returns:
        形如「12.3 KB」「1.5 MB」的文本。
    """
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.1f} MB"


class ConversionError(Exception):
    """转换过程中的可预期错误（携带中文提示信息）。"""


class ImageConverter:
    """图片 -> ICO 转换器。"""

    # ------------------------------------------------------------------
    # 读取
    # ------------------------------------------------------------------
    @staticmethod
    def load_image_info(path: str) -> ImageInfo:
        """读取源图片并返回基本信息（不保留图片对象）。

        Args:
            path: 源图片路径。

        Returns:
            ImageInfo 实例。

        Raises:
            ConversionError: 文件不存在、格式不受支持或图片损坏时抛出，
                消息为中文提示。
        """
        if not os.path.isfile(path):
            raise ConversionError(f"找不到文件：{path}")

        ext = os.path.splitext(path)[1].lower()
        from resources import SUPPORTED_EXTENSIONS

        if ext not in SUPPORTED_EXTENSIONS:
            raise ConversionError(
                f"不支持的格式「{ext or '无扩展名'}」。\n"
                "请选择 PNG / JPG / JPEG / BMP / GIF / WebP / TIFF 格式的图片。"
            )

        try:
            with Image.open(path) as img:
                # GIF 等动图取第一帧
                if getattr(img, "is_animated", False):
                    img.seek(0)
                fmt = (img.format or ext.lstrip(".")).upper()
                has_alpha = ImageConverter._detect_alpha(img)
                width, height = img.size
        except ConversionError:
            raise
        except Exception as exc:  # noqa: BLE001 - 统一转为中文错误
            raise ConversionError(f"图片读取失败，文件可能已损坏：{exc}") from exc

        try:
            size_bytes = os.path.getsize(path)
        except OSError:
            size_bytes = 0

        return ImageInfo(
            path=path,
            width=width,
            height=height,
            format=fmt,
            size_bytes=size_bytes,
            has_alpha=has_alpha,
        )

    @staticmethod
    def _detect_alpha(img: Image.Image) -> bool:
        """判断图片是否带有有效透明通道。"""
        if img.mode in ("RGBA", "LA", "PA"):
            return True
        if img.mode == "P":
            # 调色板模式：检查是否包含透明信息
            return "transparency" in img.info
        return False

    # ------------------------------------------------------------------
    # 帧生成
    # ------------------------------------------------------------------
    @staticmethod
    def build_frames(
        source_path: str,
        sizes: list[int],
        fit_mode: str = FIT_CONTAIN,
        bg_color: str = BG_WHITE,
    ) -> list[Frame]:
        """按适配方式生成各尺寸的 RGBA 帧。

        Args:
            source_path: 源图片路径。
            sizes: 目标尺寸列表（正方形边长，px）。
            fit_mode: 适配方式，见 resources.FIT_MODES。
            bg_color: 背景色，仅对无透明通道的源图生效。

        Returns:
            按尺寸从小到大排序的 Frame 列表。

        Raises:
            ConversionError: 图片读取失败时抛出。
        """
        try:
            with Image.open(source_path) as opened:
                if getattr(opened, "is_animated", False):
                    opened.seek(0)
                # 源图自带透明通道时，contain 填充一律用透明（无视背景色设置）
                has_alpha = ImageConverter._detect_alpha(opened)
                src = opened.convert("RGBA")
        except Exception as exc:  # noqa: BLE001
            raise ConversionError(f"图片读取失败，文件可能已损坏：{exc}") from exc

        pad_color: tuple[int, int, int, int] = (
            (0, 0, 0, 0) if has_alpha else _BG_RGBA_MAP.get(bg_color, (255, 255, 255, 255))
        )
        frames: list[Frame] = []
        for size in sorted(set(sizes)):
            frames.append(
                Frame(
                    size=size,
                    image=ImageConverter._adapt(src, size, fit_mode, pad_color),
                )
            )
        return frames

    @staticmethod
    def _adapt(
        src: Image.Image,
        size: int,
        fit_mode: str,
        pad_color: tuple[int, int, int, int],
    ) -> Image.Image:
        """把源图适配到指定正方形尺寸。"""
        if fit_mode == FIT_STRETCH:
            return src.resize((size, size), Image.LANCZOS)

        if fit_mode == FIT_COVER:
            return ImageConverter._cover_crop(src, size)

        # 默认：保持比例 + 填充
        return ImageConverter._contain_pad(src, size, pad_color)

    @staticmethod
    def _contain_pad(
        src: Image.Image,
        size: int,
        pad_color: tuple[int, int, int, int],
    ) -> Image.Image:
        """保持比例缩放，居中放置，边缘用指定颜色（或透明）填充。"""
        src_w, src_h = src.size
        scale = min(size / src_w, size / src_h)
        new_w = max(1, round(src_w * scale))
        new_h = max(1, round(src_h * scale))
        resized = src.resize((new_w, new_h), Image.LANCZOS)

        canvas = Image.new("RGBA", (size, size), pad_color)
        canvas.paste(resized, ((size - new_w) // 2, (size - new_h) // 2), resized)
        return canvas

    @staticmethod
    def _cover_crop(src: Image.Image, size: int) -> Image.Image:
        """保持比例缩放至填满目标尺寸，居中裁剪，不引入背景色。"""
        src_w, src_h = src.size
        scale = max(size / src_w, size / src_h)
        new_w = max(1, round(src_w * scale))
        new_h = max(1, round(src_h * scale))
        resized = src.resize((new_w, new_h), Image.LANCZOS)
        left = (new_w - size) // 2
        top = (new_h - size) // 2
        return resized.crop((left, top, left + size, top + size))

    # ------------------------------------------------------------------
    # ICO 组装
    # ------------------------------------------------------------------
    @staticmethod
    def assemble_ico(frames: list[Frame], path: str) -> None:
        """把多个尺寸帧组装成一个标准 ICO 文件。

        每个尺寸先用 Pillow 单独编码为 ICO 条目（256x256 自动使用 PNG 压缩，
        其余为 32bpp BMP 带 Alpha），再手工拼接 ICO 目录与数据，
        保证一个文件内包含全部选中尺寸。

        Args:
            frames: 帧列表（每个帧尺寸即 ICO 条目尺寸）。
            path: 输出 .ico 文件路径。
        """
        blobs: list[bytes] = []
        for frame in frames:
            buffer = io.BytesIO()
            frame.image.save(buffer, format="ICO", sizes=[(frame.size, frame.size)])
            data = buffer.getvalue()
            # 单条目 ICO：6 字节文件头 + 16 字节目录项 + 图像数据
            blobs.append(data[_ICO_HEADER_SIZE + _ICO_DIR_ENTRY_SIZE:])

        with open(path, "wb") as fp:
            fp.write(struct.pack("<HHH", 0, 1, len(blobs)))
            offset = _ICO_HEADER_SIZE + _ICO_DIR_ENTRY_SIZE * len(blobs)
            for frame, blob in zip(frames, blobs):
                width_byte = 0 if frame.size >= 256 else frame.size
                height_byte = 0 if frame.size >= 256 else frame.size
                fp.write(
                    struct.pack(
                        "<BBBBHHII",
                        width_byte,
                        height_byte,
                        0,   # 颜色数（0 表示 >= 256 色）
                        0,   # 保留
                        1,   # 位平面数
                        32,  # 每像素位数（32bpp 带 Alpha）
                        len(blob),
                        offset,
                    )
                )
                offset += len(blob)
            for blob in blobs:
                fp.write(blob)

    # ------------------------------------------------------------------
    # 导出
    # ------------------------------------------------------------------
    @staticmethod
    def export_frames(
        frames: list[Frame],
        output_dir: str,
        base_name: str,
        export_mode: str,
    ) -> tuple[list[str], str | None]:
        """按导出方式把帧写入磁盘。

        Args:
            frames: 帧列表。
            output_dir: 输出目录（调用方确保已存在且可写）。
            base_name: 输出文件主名（一般为原图主名）。
            export_mode: 导出方式，见 resources.EXPORT_MODES。

        Returns:
            (生成的文件路径列表, 合并 ICO 路径或 None)。

        Raises:
            ConversionError: 写出失败时抛出中文错误。
        """
        files: list[str] = []
        merged_ico: str | None = None
        try:
            if export_mode == EXPORT_MERGED_ICO:
                ico_path = os.path.join(output_dir, f"{base_name}.ico")
                ImageConverter.assemble_ico(frames, ico_path)
                files.append(ico_path)
                merged_ico = ico_path
            elif export_mode == EXPORT_PER_SIZE_ICO:
                for frame in frames:
                    ico_path = os.path.join(
                        output_dir, f"{base_name}_{frame.size}x{frame.size}.ico"
                    )
                    ImageConverter.assemble_ico([frame], ico_path)
                    files.append(ico_path)
            elif export_mode == EXPORT_PER_SIZE_PNG:
                for frame in frames:
                    png_path = os.path.join(
                        output_dir, f"{base_name}_{frame.size}x{frame.size}.png"
                    )
                    frame.image.save(png_path, format="PNG")
                    files.append(png_path)
            else:  # pragma: no cover - 防御未知取值
                raise ConversionError(f"未知的导出方式：{export_mode}")
        except ConversionError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise ConversionError(f"文件保存失败：{exc}") from exc
        return files, merged_ico

    # ------------------------------------------------------------------
    # 完整流程
    # ------------------------------------------------------------------
    @staticmethod
    def convert(
        request: ConversionRequest,
        progress: ProgressCallback | None = None,
    ) -> ConversionResult:
        """执行完整转换流程：读图 -> 生成帧 -> 导出。

        Args:
            request: 转换请求参数。
            progress: 可选进度回调，接收中文进度文本。

        Returns:
            ConversionResult，包含输出目录、文件列表、帧与警告信息。

        Raises:
            ConversionError: 参数缺失或转换失败时抛出中文错误。
        """
        if not request.sizes:
            raise ConversionError("请至少勾选一个图标尺寸。")

        info = ImageConverter.load_image_info(request.source_path)

        # 小图放大警告：任一目标尺寸 > 源图最大边 x 倍数
        src_max = max(info.width, info.height)
        upscaled = [s for s in request.sizes if s > src_max * UPSCALE_WARNING_FACTOR]
        warnings: list[str] = []
        if upscaled:
            warnings.append(UPSCALE_WARNING_MESSAGE)

        if progress:
            progress(f"正在读取「{os.path.basename(request.source_path)}」…")
        frames = ImageConverter.build_frames(
            request.source_path,
            request.sizes,
            request.fit_mode,
            request.bg_color,
        )

        if progress:
            progress("正在写入文件…")
        files, merged_ico = ImageConverter.export_frames(
            frames, request.output_dir, request.base_name, request.export_mode
        )

        if progress:
            progress("转换完成。")
        return ConversionResult(
            output_dir=request.output_dir,
            files=files,
            frames=frames,
            warnings=warnings,
            merged_ico_path=merged_ico,
        )
