# PyInstaller build spec - run from the project root:
#     pyinstaller packaging/kruti_finder.spec --noconfirm
# Expects vendor/tessdata (packaging/fetch_tessdata.py) and, on Windows/macOS,
# vendor/tesseract (the Tesseract program + its libraries; see .github/workflows/build.yml).
import re
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
VERSION = re.search(r'"(.+)"', (ROOT / "app" / "version.py").read_text()).group(1)

datas = [(str(ROOT / "app" / "assets"), "app/assets"),
         (str(ROOT / "vendor" / "tessdata"), "tessdata")]
if (ROOT / "vendor" / "tessdata_fast").exists():          # Linux: for Tesseract 4.x
    datas.append((str(ROOT / "vendor" / "tessdata_fast"), "tessdata_fast"))
if (ROOT / "vendor" / "tesseract").exists():
    datas.append((str(ROOT / "vendor" / "tesseract"), "tesseract"))

binaries = []
if sys.platform == "win32":
    # Ship the Universal C Runtime inside the app (Microsoft's "app-local" deployment):
    # Windows 8.1 / Server 2012 R2 only has it with update KB2999226. Windows 10/11
    # always use their own copy and ignore these.
    import glob
    ucrt = sorted(glob.glob(r"C:\Program Files (x86)\Windows Kits\10\Redist\*\ucrt\DLLs\x64")
                  + glob.glob(r"C:\Program Files (x86)\Windows Kits\10\Redist\ucrt\DLLs\x64"))
    if not ucrt:
        raise SystemExit("Windows 10 SDK UCRT redistributable not found (Redist\\ucrt\\DLLs\\x64)")
    binaries += [(f, ".") for f in glob.glob(ucrt[-1] + r"\*.dll")]

# Windows uses PySide2 (Qt 5.15, runs on Server 2012 R2); macOS/Linux use PySide6. See app/qt.py.
_QT_UNUSED = ["QtWebEngineCore", "QtWebEngineWidgets", "Qt3DCore", "QtQuick", "QtQml",
              "QtMultimedia", "QtCharts", "QtDataVisualization", "QtPdf", "QtNetwork"]

a = Analysis(
    [str(ROOT / "app" / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=["kruti.selftest"],
    excludes=["tkinter", "pandas", "numpy", "matplotlib", "scipy", "IPython",
              "fontTools", "lxml", "chardet", "charset_normalizer", "yaml"]
             + [f"{b}.{m}" for b in ("PySide6", "PySide2") for m in _QT_UNUSED]
             + (["PySide6"] if sys.platform == "win32" else ["PySide2"]),
    noarchive=False,
)
# Qt pulls in modules the app never uses (QML/Quick, PDF, virtual keyboard) through
# plugins; bundled GTK libraries on Linux clash with the system's. Drop them.
# Qt 5 (Windows) keeps Qt5Qml/Qt5Network: PySide2's own pyside2.abi3.dll links to them.
_DROP = re.compile(r"(Qt6?(Quick|Qml|Pdf|VirtualKeyboard|Network|Svg)|qtvirtualkeyboard|"
                   r"platforminputcontexts|imageformats[/\\]libqpdf|imageformats[/\\]qpdf|"
                   r"platformthemes[/\\]libqgtk3|libgtk-3|libgdk-3|libatk|__mypyc)", re.I)
a.binaries = [b for b in a.binaries if not _DROP.search(b[0])]
a.datas = [d for d in a.datas if not _DROP.search(d[0])]

pyz = PYZ(a.pure)

icon = {"win32": "icon.ico", "darwin": "icon.icns"}.get(sys.platform, "icon.png")
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="KrutiFinder",
    console=False,
    icon=str(ROOT / "app" / "assets" / icon),
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="KrutiFinder", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Kruti Finder.app",
        icon=str(ROOT / "app" / "assets" / "icon.icns"),
        bundle_identifier="com.aspiresoftserv.krutifinder",
        info_plist={
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",   # every Apple-silicon Mac
        },
    )
