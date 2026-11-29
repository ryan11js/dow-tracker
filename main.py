"""Dow High / Low tracker (Heritage Capital)."""
import ctypes
import sys

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtWidgets import QApplication

from dowtracker import APP_NAME, theme
from dowtracker.config import Settings, resource_path
from dowtracker.ui.main_window import MainWindow
from dowtracker.ui.setup_dialog import SetupDialog


def main() -> int:
    # Own taskbar icon instead of the generic python one.
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("HeritageCapital.DowTracker")
    except Exception:
        pass

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(resource_path("assets", "app.ico")))
    theme.apply(app)
    font = app.font()
    font.setStyleStrategy(QFont.PreferAntialias)
    app.setFont(font)

    settings = Settings()
    if not settings.api_key:
        if not SetupDialog(settings).exec_():
            return 0

    win = MainWindow(settings)
    win.center_on_screen()
    win.show()
    if win.needs_refresh():
        QTimer.singleShot(300, win.start_refresh)
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
