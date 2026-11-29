"""Settings: API key, save folder, Dow divisor, Dow member list."""
from __future__ import annotations

import datetime as dt

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QVBoxLayout,
)

from ..config import DEFAULT_DIVISOR, Settings
from ..service import get_members
from ..theme import LOW, MUTED
from .setup_dialog import SetupDialog
from .worker import Worker


def nice_date(iso: str | None) -> str:
    try:
        d = dt.date.fromisoformat(iso)
        return f"{d.strftime('%b')} {d.day}, {d.year}"
    except (TypeError, ValueError):
        return "never"


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self._worker: Worker | None = None
        self.setWindowTitle("Settings")
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(560)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 22)
        lay.setSpacing(18)

        title = QLabel("Settings")
        title.setObjectName("Title")
        lay.addWidget(title)

        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(16)
        grid.setColumnStretch(1, 1)
        row = 0

        # --- Dow divisor
        div_label = self._section("Dow divisor")
        div_label.setContentsMargins(0, 11, 0, 0)  # line up with the text box
        grid.addWidget(div_label, row, 0, Qt.AlignTop | Qt.AlignLeft)
        div_box = QVBoxLayout()
        div_box.setSpacing(4)
        self.divisor_edit = QLineEdit(repr(settings.divisor))
        self.divisor_edit.setToolTip(
            "Published by S&P Dow Jones Indices. It changes when a Dow stock splits or the "
            f"member list changes.\nThe value on 6/29/2026 was {DEFAULT_DIVISOR!r}."
        )
        self.divisor_edit.editingFinished.connect(self._save_divisor)
        self.divisor_note = QLabel()
        self.divisor_note.setObjectName("Folder")
        div_box.addWidget(self.divisor_edit)
        div_box.addWidget(self.divisor_note)
        grid.addLayout(div_box, row, 1, 1, 2)
        self._update_divisor_note()
        row += 1

        # --- Save folder
        grid.addWidget(self._section("Save folder"), row, 0, Qt.AlignVCenter | Qt.AlignLeft)
        self.folder_label = QLabel(settings.save_folder)
        self.folder_label.setObjectName("Folder")
        self.folder_label.setWordWrap(True)
        grid.addWidget(self.folder_label, row, 1)
        change_folder = QPushButton("Change…")
        change_folder.clicked.connect(self._pick_folder)
        grid.addWidget(change_folder, row, 2)
        row += 1

        # --- API key
        grid.addWidget(self._section("FastTrack key"), row, 0, Qt.AlignVCenter | Qt.AlignLeft)
        key = settings.api_key or ""
        self.key_label = QLabel(("••••••••" + key[-4:]) if key else "Not set")
        self.key_label.setObjectName("Folder")
        grid.addWidget(self.key_label, row, 1)
        change_key = QPushButton("Change…")
        change_key.clicked.connect(self._change_key)
        grid.addWidget(change_key, row, 2)
        row += 1

        # --- Dow members
        grid.addWidget(self._section("Dow stocks"), row, 0, Qt.AlignTop | Qt.AlignLeft)
        self.members_label = QLabel()
        self.members_label.setObjectName("Folder")
        self.members_label.setWordWrap(True)
        grid.addWidget(self.members_label, row, 1)
        self.members_btn = QPushButton("Update")
        self.members_btn.setToolTip("Download the current list of 30 Dow stocks (from the SPDR Dow ETF holdings).")
        self.members_btn.clicked.connect(self._update_members)
        grid.addWidget(self.members_btn, row, 2, Qt.AlignTop)
        self._show_members()

        lay.addLayout(grid)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color: rgba(255,255,255,0.08);")
        lay.addWidget(line)

        btns = QHBoxLayout()
        btns.addStretch(1)
        done = QPushButton("Done")
        done.setObjectName("Primary")
        done.setMinimumWidth(140)
        done.clicked.connect(self._done)
        btns.addWidget(done)
        lay.addLayout(btns)

        for b in self.findChildren(QPushButton):
            b.setCursor(Qt.PointingHandCursor)
            b.setAutoDefault(False)
        done.setDefault(True)

    @staticmethod
    def _section(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("Section")
        lbl.setMinimumWidth(110)
        return lbl

    # ---- divisor
    def _parse_divisor(self) -> float | None:
        try:
            v = float(self.divisor_edit.text().strip().replace(",", ""))
        except ValueError:
            return None
        return v if 0 < v < 10 else None

    def _save_divisor(self) -> bool:
        v = self._parse_divisor()
        if v is None:
            self.divisor_note.setText("Enter a number like 0.16824816528350")
            self.divisor_note.setStyleSheet(f"color: {LOW};")
            return False
        if v != self.settings.divisor:
            self.settings.divisor = v
        self._update_divisor_note()
        return True

    def _update_divisor_note(self) -> None:
        self.divisor_note.setStyleSheet(f"color: {MUTED};")
        self.divisor_note.setText(f"Last changed {nice_date(self.settings.divisor_updated)}")

    # ---- folder / key
    def _pick_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Choose where to save Excel files", self.settings.save_folder,
            QFileDialog.ShowDirsOnly,
        )
        if folder:
            self.settings.save_folder = folder
            self.folder_label.setText(self.settings.save_folder)

    def _change_key(self) -> None:
        if SetupDialog(self.settings, self, first_run=False).exec_():
            key = self.settings.api_key or ""
            self.key_label.setText("••••••••" + key[-4:])

    # ---- members
    def _show_members(self) -> None:
        members = self.settings.get("constituents") or []
        when = self.settings.get("constituents_updated")
        if members:
            self.members_label.setText(
                ", ".join(members) + f"\n\nUpdated {nice_date(when)}"
            )
        else:
            self.members_label.setText("Downloaded automatically on the first refresh.")

    def _update_members(self) -> None:
        self.members_btn.setEnabled(False)
        self.members_btn.setText("Updating…")
        self._worker = Worker(get_members, None, None, True, parent=self)
        self._worker.succeeded.connect(self._members_done)
        self._worker.failed.connect(lambda e: self._members_done(None))
        self._worker.start()

    def _members_done(self, result) -> None:
        self.members_btn.setEnabled(True)
        self.members_btn.setText("Update")
        if result and result[1]:
            self.settings.set("constituents", result[0])
            self.settings.set("constituents_updated", dt.date.today().isoformat())
            self._show_members()
        else:
            self.members_label.setText(
                self.members_label.text().split("\n\n")[0]
                + "\n\nCouldn't download the list. Try again later."
            )

    def _done(self) -> None:
        if self._save_divisor():
            self.accept()
