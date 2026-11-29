"""Main window: last 5 trading days of Dow High / Dow Low."""
from __future__ import annotations

import datetime as dt
import os
import tempfile

from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QColor, QFont, QIcon, QPixmap
from PyQt5.QtWidgets import (
    QAbstractItemView, QApplication, QFileDialog, QFrame, QHBoxLayout, QHeaderView,
    QLabel, QMessageBox, QPushButton, QStyle, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from .. import APP_NAME
from ..config import Settings, load_cache, resource_path, save_cache
from ..dowdata import DataError, DayResult
from ..export import export_workbook
from ..fasttrack import AuthError, FastTrackError
from ..service import refresh
from ..theme import HIGH, LOW, MUTED, TEXT, add_drop_shadow
from .settings_dialog import SettingsDialog
from .setup_dialog import SetupDialog
from .worker import Worker

ROW_H = 54


class MainWindow(QWidget):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.days: list[DayResult] = []
        self.fetched_at: str | None = None
        self._worker: Worker | None = None

        self.setObjectName("Root")
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(resource_path("assets", "app.ico")))
        self.setMinimumSize(720, 600)
        self._build()
        self._load_cache()

    # ------------------------------------------------------------ layout
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 14)
        root.setSpacing(12)

        card = QFrame()
        card.setObjectName("Card")
        add_drop_shadow(card)
        root.addWidget(card, 1)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(16)

        # header
        head = QHBoxLayout()
        head.setSpacing(14)
        logo = QLabel()
        logo.setPixmap(QPixmap(resource_path("assets", "app_logo.png"))
                       .scaledToHeight(52, Qt.SmoothTransformation))
        head.addWidget(logo)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel("Dow High / Low")
        title.setObjectName("Title")
        self.subtitle = QLabel("Last 5 trading days")
        self.subtitle.setObjectName("Subtitle")
        titles.addWidget(title)
        titles.addWidget(self.subtitle)
        head.addLayout(titles, 1)

        self.settings_btn = QPushButton("⚙")
        self.settings_btn.setObjectName("Icon")
        self.settings_btn.setFont(QFont("Segoe UI Symbol", 15))
        self.settings_btn.setFixedSize(42, 42)
        self.settings_btn.setToolTip("Settings")
        self.settings_btn.clicked.connect(self._open_settings)
        head.addWidget(self.settings_btn, 0, Qt.AlignTop)
        lay.addLayout(head)

        # table
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["DATE", "DOW HIGH", "DOW LOW", "RANGE"])
        self.table.verticalHeader().hide()
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.NoSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.verticalHeader().setDefaultSectionSize(ROW_H)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Stretch)
        hh.setHighlightSections(False)
        for col in range(4):
            item = self.table.horizontalHeaderItem(col)
            item.setTextAlignment((Qt.AlignLeft if col == 0 else Qt.AlignRight) | Qt.AlignVCenter)
        lay.addWidget(self.table, 1)

        self.empty = QLabel("Click Refresh to load the latest numbers.")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setStyleSheet(f"color: {MUTED}; font-size: 12pt;")
        lay.addWidget(self.empty, 1)

        # refresh
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setObjectName("Primary")
        self.refresh_btn.setMinimumHeight(52)
        self.refresh_btn.setToolTip("Gets the latest prices from FastTrack.\n"
                                    "Each refresh uses about 90 FastTrack credits.")
        self.refresh_btn.clicked.connect(self.start_refresh)
        lay.addWidget(self.refresh_btn)

        # save row
        save_row = QHBoxLayout()
        save_row.setSpacing(10)
        self.save_btn = QPushButton("Save to Excel")
        self.save_btn.clicked.connect(self._save_excel)
        save_row.addWidget(self.save_btn)

        folder_icon = QLabel()
        folder_icon.setPixmap(self.style().standardIcon(QStyle.SP_DirIcon).pixmap(QSize(18, 18)))
        save_row.addSpacing(6)
        save_row.addWidget(folder_icon)
        self.folder_label = QLabel()
        self.folder_label.setObjectName("Folder")
        save_row.addWidget(self.folder_label, 1)
        change = QPushButton("Change…")
        change.setObjectName("Ghost")
        change.setToolTip("Choose where Excel files are saved.")
        change.clicked.connect(self._pick_folder)
        save_row.addWidget(change)
        lay.addLayout(save_row)

        # footer: Heritage Capital mark
        foot = QHBoxLayout()
        foot.addStretch(1)
        mark = QLabel()
        mark.setPixmap(QPixmap(resource_path("assets", "heritage_wordmark.png"))
                       .scaledToHeight(30, Qt.SmoothTransformation))
        mark.setToolTip("Heritage Capital LLC")
        foot.addWidget(mark)
        foot.addStretch(1)
        root.addLayout(foot)

        for b in self.findChildren(QPushButton):
            b.setCursor(Qt.PointingHandCursor)

        self._update_folder_label()
        self._render()

    # ------------------------------------------------------------ data
    def _load_cache(self) -> None:
        cache = load_cache()
        try:
            self.days = [DayResult.from_dict(d) for d in cache.get("days", [])]
        except TypeError:
            self.days = []
        self.fetched_at = cache.get("fetched_at")
        self._apply_divisor()
        self._render()

    def needs_refresh(self) -> bool:
        """Auto-refresh on open at most once per day (each refresh costs credits)."""
        if not self.days or not self.fetched_at:
            return True
        try:
            return dt.datetime.fromisoformat(self.fetched_at).date() < dt.date.today()
        except ValueError:
            return True

    def _apply_divisor(self) -> None:
        """Re-divide saved sums when the divisor in Settings changes (no API call)."""
        divisor = self.settings.divisor
        for d in self.days:
            if d.divisor != divisor:
                d.divisor = divisor
                d.high = d.sum_high / divisor
                d.low = d.sum_low / divisor

    def start_refresh(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        key = self.settings.api_key
        if not key:
            if not SetupDialog(self.settings, self).exec_():
                return
            key = self.settings.api_key
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.setText("Updating…")
        self._worker = Worker(
            refresh, key,
            self.settings.get("constituents"), self.settings.get("constituents_updated"),
            self.settings.divisor, parent=self,
        )
        self._worker.succeeded.connect(self._refresh_done)
        self._worker.failed.connect(self._refresh_failed)
        self._worker.start()

    def _end_busy(self) -> None:
        self.refresh_btn.setEnabled(True)
        self.refresh_btn.setText("Refresh")

    def _refresh_done(self, result) -> None:
        self._end_busy()
        if result.tickers_updated:
            self.settings.set("constituents", result.tickers)
            self.settings.set("constituents_updated", dt.date.today().isoformat())
        self.days = result.days
        self.fetched_at = dt.datetime.now().isoformat(timespec="seconds")
        save_cache({"fetched_at": self.fetched_at, "days": [d.to_dict() for d in self.days]})
        self._render()
        self.subtitle.setToolTip("\n".join(result.notes))

    def _refresh_failed(self, err: Exception) -> None:
        self._end_busy()
        if isinstance(err, AuthError):
            QMessageBox.warning(self, "API key", f"{err}\n\nPlease enter the key again.")
            if SetupDialog(self.settings, self, first_run=False).exec_():
                self.start_refresh()
        elif isinstance(err, (FastTrackError, DataError)):
            QMessageBox.warning(self, "Couldn't refresh", str(err))
        else:
            QMessageBox.warning(self, "Couldn't refresh", f"Something went wrong:\n{err}")

    # ------------------------------------------------------------ rendering
    def _render(self) -> None:
        has = bool(self.days)
        self.table.setVisible(has)
        self.empty.setVisible(not has)
        self.save_btn.setEnabled(has)

        if self.fetched_at:
            try:
                t = dt.datetime.fromisoformat(self.fetched_at)
                stamp = f"{t.strftime('%b')} {t.day}, {t.strftime('%I:%M %p').lstrip('0')}"
                self.subtitle.setText(f"Last 5 trading days  ·  Updated {stamp}")
            except ValueError:
                pass

        self.table.setRowCount(len(self.days))
        big = QFont(self.table.font())
        big.setPointSizeF(14)
        bold = QFont(big)
        bold.setWeight(QFont.DemiBold)
        for r, d in enumerate(self.days):
            day = dt.date.fromisoformat(d.date)
            cells = [
                (f"{day.strftime('%a')}, {day.strftime('%b')} {day.day}", TEXT, Qt.AlignLeft),
                (f"{d.high:,.2f}", HIGH, Qt.AlignRight),
                (f"{d.low:,.2f}", LOW, Qt.AlignRight),
                (f"{d.range:,.2f}", MUTED, Qt.AlignRight),
            ]
            tip = (f"{day.strftime('%A, %B')} {day.day}, {day.year}\n"
                   f"Sum of 30 highs: {d.sum_high:,.2f}\n"
                   f"Sum of 30 lows: {d.sum_low:,.2f}\n"
                   f"Divisor: {d.divisor!r}")
            for c, (text, color, align) in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setForeground(QColor(color))
                item.setTextAlignment(align | Qt.AlignVCenter)
                item.setFont(bold if r == 0 else big)
                item.setToolTip(tip)
                self.table.setItem(r, c, item)

    def _update_folder_label(self) -> None:
        path = self.settings.save_folder
        metrics = self.folder_label.fontMetrics()
        self.folder_label.setText(metrics.elidedText(path, Qt.ElideMiddle, 380))
        self.folder_label.setToolTip(path)

    # ------------------------------------------------------------ actions
    def _pick_folder(self) -> bool:
        folder = QFileDialog.getExistingDirectory(
            self, "Choose where to save Excel files", self.settings.save_folder,
            QFileDialog.ShowDirsOnly,
        )
        if folder:
            self.settings.save_folder = folder
            self._update_folder_label()
            return True
        return False

    def _save_excel(self) -> None:
        if not self.days:
            return
        folder = self.settings.save_folder
        if not _writable(folder):
            QMessageBox.information(
                self, "Choose a folder",
                "The save folder isn't available right now.\nPlease choose where to save the file.",
            )
            if not self._pick_folder():
                return
            folder = self.settings.save_folder
        try:
            path = export_workbook(self.days, folder)
        except PermissionError:
            QMessageBox.warning(self, "Couldn't save",
                                "The file is open in Excel. Close it and try again.")
            return
        except OSError as e:
            QMessageBox.warning(self, "Couldn't save", f"Couldn't save the file:\n{e}")
            return

        box = QMessageBox(self)
        box.setWindowTitle("Saved")
        box.setText(f"Saved to:\n{path}")
        open_btn = box.addButton("Open", QMessageBox.AcceptRole)
        box.addButton("OK", QMessageBox.RejectRole)
        box.exec_()
        if box.clickedButton() is open_btn:
            os.startfile(path)

    def _open_settings(self) -> None:
        SettingsDialog(self.settings, self).exec_()
        self._update_folder_label()
        self._apply_divisor()
        if self.days:
            save_cache({"fetched_at": self.fetched_at, "days": [d.to_dict() for d in self.days]})
        self._render()

    # ------------------------------------------------------------ window
    def center_on_screen(self) -> None:
        from PyQt5.QtGui import QCursor

        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        self.resize(760, 640)
        self.move(geo.center() - self.rect().center())


def _writable(folder: str) -> bool:
    if not folder or not os.path.isdir(folder):
        return False
    try:
        fd, probe = tempfile.mkstemp(dir=folder, prefix=".dowtracker_")
        os.close(fd)
        os.remove(probe)
        return True
    except OSError:
        return False
