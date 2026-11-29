"""First-run (and "change key") dialog: paste + verify the FastTrack API key."""
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
)

from ..config import Settings, resource_path
from ..fasttrack import AuthError, FastTrackClient, FastTrackError
from ..theme import LOW
from .worker import Worker

KEY_HELP_URL = "https://app.fasttrack.net/myapi.html"


class SetupDialog(QDialog):
    def __init__(self, settings: Settings, parent=None, first_run: bool = True) -> None:
        super().__init__(parent)
        self.settings = settings
        self._worker: Worker | None = None
        self.setWindowTitle("FastTrack API key")
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setFixedWidth(500)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 26, 28, 24)
        lay.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(14)
        logo = QLabel()
        logo.setPixmap(
            QPixmap(resource_path("assets", "app_logo.png")).scaledToHeight(48, Qt.SmoothTransformation)
        )
        head.addWidget(logo)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel("Welcome" if first_run else "Change API key")
        title.setObjectName("Title")
        sub = QLabel("Paste your FastTrack API key to get started." if first_run
                     else "Paste the new FastTrack API key.")
        sub.setObjectName("Subtitle")
        titles.addWidget(title)
        titles.addWidget(sub)
        head.addLayout(titles, 1)
        lay.addLayout(head)
        lay.addSpacing(6)

        self.key_edit = QLineEdit()
        self.key_edit.setPlaceholderText("API key")
        self.key_edit.setEchoMode(QLineEdit.Password)
        self.key_edit.textChanged.connect(lambda: self.error.hide())
        self.key_edit.returnPressed.connect(self._save)
        self._toggle = QPushButton("Show")
        self._toggle.setObjectName("Ghost")
        self._toggle.setCursor(Qt.PointingHandCursor)
        self._toggle.setAutoDefault(False)
        self._toggle.clicked.connect(self._toggle_visible)
        key_row = QHBoxLayout()
        key_row.setSpacing(6)
        key_row.addWidget(self.key_edit, 1)
        key_row.addWidget(self._toggle)
        lay.addLayout(key_row)

        self.error = QLabel()
        self.error.setStyleSheet(f"color: {LOW}; font-size: 10pt;")
        self.error.setWordWrap(True)
        self.error.hide()
        lay.addWidget(self.error)

        link = QLabel(f'<a href="{KEY_HELP_URL}" style="color:#78A0FF; text-decoration:none;">'
                      "How do I get a key?</a>")
        link.setObjectName("Link")
        link.setOpenExternalLinks(True)
        link.setToolTip("Opens the FastTrack Automation Dashboard. Sign in, create an API key, "
                        "then copy it here.")
        lay.addWidget(link)
        lay.addSpacing(6)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        cancel.setAutoDefault(False)
        self.save_btn = QPushButton("Save")
        self.save_btn.setObjectName("Primary")
        self.save_btn.setMinimumWidth(140)
        self.save_btn.clicked.connect(self._save)
        for b in (cancel, self.save_btn):
            b.setCursor(Qt.PointingHandCursor)
        btns.addWidget(cancel)
        btns.addWidget(self.save_btn)
        lay.addLayout(btns)

    def _toggle_visible(self) -> None:
        hidden = self.key_edit.echoMode() == QLineEdit.Password
        self.key_edit.setEchoMode(QLineEdit.Normal if hidden else QLineEdit.Password)
        self._toggle.setText("Hide" if hidden else "Show")

    def _show_error(self, text: str) -> None:
        self.error.setText(text)
        self.error.show()

    def _save(self) -> None:
        key = self.key_edit.text().strip()
        if not key:
            self._show_error("Paste the API key first.")
            return
        self.save_btn.setEnabled(False)
        self.save_btn.setText("Checking…")
        self._worker = Worker(FastTrackClient(key).authenticate, parent=self)
        self._worker.succeeded.connect(lambda _: self._done(key))
        self._worker.failed.connect(self._failed)
        self._worker.start()

    def _done(self, key: str) -> None:
        self.settings.api_key = key
        self.accept()

    def _failed(self, err: Exception) -> None:
        self.save_btn.setEnabled(True)
        self.save_btn.setText("Save")
        if isinstance(err, AuthError):
            self._show_error("That key didn't work. Copy it again from the FastTrack dashboard.")
        elif isinstance(err, FastTrackError):
            self._show_error(str(err))
        else:
            self._show_error(f"Something went wrong: {err}")
