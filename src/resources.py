# -*- coding: utf-8 -*-
"""图片转 icon —— 共享常量与配置。

集中存放界面文案、可选尺寸、预设方案、适配方式、配色等常量，
便于统一修改，避免魔法值散落在各个模块中。
"""

APP_NAME = "图片转 icon"
APP_SUBTITLE = "把常见图片一键转成多尺寸 ICO 图标，可直接导入易语言使用"
APP_VERSION = "1.1.0"

# ---------------------------------------------------------------------------
# 界面配色（暖色主色调，温暖、干净、不刺眼）
# ---------------------------------------------------------------------------
PRIMARY_COLOR = "#B34700"          # 主色：暖棕橙，用于大按钮、强调
PRIMARY_HOVER_COLOR = "#C25E1E"    # 主色悬停
PRIMARY_PRESSED_COLOR = "#933800"  # 主色按下
WARNING_COLOR = "#C2410C"          # 提示（放大警告）文字色
CARD_BG_COLOR = "#FFFFFF"          # 卡片背景
PAGE_BG_COLOR = "#F7F4F0"          # 页面背景（暖灰）
CARD_BORDER_COLOR = "#EDE6DD"      # 卡片描边
TEXT_COLOR = "#2B2B2B"             # 正文
MUTED_TEXT_COLOR = "#8A8378"       # 次要文字

# ---------------------------------------------------------------------------
# 尺寸与预设
# ---------------------------------------------------------------------------
#: 全部可选尺寸（px）
ALL_SIZES: list[int] = [16, 24, 32, 48, 64, 128, 256]

#: 默认勾选尺寸
DEFAULT_SIZES: list[int] = [16, 32, 48]

#: 预设方案：名称 -> 尺寸列表
SIZE_PRESETS: dict[str, list[int]] = {
    "易语言窗口图标": [16, 32, 48],
    "易语言小图标": [16, 24, 32],
    "全部尺寸": [16, 24, 32, 48, 64, 128, 256],
}

#: 每个尺寸的用途提示（展示在结果预览下方）
SIZE_HINTS: dict[int, str] = {
    16: "易语言小图标 / 任务栏",
    24: "易语言小图标 / 工具栏",
    32: "易语言窗口图标",
    48: "易语言窗口图标 / 桌面",
    64: "高清桌面图标",
    128: "高清桌面图标",
    256: "高清大图标",
}

# ---------------------------------------------------------------------------
# 适配方式（源图 -> 目标方形尺寸）
# ---------------------------------------------------------------------------
FIT_CONTAIN = "contain"   # 保持比例 + 透明/背景填充
FIT_STRETCH = "stretch"   # 拉伸填满
FIT_COVER = "cover"       # 裁剪居中

FIT_MODES: list[tuple[str, str]] = [
    (FIT_CONTAIN, "保持比例 + 透明填充"),
    (FIT_STRETCH, "拉伸填满"),
    (FIT_COVER, "裁剪居中"),
]

# ---------------------------------------------------------------------------
# 背景色（仅源图无透明通道时可选）
# ---------------------------------------------------------------------------
BG_WHITE = "white"
BG_BLACK = "black"
BG_TRANSPARENT = "transparent"

BG_CHOICES: list[tuple[str, str]] = [
    (BG_WHITE, "白色"),
    (BG_BLACK, "黑色"),
    (BG_TRANSPARENT, "透明"),
]

DEFAULT_BG_COLOR = BG_WHITE

# ---------------------------------------------------------------------------
# 导出方式
# ---------------------------------------------------------------------------
EXPORT_MERGED_ICO = "merged_ico"       # a. 多尺寸合并 .ico
EXPORT_PER_SIZE_ICO = "per_size_ico"   # b. 每尺寸单独 .ico
EXPORT_PER_SIZE_PNG = "per_size_png"   # c. 每尺寸 .png

EXPORT_MODES: list[tuple[str, str]] = [
    (EXPORT_MERGED_ICO, "多尺寸合并成一个 .ico（标准图标组，推荐）"),
    (EXPORT_PER_SIZE_ICO, "每个尺寸单独一个 .ico"),
    (EXPORT_PER_SIZE_PNG, "每个尺寸单独一个 .png"),
]

DEFAULT_EXPORT_MODE = EXPORT_MERGED_ICO

# ---------------------------------------------------------------------------
# 文件与目录
# ---------------------------------------------------------------------------
#: 输出子文件夹名称（位于源图片所在目录）
OUTPUT_SUBDIR_NAME = "图标输出"

#: 支持的图片扩展名（拖放 / 文件对话框过滤）
SUPPORTED_EXTENSIONS: tuple[str, ...] = (
    ".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tif", ".tiff",
)

#: 文件对话框用的过滤器串
FILE_DIALOG_FILTER = (
    "图片文件 (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff);;所有文件 (*.*)"
)

#: 非图片文件的中文提示
UNSUPPORTED_FILE_MESSAGE = (
    "这个文件不是受支持的图片格式。\n"
    "请选择 PNG / JPG / JPEG / BMP / GIF / WebP / TIFF 格式的图片。"
)

#: 小图放大警告（目标尺寸 > 源图尺寸 x 该倍数时提示，不阻断转换）
UPSCALE_WARNING_FACTOR = 2
UPSCALE_WARNING_MESSAGE = "这张原图较小，放大了可能模糊"
