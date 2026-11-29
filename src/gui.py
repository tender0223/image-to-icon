# -*- coding: utf-8 -*-
"""图片转 icon —— 主界面模块（PySide6）。

现代浅色主题：暖色主调 #B34700、圆角卡片、充足留白，全中文文案。
界面分区：标题 / 选择图片（含拖放）/ 原图信息 / 尺寸选择 / 适配方式 / 导出方式 /
开始转换 / 结果预览 / 底部状态栏。
"""

from __future__ import annotations

import ctypes
import os
import sys

from PIL import Image
from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import (
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QFont,
    QImage,
    QKeySequence,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from converter import ConversionError, ConversionRequest, ConversionResult, ImageConverter
from resources import (
    ALL_SIZES,
    APP_NAME,
    APP_SUBTITLE,
    APP_VERSION,
    BG_CHOICES,
    CARD_BG_COLOR,
    CARD_BORDER_COLOR,
    DEFAULT_BG_COLOR,
    DEFAULT_EXPORT_MODE,
    DEFAULT_SIZES,
    EXPORT_MERGED_ICO,
    EXPORT_MODES,
    EXPORT_PER_SIZE_ICO,
    EXPORT_PER_SIZE_PNG,
    FILE_DIALOG_FILTER,
    FIT_CONTAIN,
    FIT_COVER,
    FIT_MODES,
    FIT_STRETCH,
    MUTED_TEXT_COLOR,
    OUTPUT_SUBDIR_NAME,
    PRIMARY_COLOR,
    PRIMARY_HOVER_COLOR,
    PRIMARY_PRESSED_COLOR,
    SIZE_HINTS,
    SIZE_PRESETS,
    SUPPORTED_EXTENSIONS,
    UNSUPPORTED_FILE_MESSAGE,
    UPSCALE_WARNING_FACTOR,
    UPSCALE_WARNING_MESSAGE,
    WARNING_COLOR,
)

#: 结果预览格子边长（px）
PREVIEW_BOX = 128
#: 结果区每行格子数
PREVIEW_COLUMNS = 4
#: 原图缩略图展示区域
THUMB_BOX = QSize(216, 148)

# ---------------------------------------------------------------------------
# 管理员权限下的拖放放行（Windows UIPI）
# ---------------------------------------------------------------------------
#: 拖放相关窗口消息：WM_DROPFILES / WM_COPYDATA / WM_COPYGLOBALDATA
_WM_DROPFILES = 0x0233
_WM_COPYDATA = 0x004A
_WM_COPYGLOBALDATA = 0x0049  # OLE 拖放传输数据时使用的（未公开）消息
_MSGFLT_ALLOW = 1


def allow_cross_privilege_drop(hwnd: int) -> bool:
    """放行发往该窗口的拖放消息，使管理员权限运行时也能接受拖放。

    Windows 的 UIPI 会静默拦截低完整性进程（资源管理器）发往高完整性
    进程（以管理员身份运行的窗口）的拖放消息，表现为拖图进窗口毫无反应。
    通过 ChangeWindowMessageFilterEx 显式放行相关消息即可恢复
    （与 Everything / Notepad3 等软件的做法一致）。

    Returns:
        是否设置成功；系统不支持或调用失败时返回 False，不影响其他功能。
    """
    if sys.platform != "win32":
        return False
    try:
        change_filter = ctypes.windll.user32.ChangeWindowMessageFilterEx
    except AttributeError:
        return False
    ok = True
    for message in (_WM_DROPFILES, _WM_COPYDATA, _WM_COPYGLOBALDATA):
        ok = bool(change_filter(hwnd, message, _MSGFLT_ALLOW, None)) and ok
    return ok


def _is_elevated() -> bool:
    """当前进程是否以管理员（提升）权限运行。"""
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001 - 探测失败按普通权限处理
        return False


def pil_image_to_qimage(img: Image.Image) -> QImage:
    """把 Pillow RGBA 图像转换为 QImage（复制数据，脱离原缓冲区）。"""
    rgba = img.convert("RGBA")
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, rgba.width, rgba.height, QImage.Format.Format_RGBA8888)
    return qimg.copy()


def build_stylesheet() -> str:
    """生成全局 QSS 样式表（暖色现代浅色主题）。"""
    return f"""
    QWidget {{
        font-family: "Microsoft YaHei UI", "微软雅黑", "Segoe UI", sans-serif;
        font-size: 10pt;
        color: #2B2B2B;
        background-color: #F7F4F0;
    }}
    QFrame#card {{
        background-color: {CARD_BG_COLOR};
        border: 1px solid {CARD_BORDER_COLOR};
        border-radius: 14px;
    }}
    QLabel#title {{
        font-size: 20pt;
        font-weight: bold;
        color: #1F1B16;
    }}
    QLabel#subtitle {{
        font-size: 10pt;
        color: {MUTED_TEXT_COLOR};
    }}
    QLabel#cardTitle {{
        font-size: 11pt;
        font-weight: bold;
        color: #3D372F;
    }}
    QLabel#hint {{
        color: {MUTED_TEXT_COLOR};
        font-size: 9pt;
    }}
    QLabel#warning {{
        color: {WARNING_COLOR};
        font-size: 9pt;
    }}
    QLabel#thumb {{
        background-color: #FBF9F6;
        border: 1px dashed #DCD3C6;
        border-radius: 10px;
    }}
    QPushButton#primary {{
        background-color: {PRIMARY_COLOR};
        color: #FFFFFF;
        border-radius: 10px;
        padding: 9px 20px;
        font-weight: bold;
        font-size: 10pt;
    }}
    QPushButton#primary:hover {{
        background-color: {PRIMARY_HOVER_COLOR};
    }}
    QPushButton#primary:pressed {{
        background-color: {PRIMARY_PRESSED_COLOR};
    }}
    QPushButton#primary:disabled {{
        background-color: #D9CFC2;
        color: #FFFFFF;
    }}
    QPushButton#convert {{
        background-color: {PRIMARY_COLOR};
        color: #FFFFFF;
        border-radius: 14px;
        padding: 15px;
        font-size: 13pt;
        font-weight: bold;
    }}
    QPushButton#convert:hover {{
        background-color: {PRIMARY_HOVER_COLOR};
    }}
    QPushButton#convert:pressed {{
        background-color: {PRIMARY_PRESSED_COLOR};
    }}
    QPushButton#convert:disabled {{
        background-color: #D9CFC2;
    }}
    QPushButton#ghost {{
        background-color: #FFFFFF;
        color: #6B4A2A;
        border: 1px solid #E3D9CB;
        border-radius: 8px;
        padding: 6px 14px;
        font-size: 9pt;
    }}
    QPushButton#ghost:hover {{
        background-color: #FBF3EA;
        border-color: {PRIMARY_COLOR};
        color: {PRIMARY_COLOR};
    }}
    QCheckBox, QRadioButton {{
        font-size: 10pt;
        padding: 3px;
    }}
    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 5px;
        border: 1px solid #C9BBA8;
        background: #FFFFFF;
    }}
    QCheckBox::indicator:checked {{
        background: {PRIMARY_COLOR};
        border-color: {PRIMARY_COLOR};
    }}
    QRadioButton::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 9px;
        border: 1px solid #C9BBA8;
        background: #FFFFFF;
    }}
    QRadioButton::indicator:checked {{
        background: {PRIMARY_COLOR};
        border-color: {PRIMARY_COLOR};
    }}
    QFrame#previewCell {{
        background-color: #FBF9F6;
        border: 1px solid #EFE8DD;
        border-radius: 10px;
    }}
    QLabel#statusBar {{
        background-color: #FFFFFF;
        border-top: 1px solid #EDE6DD;
        color: #5C554B;
        font-size: 9pt;
        padding: 6px 12px;
    }}
    """


class ConverterWorker(QThread):
    """后台执行转换的工作线程，避免界面卡顿。"""

    progress = Signal(str)
    finished = Signal(object)  # ConversionResult
    failed = Signal(str)

    def __init__(self, request: ConversionRequest, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._request: ConversionRequest = request

    def run(self) -> None:  # noqa: D102 - 线程入口
        try:
            result = ImageConverter.convert(
                self._request, progress=self.progress.emit
            )
        except ConversionError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # noqa: BLE001 - 兜底转为中文提示
            self.failed.emit(f"转换失败：{exc}")
        else:
            self.finished.emit(result)


class MainWindow(QWidget):
    """主窗口：图片导入、参数选择、转换与结果展示。"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.setMinimumSize(760, 700)
        self.setAcceptDrops(True)
        self.setStyleSheet(build_stylesheet())

        self._source_info = None  # ImageInfo | None
        self._worker: ConverterWorker | None = None

        self._build_ui()
        self._connect_signals()
        self._refresh_source_state()

        # 以管理员身份运行时放行拖放消息（否则资源管理器拖图进窗口无反应）
        if not allow_cross_privilege_drop(int(self.winId())) and _is_elevated():
            self.status_label.setText(
                "当前以管理员身份运行，若无法拖入图片，请点右上角「选择图片」选择文件。"
            )

    # ------------------------------------------------------------------
    # 界面构建
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 0)
        root.setSpacing(14)

        root.addLayout(self._build_header())

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(14)

        layout.addWidget(self._build_source_card())
        layout.addWidget(self._build_size_card())
        layout.addWidget(self._build_fit_card())
        layout.addWidget(self._build_export_card())
        layout.addWidget(self._build_convert_button())
        layout.addWidget(self._build_result_card())
        layout.addStretch(1)

        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        self.status_label = QLabel("请先选择一张图片，或直接把图片拖进窗口。")
        self.status_label.setObjectName("statusBar")
        root.addWidget(self.status_label)

    def _build_header(self) -> QHBoxLayout:
        layout = QHBoxLayout()
        text_col = QVBoxLayout()
        title = QLabel(APP_NAME)
        title.setObjectName("title")
        subtitle = QLabel(APP_SUBTITLE)
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        text_col.addWidget(title)
        text_col.addWidget(subtitle)
        layout.addLayout(text_col, 1)

        self.import_button = QPushButton("选择图片")
        self.import_button.setObjectName("primary")
        self.import_button.setMinimumHeight(40)
        layout.addWidget(self.import_button, 0, Qt.AlignTop)
        return layout

    def _build_source_card(self) -> QFrame:
        card, content = self._make_card("原图")
        layout = QHBoxLayout(content)
        layout.setSpacing(16)

        self.thumb_label = QLabel("把图片拖到这里\n或点右上角「选择图片」")
        self.thumb_label.setObjectName("thumb")
        self.thumb_label.setFixedSize(THUMB_BOX)
        self.thumb_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.thumb_label, 0, Qt.AlignTop)

        info_col = QVBoxLayout()
        info_col.setSpacing(6)
        self.info_name_label = QLabel("文件名：—")
        self.info_path_label = QLabel("路径：—")
        self.info_path_label.setWordWrap(True)
        self.info_size_label = QLabel("原尺寸：—")
        self.info_format_label = QLabel("格式：—")
        self.info_file_label = QLabel("文件大小：—")
        for label in (
            self.info_name_label,
            self.info_path_label,
            self.info_size_label,
            self.info_format_label,
            self.info_file_label,
        ):
            label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            info_col.addWidget(label)
        info_col.addStretch(1)
        layout.addLayout(info_col, 1)
        return card

    def _build_size_card(self) -> QFrame:
        card, content = self._make_card("图标尺寸（可多选）")
        layout = QVBoxLayout(content)
        layout.setSpacing(10)

        self.size_checkboxes: dict[int, QCheckBox] = {}
        row = QHBoxLayout()
        row.setSpacing(14)
        for size in ALL_SIZES:
            checkbox = QCheckBox(f"{size} px")
            checkbox.setChecked(size in DEFAULT_SIZES)
            self.size_checkboxes[size] = checkbox
            row.addWidget(checkbox)
        row.addStretch(1)
        layout.addLayout(row)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(8)
        hint = QLabel("快速预设：")
        hint.setObjectName("hint")
        preset_row.addWidget(hint)
        for name, sizes in SIZE_PRESETS.items():
            button = QPushButton(name)
            button.setObjectName("ghost")
            button.clicked.connect(
                lambda _checked=False, sizes=sizes: self._apply_size_preset(sizes)
            )
            preset_row.addWidget(button)
        preset_row.addStretch(1)
        layout.addLayout(preset_row)

        self.upscale_warning_label = QLabel(UPSCALE_WARNING_MESSAGE)
        self.upscale_warning_label.setObjectName("warning")
        self.upscale_warning_label.hide()
        layout.addWidget(self.upscale_warning_label)
        return card

    def _build_fit_card(self) -> QFrame:
        card, content = self._make_card("适配方式")
        layout = QVBoxLayout(content)
        layout.setSpacing(10)

        fit_hint = QLabel("把原图变成正方形图标的方式：")
        fit_hint.setObjectName("hint")
        layout.addWidget(fit_hint)

        fit_tooltips = {
            FIT_CONTAIN: "保持比例缩放，空白处按背景色或透明填充",
            FIT_STRETCH: "直接拉伸到目标尺寸，可能变形",
            FIT_COVER: "保持比例缩放并居中裁剪，无填充",
        }
        self.fit_group = QButtonGroup(self)
        fit_row = QHBoxLayout()
        fit_row.setSpacing(18)
        for index, (mode, text) in enumerate(FIT_MODES):
            radio = QRadioButton(text)
            if index == 0:
                radio.setChecked(True)
            radio.setToolTip(fit_tooltips.get(mode, ""))
            self.fit_group.addButton(radio, index)
            fit_row.addWidget(radio)
        fit_row.addStretch(1)
        layout.addLayout(fit_row)

        bg_row = QHBoxLayout()
        bg_row.setSpacing(18)
        bg_title = QLabel("背景色：")
        bg_title.setObjectName("hint")
        bg_row.addWidget(bg_title)
        self.bg_group = QButtonGroup(self)
        for index, (color, text) in enumerate(BG_CHOICES):
            radio = QRadioButton(text)
            if color == DEFAULT_BG_COLOR:
                radio.setChecked(True)
            self.bg_group.addButton(radio, index)
            bg_row.addWidget(radio)
        self.bg_alpha_hint = QLabel("源图自带透明通道，无需选择背景色")
        self.bg_alpha_hint.setObjectName("hint")
        self.bg_alpha_hint.hide()
        bg_row.addWidget(self.bg_alpha_hint)
        bg_row.addStretch(1)
        layout.addLayout(bg_row)
        return card

    def _build_export_card(self) -> QFrame:
        card, content = self._make_card("导出方式")
        layout = QVBoxLayout(content)
        layout.setSpacing(6)

        export_hint = QLabel("转换完成后文件保存到「图标输出」文件夹的方式：")
        export_hint.setObjectName("hint")
        layout.addWidget(export_hint)

        export_tooltips = {
            EXPORT_MERGED_ICO: "一个 .ico 文件包含所有尺寸，Windows / 易语言最常用，推荐",
            EXPORT_PER_SIZE_ICO: "每个尺寸单独生成一个 .ico 文件",
            EXPORT_PER_SIZE_PNG: "每个尺寸单独生成一个透明 PNG 图片",
        }
        self.export_group = QButtonGroup(self)
        for index, (mode, text) in enumerate(EXPORT_MODES):
            radio = QRadioButton(text)
            if mode == DEFAULT_EXPORT_MODE:
                radio.setChecked(True)
            radio.setToolTip(export_tooltips.get(mode, ""))
            self.export_group.addButton(radio, index)
            layout.addWidget(radio)
        return card

    def _build_convert_button(self) -> QPushButton:
        self.convert_button = QPushButton("开始转换")
        self.convert_button.setObjectName("convert")
        self.convert_button.setMinimumHeight(56)
        self.convert_button.setShortcut(QKeySequence("Ctrl+Return"))
        self.convert_button.setToolTip("快捷键：Ctrl + 回车")
        return self.convert_button

    def _build_result_card(self) -> QFrame:
        card, content = self._make_card("转换结果")
        self.results_layout = QGridLayout(content)
        self.results_layout.setSpacing(10)
        self.result_placeholder = QLabel("转换完成后，这里会显示每个尺寸的预览。")
        self.result_placeholder.setObjectName("hint")
        self.result_placeholder.setAlignment(Qt.AlignCenter)
        self.results_layout.addWidget(self.result_placeholder, 0, 0)
        return card

    def _make_card(self, title: str) -> tuple[QFrame, QWidget]:
        """创建一张带标题的圆角卡片，返回 (card, 内容容器)。

        内容容器是一个独立的 QWidget，调用方可以在上面设置自己的布局。
        这样避免在已有布局的卡片上重复 setLayout 导致内容无法显示。
        """
        card = QFrame()
        card.setObjectName("card")
        outer = QVBoxLayout(card)
        outer.setContentsMargins(16, 14, 16, 16)
        outer.setSpacing(4)
        card_title = QLabel(title)
        card_title.setObjectName("cardTitle")
        outer.addWidget(card_title)

        content = QWidget()
        outer.addWidget(content)
        return card, content

    def _connect_signals(self) -> None:
        self.import_button.clicked.connect(self._on_choose_image)
        self.convert_button.clicked.connect(self._on_convert)
        for checkbox in self.size_checkboxes.values():
            checkbox.stateChanged.connect(self._update_upscale_warning)

    # ------------------------------------------------------------------
    # 图片导入
    # ------------------------------------------------------------------
    def _on_choose_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "选择图片", "", FILE_DIALOG_FILTER)
        if path:
            self.load_image_path(path)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802 - Qt 命名
        """允许拖入受支持的图片文件。"""
        if event.mimeData().hasUrls() and self._first_supported_drop(
            event.mimeData().urls()
        ):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802 - Qt 命名
        """处理拖放：载入第一张受支持的图片。"""
        path = self._first_supported_drop(event.mimeData().urls())
        if path:
            event.acceptProposedAction()
            self.load_image_path(path)
        else:
            event.ignore()
            self.status_label.setText(UNSUPPORTED_FILE_MESSAGE)

    @staticmethod
    def _first_supported_drop(urls) -> str | None:
        """从拖入的 URL 列表中找出第一个受支持的本地图片路径。"""
        for url in urls:
            if not url.isLocalFile():
                continue
            path = url.toLocalFile()
            if os.path.splitext(path)[1].lower() in SUPPORTED_EXTENSIONS:
                return path
        return None

    def load_image_path(self, path: str) -> None:
        """载入源图片并刷新界面。"""
        try:
            info = ImageConverter.load_image_info(path)
        except ConversionError as exc:
            self._clear_source()
            self.status_label.setText(str(exc))
            return

        self._source_info = info
        self._refresh_source_state()
        self._clear_results()
        self.status_label.setText(
            f"已加载图片：{os.path.basename(path)}，请勾选尺寸后点击「开始转换」。"
        )

    def _clear_source(self) -> None:
        self._source_info = None
        self._refresh_source_state()

    def _refresh_source_state(self) -> None:
        """根据当前源图状态刷新原图卡片、背景色可用性与警告。"""
        info = self._source_info
        if info is None:
            self.thumb_label.setPixmap(QPixmap())
            self.thumb_label.setText("把图片拖到这里\n或点右上角「选择图片」")
            self.info_name_label.setText("文件名：—")
            self.info_path_label.setText("路径：—")
            self.info_size_label.setText("原尺寸：—")
            self.info_format_label.setText("格式：—")
            self.info_file_label.setText("文件大小：—")
        else:
            self.thumb_label.setText("")
            self.thumb_label.setPixmap(self._render_thumbnail(info.path))
            self.info_name_label.setText(
                f"文件名：{os.path.basename(info.path)}"
            )
            self.info_path_label.setText(f"路径：{info.path}")
            self.info_size_label.setText(f"原尺寸：{info.size_text}")
            self.info_format_label.setText(f"格式：{info.format_text}")
            self.info_file_label.setText(f"文件大小：{info.size_bytes_text}")

        has_alpha = bool(info and info.has_alpha)
        for button in self.bg_group.buttons():
            button.setEnabled(not has_alpha)
        self.bg_alpha_hint.setVisible(has_alpha)

        self._update_upscale_warning()

    def _render_thumbnail(self, path: str) -> QPixmap:
        """渲染原图缩略图（保持比例，平滑缩放）。"""
        try:
            with Image.open(path) as opened:
                if getattr(opened, "is_animated", False):
                    opened.seek(0)
                img = opened.convert("RGBA")
            qimg = pil_image_to_qimage(img)
        except Exception:  # noqa: BLE001 - 缩略图失败不影响主流程
            return QPixmap()
        scaled = qimg.scaled(
            THUMB_BOX.width() - 16,
            THUMB_BOX.height() - 16,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        pixmap = QPixmap(THUMB_BOX)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        x = (THUMB_BOX.width() - scaled.width()) // 2
        y = (THUMB_BOX.height() - scaled.height()) // 2
        painter.drawImage(x, y, scaled)
        painter.end()
        return pixmap

    # ------------------------------------------------------------------
    # 参数读取
    # ------------------------------------------------------------------
    def _checked_sizes(self) -> list[int]:
        return [
            size for size, checkbox in self.size_checkboxes.items() if checkbox.isChecked()
        ]

    def _apply_size_preset(self, sizes: list[int]) -> None:
        for size, checkbox in self.size_checkboxes.items():
            checkbox.setChecked(size in sizes)
        self._update_upscale_warning()

    def _selected_fit(self) -> str:
        return FIT_MODES[self.fit_group.checkedId()][0]

    def _selected_bg(self) -> str:
        return BG_CHOICES[self.bg_group.checkedId()][0]

    def _selected_export(self) -> str:
        return EXPORT_MODES[self.export_group.checkedId()][0]

    def _update_upscale_warning(self) -> None:
        """目标尺寸大于源图 2 倍时显示放大警告（不阻断转换）。"""
        info = self._source_info
        if info is None:
            self.upscale_warning_label.hide()
            return
        src_max = max(info.width, info.height)
        need_warning = any(
            size > src_max * UPSCALE_WARNING_FACTOR for size in self._checked_sizes()
        )
        self.upscale_warning_label.setVisible(need_warning)

    # ------------------------------------------------------------------
    # 转换
    # ------------------------------------------------------------------
    def _resolve_output_dir(self, source_path: str) -> str | None:
        """确定输出目录：优先源图片目录下的「图标输出」，不可写时让用户自选。"""
        default_dir = os.path.join(os.path.dirname(source_path), OUTPUT_SUBDIR_NAME)
        try:
            os.makedirs(default_dir, exist_ok=True)
            probe = os.path.join(default_dir, ".write_test")
            with open(probe, "w", encoding="utf-8") as fp:
                fp.write("ok")
            os.remove(probe)
            return default_dir
        except OSError:
            chosen = QFileDialog.getExistingDirectory(
                self,
                "源图片目录不可写，请选择一个输出文件夹",
                os.path.expanduser("~"),
            )
            return chosen or None

    def _on_convert(self) -> None:
        if self._source_info is None:
            self.status_label.setText("请先选择一张图片（点「选择图片」或直接拖入窗口）。")
            return
        sizes = self._checked_sizes()
        if not sizes:
            self.status_label.setText("请至少勾选一个图标尺寸。")
            return

        source_path = self._source_info.path
        output_dir = self._resolve_output_dir(source_path)
        if not output_dir:
            self.status_label.setText("已取消转换（未选择输出文件夹）。")
            return

        base_name = os.path.splitext(os.path.basename(source_path))[0] or "icon"
        request = ConversionRequest(
            source_path=source_path,
            sizes=sizes,
            fit_mode=self._selected_fit(),
            bg_color=self._selected_bg(),
            export_mode=self._selected_export(),
            output_dir=output_dir,
            base_name=base_name,
        )

        self.convert_button.setEnabled(False)
        self.convert_button.setText("正在转换…")
        self.status_label.setText("正在转换，请稍候…")

        self._worker = ConverterWorker(request)
        self._worker.progress.connect(self.status_label.setText)
        self._worker.finished.connect(self._on_convert_finished)
        self._worker.failed.connect(self._on_convert_failed)
        self._worker.start()

    def _on_convert_finished(self, result: ConversionResult) -> None:
        self.convert_button.setEnabled(True)
        self.convert_button.setText("开始转换")
        self._populate_results(result)

        message = self._build_success_message(result)
        if result.warnings:
            message += "（注意：" + "；".join(result.warnings) + "）"
        self.status_label.setText(message)
        self._open_output_folder(result.output_dir)

    def _on_convert_failed(self, message: str) -> None:
        self.convert_button.setEnabled(True)
        self.convert_button.setText("开始转换")
        self.status_label.setText(message)

    def _build_success_message(self, result: ConversionResult) -> str:
        sizes_text = " / ".join(str(frame.size) for frame in result.frames)
        if result.merged_ico_path:
            name = os.path.basename(result.merged_ico_path)
            return (
                f'已在"{OUTPUT_SUBDIR_NAME}"文件夹生成 {name}'
                f"（含 {sizes_text} 共 {len(result.frames)} 种尺寸）"
                f"→ 易语言：窗口属性 → 图标 → 导入此文件即可"
            )
        names = "、".join(os.path.basename(path) for path in result.files[:3])
        suffix = " 等" if len(result.files) > 3 else ""
        return f'已在"{OUTPUT_SUBDIR_NAME}"文件夹生成 {names}{suffix}，可直接在易语言中导入使用'

    @staticmethod
    def _open_output_folder(path: str) -> None:
        """用资源管理器打开输出文件夹（仅 Windows 有效，失败时静默）。"""
        if hasattr(os, "startfile"):
            try:
                os.startfile(path)  # noqa: S606 - Windows 资源管理器打开目录
            except OSError:
                pass

    # ------------------------------------------------------------------
    # 结果预览
    # ------------------------------------------------------------------
    def _clear_results(self) -> None:
        while self.results_layout.count():
            item = self.results_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _populate_results(self, result: ConversionResult) -> None:
        self._clear_results()
        for index, frame in enumerate(result.frames):
            cell = self._make_preview_cell(frame.image, frame.size)
            self.results_layout.addWidget(
                cell, index // PREVIEW_COLUMNS, index % PREVIEW_COLUMNS
            )

    def _make_preview_cell(self, img: Image.Image, size: int) -> QFrame:
        """生成单个尺寸的预览格子（棋盘格透明背景 + 像素放大 + 用途提示）。"""
        cell = QFrame()
        cell.setObjectName("previewCell")
        layout = QVBoxLayout(cell)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        preview = QLabel()
        preview.setFixedSize(PREVIEW_BOX, PREVIEW_BOX)
        preview.setAlignment(Qt.AlignCenter)
        preview.setPixmap(self._render_preview(img))
        layout.addWidget(preview, 0, Qt.AlignHCenter)

        title = QLabel(f"{size} × {size}")
        title.setAlignment(Qt.AlignCenter)
        title.setFont(QFont(self.font().family(), 10, QFont.Bold))
        layout.addWidget(title)

        hint = QLabel(SIZE_HINTS.get(size, ""))
        hint.setObjectName("hint")
        hint.setAlignment(Qt.AlignCenter)
        hint.setWordWrap(True)
        layout.addWidget(hint)
        return cell

    def _render_preview(self, img: Image.Image) -> QPixmap:
        """渲染带棋盘格背景的像素放大预览。"""
        qimg = pil_image_to_qimage(img)
        canvas = QImage(PREVIEW_BOX, PREVIEW_BOX, QImage.Format.Format_ARGB32)
        painter = QPainter(canvas)
        cell_size = 8
        colors = (QColor("#E9E9E9"), QColor("#FFFFFF"))
        for y in range(0, PREVIEW_BOX, cell_size):
            for x in range(0, PREVIEW_BOX, cell_size):
                color = colors[((x // cell_size) + (y // cell_size)) % 2]
                painter.fillRect(x, y, cell_size, cell_size, color)
        scale = max(1, PREVIEW_BOX // max(1, img.width))
        scaled = qimg.scaled(
            qimg.width() * scale,
            qimg.height() * scale,
            Qt.IgnoreAspectRatio,
            Qt.FastTransformation,
        )
        x = (PREVIEW_BOX - scaled.width()) // 2
        y = (PREVIEW_BOX - scaled.height()) // 2
        painter.drawImage(x, y, scaled)
        painter.end()
        return QPixmap.fromImage(canvas)


# 便于测试与外部复用的公开接口
__all__ = ["MainWindow", "ConverterWorker", "build_stylesheet", "pil_image_to_qimage"]
