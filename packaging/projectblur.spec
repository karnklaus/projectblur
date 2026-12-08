# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the ProjectBlur single-file desktop executable.

Build (from the repository root, with the project venv active)::

    pyinstaller packaging/projectblur.spec --noconfirm --distpath release --workpath build/pyinstaller

Produces ``release/ProjectBlur-0.0.1.exe``: a windowed (no console) onefile
build that bundles the FastAPI web assets and the YuNet + SFace models, so a
user runs one file with no Python, no terminal, and no browser tab. The
anonymization pipeline is unchanged; only the launch path is packaged, so FPS
is unaffected (camera/screen capture runs inside the WebView browser engine,
not in Python).
"""

from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

PROJECT_ROOT = Path(SPECPATH).resolve().parent
APP_NAME = "ProjectBlur-v.0.2.0"

datas = [
    # Legacy single-file page (fallback when the built SPA is absent), loaded by
    # app.py via Path(__file__).with_name("static").
    (str(PROJECT_ROOT / "src" / "projectblur" / "web" / "static"), "projectblur/web/static"),
    # Built Svelte SPA, served at / and read from _MEIPASS/frontend/dist.
    (str(PROJECT_ROOT / "frontend" / "dist"), "frontend/dist"),
    # Detection + whitelist models, read from _MEIPASS/models by desktop.py.
    # Only the production SCRFD-2.5g detector is bundled (not 500m/10g); YuNet is
    # kept as a permissive fallback and SFace powers the whitelist.
    (str(PROJECT_ROOT / "models" / "insightface" / "det_2.5g.onnx"), "models/insightface"),
    (str(PROJECT_ROOT / "models" / "opencv" / "yunet"), "models/opencv/yunet"),
    (str(PROJECT_ROOT / "models" / "opencv" / "sface"), "models/opencv/sface"),
]

binaries = []

# ONNX Runtime (SCRFD/DEC-010) and pyvirtualcam ship native libraries that
# PyInstaller only finds through collect_all; onnxruntime-directml also carries
# the DirectML DLL. dxcam/mss/comtypes are imported lazily inside functions, so
# they are declared explicitly.
for _package in ("onnxruntime", "pyvirtualcam"):
    _d, _b, _h = collect_all(_package)
    datas += _d
    binaries += _b

hiddenimports = (
    collect_submodules("uvicorn")
    + collect_submodules("projectblur")
    + collect_submodules("onnxruntime")
    + collect_submodules("webview")
    + [
        "multipart",
        "cv2",
        "numpy",
        "pyvirtualcam",
        "dxcam",
        "comtypes",
        "mss",
    ]
)

a = Analysis(
    [str(PROJECT_ROOT / "packaging" / "projectblur_launcher.py")],
    pathex=[str(PROJECT_ROOT / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    # Optional reference/dev-only backends must never be pulled into the default
    # desktop build; excluding them keeps the executable lean.
    excludes=["tensorflow", "torch", "matplotlib", "tkinter", "openvino"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    # console=True for this test build so startup/runtime errors are visible in a
    # terminal; set back to False for a polished release once verified.
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version=str(PROJECT_ROOT / "packaging" / "version_info.txt"),
)
