"""The one place the app imports Qt from.

macOS and Linux builds use PySide6 (Qt 6). The Windows build uses PySide2 (Qt 5.15)
because Qt 6 needs Windows 10, and Qt 5.15 also runs on Windows 8.1 and Windows
Server 2012 R2 (customers who run the app for many users over Remote Desktop).
The app only uses Qt features that work the same way in both.
"""
try:
    from PySide6 import QtCore, QtGui, QtWidgets
    QT_MAJOR = 6
except ImportError:                                   # Windows build
    from PySide2 import QtCore, QtGui, QtWidgets
    QT_MAJOR = 5

QCoreApplication = QtCore.QCoreApplication
QObject = QtCore.QObject
QSettings = QtCore.QSettings
QStandardPaths = QtCore.QStandardPaths
Qt = QtCore.Qt
QThread = QtCore.QThread
QUrl = QtCore.QUrl
Signal = QtCore.Signal

QDesktopServices = QtGui.QDesktopServices
QFontDatabase = QtGui.QFontDatabase
QIcon = QtGui.QIcon

QApplication = QtWidgets.QApplication
QFileDialog = QtWidgets.QFileDialog
QFormLayout = QtWidgets.QFormLayout
QFrame = QtWidgets.QFrame
QGridLayout = QtWidgets.QGridLayout
QGroupBox = QtWidgets.QGroupBox
QHBoxLayout = QtWidgets.QHBoxLayout
QLabel = QtWidgets.QLabel
QLineEdit = QtWidgets.QLineEdit
QListWidget = QtWidgets.QListWidget
QListWidgetItem = QtWidgets.QListWidgetItem
QMainWindow = QtWidgets.QMainWindow
QMessageBox = QtWidgets.QMessageBox
QPlainTextEdit = QtWidgets.QPlainTextEdit
QProgressBar = QtWidgets.QProgressBar
QPushButton = QtWidgets.QPushButton
QScrollArea = QtWidgets.QScrollArea
QSpinBox = QtWidgets.QSpinBox
QTabWidget = QtWidgets.QTabWidget
QVBoxLayout = QtWidgets.QVBoxLayout
QWidget = QtWidgets.QWidget


def prepare_qt5():
    """Before QApplication exists: make Qt 5 scale with Windows display settings
    the way Qt 6 does by default (otherwise the window is tiny on 125-150% screens)."""
    if QT_MAJOR != 5:
        return
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)


def exec_app(app) -> int:
    return app.exec() if QT_MAJOR == 6 else app.exec_()
