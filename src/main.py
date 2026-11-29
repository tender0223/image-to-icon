# -*- coding: utf-8 -*-
"""图片转 icon —— 程序入口。

负责：
- 初始化 QApplication（高 DPI 适配、应用图标）；
- 解析可选命令行参数（直接传入图片路径时自动载入，便于快速使用与自动化测试）；
- 创建并显示主窗口。
"""

from __future__ import annotations

import os
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app_icon import generate_app_ico
from gui import MainWindow


def resolve_app_icon() -> str | None:
    """解析应用图标路径。

    优先级：
    1. PyInstaller 冻结运行时内打包的 ``app.ico``（通过 --add-data 打入）；
    2. 开发模式下项目 ``.build/app.ico``，不存在时即时生成；
    3. 都不可用时返回 None（界面改用系统默认图标，不影响功能）。
    """
    if getattr(sys, "frozen", False):
        candidate = os.path.join(sys._MEIPASS, "app.ico")
        return candidate if os.path.isfile(candidate) else None

    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    icon_path = os.path.join(project_root, ".build", "app.ico")
    try:
        os.makedirs(os.path.dirname(icon_path), exist_ok=True)
        if not os.path.isfile(icon_path):
            generate_app_ico(icon_path)
        return icon_path
    except OSError:
        return None


def main() -> int:
    """程序主入口。"""
    # Qt6 默认已启用高 DPI 缩放，无需再设置 AA_UseHighDpiPixmaps（Qt6 已弃用）
    app = QApplication(sys.argv)
    app.setApplicationName("图片转 icon")

    icon_path = resolve_app_icon()
    if icon_path:
        app.setWindowIcon(QIcon(icon_path))

    window = MainWindow()
    window.show()

    # 便利支持：把图片路径作为参数传入时自动载入
    for arg in sys.argv[1:]:
        if os.path.isfile(arg):
            window.load_image_path(arg)
            break

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
