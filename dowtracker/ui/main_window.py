"""Main window: last 5 trading days of Dow High / Dow Low."""
from __future__ import annotations

import datetime as dt
import os

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont, QIcon, QPixmap
from PyQt5.QtWidgets import (
    QAbstractItemView, QApplication, QFileDialog, QFrame, QHBoxLayout, QHeaderView,
    QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from .. import APP_NAME
from ..config import Settings, desktop_path, load_cache, resource_path, save_cache
from ..dowdata import DataError, DayResult
from ..export import default_filename, export_workbook
from ..fasttrack import FastTrackError, NotInstalled, NotSignedIn, find_cli
from ..service import refresh
from ..theme import HIGH, LOW, MUTED, TEXT, add_drop_shadow
from .connect_dialog import ConnectDialog
from .settings_dialog import SettingsDialog
from .worker import Worker

ROW_H = 54


class MainWindow(QWidget):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.days: list[DayResult] = []
        self.csv_text: str = ""
        self.fetched_at: str | None = None
        self._worker: Worker | None = None
        self._retried = False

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
        self.refresh_btn.setToolTip("Gets the latest prices from FastTrack.")
        self.refresh_btn.clicked.connect(lambda: self.start_refresh())
        lay.addWidget(self.refresh_btn)

        self.save_btn = QPushButton("Save to Excel…")
        self.save_btn.setMinimumHeight(44)
        self.save_btn.setToolTip("Choose where to save an Excel file with these numbers\n"
                                 "and the FastTrack data they came from.")
        self.save_btn.clicked.connect(self._save_excel)
        lay.addWidget(self.save_btn)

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

        self._render()

    # ------------------------------------------------------------ data
    def _load_cache(self) -> None:
        cache = load_cache()
        try:
            self.days = [DayResult.from_dict(d) for d in cache.get("days", [])]
        except TypeError:
            self.days = []
        self.csv_text = cache.get("csv_text") or ""
        if not self.csv_text:
            self.days = []  # saved by the old API version: nothing to put in Excel
        self.fetched_at = cache.get("fetched_at")
        self._apply_divisor()
        self._render()

    def _save_cache(self) -> None:
        save_cache({
            "fetched_at": self.fetched_at,
            "days": [d.to_dict() for d in self.days],
            "csv_text": self.csv_text,
        })

    def _apply_divisor(self) -> None:
        """Re-divide saved sums when the divisor in Settings changes (no API call)."""
        divisor = self.settings.divisor
        for d in self.days:
            if d.divisor != divisor:
                d.divisor = divisor
                d.high = d.sum_high / divisor
                d.low = d.sum_low / divisor

    def start_refresh(self, retried: bool = False) -> None:
        """Run the FastTrack export. If FastTrack isn't installed or signed in yet,
        walk through that first, then try once more."""
        if self._worker and self._worker.isRunning():
            return
        if not find_cli():
            if not ConnectDialog(self).exec_():
                return
        self._retried = retried
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.setText("Getting the latest numbers…")
        self.empty.setText("Getting the latest numbers from FastTrack…")
        self._worker = Worker(refresh, self.settings.setup_id, self.settings.divisor, parent=self)
        self._worker.succeeded.connect(self._refresh_done)
        self._worker.failed.connect(self._refresh_failed)
        self._worker.start()

    def _end_busy(self) -> None:
        self.refresh_btn.setEnabled(True)
        self.refresh_btn.setText("Refresh")
        self.empty.setText("Click Refresh to load the latest numbers.")

    def _refresh_done(self, result) -> None:
        self._end_busy()
        if result.setup_id != self.settings.setup_id:
            self.settings.setup_id = result.setup_id
        self.days = result.days
        self.csv_text = result.csv_text
        self.fetched_at = dt.datetime.now().isoformat(timespec="seconds")
        self._save_cache()
        self._render()

    def _refresh_failed(self, err: Exception) -> None:
        self._end_busy()
        if isinstance(err, (NotInstalled, NotSignedIn)) and not self._retried:
            reason = ("FastTrack needs you to sign in." if isinstance(err, NotSignedIn)
                      else "FastTrack isn't set up on this computer yet.")
            if ConnectDialog(self, reason=reason).exec_():
                self.start_refresh(retried=True)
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

    # ------------------------------------------------------------ actions
    def _save_excel(self) -> None:
        if not self.days:
            return
        folder = self.settings.save_folder
        if not os.path.isdir(folder):
            folder = desktop_path()
        path, _ = QFileDialog.getSaveFileName(
            self, "Save to Excel", os.path.join(folder, default_filename(self.days)),
            "Excel workbook (*.xlsx)",
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        path = os.path.normpath(path)
        self.settings.save_folder = os.path.dirname(path)
        try:
            export_workbook(self.days, self.csv_text, path)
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
        tickers = sorted(self.days[0].stocks) if self.days else []
        SettingsDialog(self.settings, tickers, self).exec_()
        self._apply_divisor()
        if self.days:
            self._save_cache()
        self._render()

    # ------------------------------------------------------------ window
    def center_on_screen(self) -> None:
        from PyQt5.QtGui import QCursor

        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        self.resize(760, 640)
        self.move(geo.center() - self.rect().center())

