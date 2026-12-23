# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec：pepsynth 桌面版（Windows，onedir + windowed）。
# 构建：python -m PyInstaller --noconfirm --clean tools/desktop/pepsynth.spec
# 产物：dist/pepsynth/pepsynth.exe（_internal/ 下含 rdkit、规则 YAML、web 静态资源与 DBAASP 数据表）

import glob
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

ROOT = Path(SPECPATH).resolve().parent.parent  # 仓库根（tools/desktop 的上两级）

datas = [
    (str(ROOT / "pepsynth" / "rules" / "*.yaml"), "pepsynth/rules"),
    (str(ROOT / "pepsynth" / "rules" / "diagrams"), "pepsynth/rules/diagrams"),
    (str(ROOT / "pepsynth" / "web" / "ketcher"), "pepsynth/web/ketcher"),
    (str(ROOT / "pepsynth" / "web" / "app"), "pepsynth/web/app"),
]
# DBAASP 溶血/条目数据表（hemolysis_db 默认按 <包>/../data/external/dbaasp 解析）
for csv in sorted(glob.glob(str(ROOT / "data" / "external" / "dbaasp" / "dbaasp_hemolytic_cytotoxic.csv"))) + sorted(
    glob.glob(str(ROOT / "data" / "external" / "dbaasp" / "dbaasp_peptides.csv"))
):
    datas.append((csv, "data/external/dbaasp"))

binaries: list = []
hiddenimports: list = [
    "webview.platforms.edgechromium",
    "webview.platforms.winforms",
    "clr_loader",
    "pythonnet",
    "pepsynth.desktop",
    "pepsynth.desktop_server",
    "pepsynth.workspace",
]

rdkit_all = collect_all("rdkit")
datas += rdkit_all[0]
binaries += rdkit_all[1]
hiddenimports += rdkit_all[2]

hiddenimports += collect_submodules("peptacular")
datas += collect_data_files("peptacular")
# pywebview 数据文件含 lib/ 下 WebView2 Loader DLL（EdgeChromium 后端必需），不排除 lib；
# 平台后端只保留显式 hiddenimports（edgechromium/winforms），不 collect_submodules，
# 否则 qt/gtk 平台模块会把 qtpy/PyQt5/PyGObject 拉进分析图。
datas += collect_data_files("pywebview")

a = Analysis(
    [str(ROOT / "tools" / "desktop" / "pepsynth_desktop.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        "tests", "aizynthfinder", "pytest",
        # rdkit.Chem.Draw.__init__ 会可选导入 matplotlib/PyQt5/tkinter，matplotlib 钩子
        # 又会扫描 qt 后端（qtpy→PyQt5、backend_qtagg→PySide6），双 Qt 绑定直接中止构建；
        # pepsynth 只用 rdMolDraw2D（C++），上述可选分支在冻结包内一律排除。
        "matplotlib", "pandas", "IPython", "tkinter", "jinja2", "cryptography",
        "PyQt5", "PyQtWebEngine", "PySide6", "shiboken6", "qtpy", "pyqtgraph",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    exclude_binaries=True,
    name="pepsynth",
    debug=False,
    strip=False,
    upx=False,
    console=False,  # windowed / --noconsole
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="pepsynth",
)
