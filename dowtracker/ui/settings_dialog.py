"""Settings: Dow divisor, FastTrack account, Dow member list (read-only)."""
from __future__ import annotations

import datetime as dt

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
)

from .. import fasttrack
from ..config import DEFAULT_DIVISOR, Settings
from ..theme import LOW, MUTED
from .connect_dialog import ConnectDialog
from .worker import Worker


def nice_date(iso: str | None) -> str:
    try:
        d = dt.date.fromisoformat(iso)
        return f"{d.strftime('%b')} {d.day}, {d.year}"
    except (TypeError, ValueError):
        return "never"


class SettingsDialog(QDialog):
    def __init__(self, settings: Settings, tickers: list[str], parent=None) -> None:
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

        # --- FastTrack account
        grid.addWidget(self._section("FastTrack"), row, 0, Qt.AlignVCenter | Qt.AlignLeft)
        self.account_label = QLabel("Checking…")
        self.account_label.setObjectName("Folder")
        self.account_label.setWordWrap(True)
        grid.addWidget(self.account_label, row, 1)
        self.account_btn = QPushButton("Sign in again")
        self.account_btn.setToolTip("Sign in to FastTrack again, for example with a different account.")
        self.account_btn.clicked.connect(self._sign_in_again)
        grid.addWidget(self.account_btn, row, 2)
        row += 1

        # --- Dow members (from the last FastTrack export)
        grid.addWidget(self._section("Dow stocks"), row, 0, Qt.AlignTop | Qt.AlignLeft)
        members = QLabel(
            (", ".join(tickers) if tickers else "Shown after the first refresh.")
            + "\n\nFastTrack keeps this list up to date (its \"Index-Dow Jones Industrials\" list)."
        )
        members.setObjectName("Folder")
        members.setWordWrap(True)
        grid.addWidget(members, row, 1, 1, 2)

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

        self._check_account()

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

    # ---- account
    def _check_account(self) -> None:
        if not fasttrack.find_cli():
            self.account_label.setText("Not installed yet")
            self.account_btn.setText("Set up…")
            return
        self.account_label.setText("Checking…")
        self._worker = Worker(fasttrack.signed_in_account, parent=self)
        self._worker.succeeded.connect(self._show_account)
        self._worker.failed.connect(lambda e: self.account_label.setText(f"Couldn't check: {e}"))
        self._worker.start()

    def _show_account(self, account: str | None) -> None:
        if account:
            self.account_label.setText(f"Signed in as {account}")
            self.account_btn.setText("Sign in again")
        else:
            self.account_label.setText("Not signed in")
            self.account_btn.setText("Sign in…")

    def _sign_in_again(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.wait()
        if fasttrack.find_cli() and self.account_btn.text() == "Sign in again":
            try:
                fasttrack.logout()
            except fasttrack.FastTrackError:
                pass
        ConnectDialog(self).exec_()
        self._check_account()

    def _done(self) -> None:
        if self._save_divisor():
            self.accept()

    def done(self, result: int) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.wait(5000)
        super().done(result)
