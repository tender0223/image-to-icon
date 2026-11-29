# 图片转 icon

把常见图片一键转成多尺寸 ICO 图标的 Windows 绿色小工具，转换结果可直接导入易语言等开发环境使用。

> 详细设计说明见 [项目总结.md](项目总结.md)。

## 下载

无需安装 Python 环境：到 [Releases](../../releases/latest) 页面下载 `图片转icon.exe`，双击即用（免安装、不联网）。

## 功能

- **导入**：点击选择或直接把图片拖进窗口；支持 PNG / JPG / JPEG / BMP / GIF / WebP / TIFF，GIF 动图自动取第一帧
- **尺寸**：16 / 24 / 32 / 48 / 64 / 128 / 256 px 多选，内置易语言常用预设
- **适配**：保持比例+填充 / 拉伸 / 裁剪居中三种方式，透明通道自动识别
- **导出**：多尺寸合并 `.ico`（推荐）/ 每尺寸单独 `.ico` / 每尺寸单独 `.png`
- **体验**：后台线程转换不卡界面，完成后自动打开输出文件夹，`Ctrl + 回车` 快捷转换

## 使用

1. 双击 `图片转icon.exe`
2. 把图片拖进窗口，或点「选择图片」
3. 勾选尺寸 → 点击「开始转换」

生成的图标默认保存在原图片目录下的「图标输出」文件夹。

## 开发

```bash
# 环境：Python 3.12+
pip install PySide6 Pillow pyinstaller

# 运行（在 src 目录下）
python main.py

# 打包单文件 exe
pyinstaller --onefile --windowed --name 图片转icon \
  --icon app.ico --add-data "app.ico;app.ico" src/main.py
```

目录结构：

```
src/
├── main.py        # 入口：QApplication、应用图标、命令行传图
├── gui.py         # 界面：卡片布局、拖放、工作线程、结果预览
├── converter.py   # 核心：ICO 组装、适配算法、导出（不依赖 GUI）
├── resources.py   # 配置：文案、尺寸、预设、配色常量
└── app_icon.py    # 用 Pillow 绘制应用图标
```

## 许可证

[MIT](LICENSE) —— 可自由下载、使用、修改和二次开发（含商用），请保留版权声明。
