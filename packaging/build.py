"""Build a single-file executable of HPMulti-Tool with PyInstaller.

    python -m pip install -r requirements.txt -r packaging/requirements-build.txt
    python packaging/build.py

Result: dist/HPMulti-Tool (Linux) or dist/HPMulti-Tool.exe (Windows).
An executable only runs on the operating system it was built on.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"
NAME = "HPMulti-Tool"

# Qt bindings and modules the app never uses (pyqtgraph would otherwise drag them in).
EXCLUDES = [
    "PyQt5", "PyQt6", "PySide2", "tkinter", "matplotlib", "scipy", "IPython",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml",
    "PySide6.QtQuick", "PySide6.QtMultimedia", "PySide6.Qt3DCore", "pyqtgraph.opengl",
]
# Note: pyqtgraph needs PySide6.QtOpenGL / QtOpenGLWidgets even for 2D plots - don't exclude.


def render_icon(path: Path) -> None:
    """Draw the app icon (gui/icon.py) to a PNG; PyInstaller converts it for Windows."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.insert(0, str(ROOT))
    from PySide6.QtGui import QGuiApplication

    app = QGuiApplication.instance() or QGuiApplication([])
    from hpmultitool.gui.icon import render_icon as draw

    if not draw(256).save(str(path)):
        raise SystemExit(f"could not write {path}")
    del app


def main() -> int:
    BUILD.mkdir(exist_ok=True)
    icon = BUILD / "hpmultitool.png"
    render_icon(icon)
    target = DIST / (NAME + (".exe" if sys.platform.startswith("win") else ""))
    if target.exists():
        target.unlink()
    args = [
        sys.executable, "-m", "PyInstaller", str(ROOT / "packaging" / "entry.py"),
        "--name", NAME, "--onefile", "--windowed", "--noconfirm", "--clean",
        "--icon", str(icon),
        "--paths", str(ROOT),
        "--distpath", str(DIST), "--workpath", str(BUILD / "pyinstaller"),
        "--specpath", str(BUILD),
        "--collect-submodules", "hpmultitool",
    ]
    for module in EXCLUDES:
        args += ["--exclude-module", module]
    subprocess.run(args, check=True, cwd=ROOT)
    if not target.exists():
        print(f"build failed: {target} missing", file=sys.stderr)
        return 1
    print(f"\nbuilt {target} ({target.stat().st_size / 1e6:.0f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
