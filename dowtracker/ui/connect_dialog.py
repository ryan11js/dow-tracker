"""Connect FastTrack: install the FastTrack CLI (one time) and sign in.

Sign-in uses `fasttrack login --no-browser`: the CLI gives us a link and a
code, the user opens the link with the big button, approves it in the
browser, and the CLI finishes by itself.
"""
from __future__ import annotations

from PyQt5.QtCore import QThread, QUrl, Qt, pyqtSignal
from PyQt5.QtGui import QDesktopServices, QGuiApplication, QPixmap
from PyQt5.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout,
)

from .. import fasttrack
from ..config import resource_path
from ..theme import LOW, MUTED
from .worker import Worker


class _InstallWorker(QThread):
    progress = pyqtSignal(int)
    succeeded = pyqtSignal(object)
    failed = pyqtSignal(object)

    def run(self) -> None:
        try:
            self.succeeded.emit(fasttrack.install_cli(self.progress.emit))
        except Exception as e:
            self.failed.emit(e)


class ConnectDialog(QDialog):
    def __init__(self, parent=None, reason: str = "") -> None:
        super().__init__(parent)
        self._login: fasttrack.Login | None = None
        self._link = ""
        self._threads: list[QThread] = []
        self.setWindowTitle("Connect FastTrack")
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        self.setFixedWidth(540)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 26, 28, 24)
        lay.setSpacing(14)

        head = QHBoxLayout()
        head.setSpacing(14)
        logo = QLabel()
        logo.setPixmap(QPixmap(resource_path("assets", "app_logo.png"))
                       .scaledToHeight(48, Qt.SmoothTransformation))
        head.addWidget(logo)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel("Connect FastTrack")
        title.setObjectName("Title")
        self.subtitle = QLabel(reason or "This app gets its prices from your FastTrack account.")
        self.subtitle.setObjectName("Subtitle")
        self.subtitle.setWordWrap(True)
        titles.addWidget(title)
        titles.addWidget(self.subtitle)
        head.addLayout(titles, 1)
        lay.addLayout(head)
        lay.addSpacing(4)

        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setStyleSheet("font-size: 12pt;")
        lay.addWidget(self.message)

        self.code = QLabel()
        self.code.setAlignment(Qt.AlignCenter)
        self.code.setStyleSheet("font-size: 20pt; font-weight: 600; letter-spacing: 3px;")
        self.code.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.code.hide()
        lay.addWidget(self.code)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.hide()
        lay.addWidget(self.bar)

        self.action = QPushButton()
        self.action.setObjectName("Primary")
        self.action.setMinimumHeight(52)
        self.action.clicked.connect(self._on_action)
        lay.addWidget(self.action)

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet(f"color: {MUTED}; font-size: 10pt;")
        lay.addWidget(self.status)

        btns = QHBoxLayout()
        self.copy_btn = QPushButton("Copy link")
        self.copy_btn.setObjectName("Ghost")
        self.copy_btn.setToolTip("Copies the sign-in link, if you'd rather paste it into a browser yourself.")
        self.copy_btn.clicked.connect(self._copy_link)
        self.copy_btn.hide()
        btns.addWidget(self.copy_btn)
        btns.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        btns.addWidget(cancel)
        lay.addLayout(btns)

        for b in self.findChildren(QPushButton):
            b.setCursor(Qt.PointingHandCursor)
            b.setAutoDefault(False)

        if fasttrack.find_cli():
            self._show_sign_in()
        else:
            self._show_install()

    # ------------------------------------------------------------ install
    def _show_install(self) -> None:
        self._step = "install"
        self.message.setText(
            "First, FastTrack needs to be added to this computer. This happens once and "
            "takes about a minute."
        )
        self.action.setText("Install FastTrack")
        self.action.setEnabled(True)

    def _install(self) -> None:
        self.action.setEnabled(False)
        self.action.setText("Installing…")
        self.bar.setValue(0)
        self.bar.show()
        self._set_status("Downloading FastTrack…")
        t = _InstallWorker(self)
        t.progress.connect(self._install_progress)
        t.succeeded.connect(lambda _: self._installed())
        t.failed.connect(self._install_failed)
        self._keep(t)
        t.start()

    def _install_progress(self, pct: int) -> None:
        self.bar.setValue(pct)
        if pct >= 100:
            self._set_status("Installing… (a small FastTrack window may appear)")

    def _installed(self) -> None:
        self.bar.hide()
        self._show_sign_in()

    def _install_failed(self, err: Exception) -> None:
        self.bar.hide()
        self._show_install()
        self.action.setText("Try again")
        self._set_status(str(err), error=True)

    # ------------------------------------------------------------ sign in
    def _show_sign_in(self) -> None:
        self._step = "signin"
        self.message.setText(
            "Click the button below. FastTrack opens in your web browser. Sign in there "
            "with your FastTrack email and password, then approve the connection."
        )
        self.action.setText("Getting the sign-in page ready…")
        self.action.setEnabled(False)
        self.code.hide()
        self.copy_btn.hide()
        self._set_status("")
        self._login = fasttrack.Login()
        t = Worker(self._login.start, parent=self)
        t.succeeded.connect(self._link_ready)
        t.failed.connect(self._sign_in_failed)
        self._keep(t)
        t.start()

    def _link_ready(self, result) -> None:
        link, code = result
        if not link:  # already signed in
            self.accept()
            return
        self._link = link
        self.action.setText("Open FastTrack sign-in")
        self.action.setEnabled(True)
        self.copy_btn.show()
        if code:
            self.code.setText(code)
            self.code.show()
            self.message.setText(
                "Click the button below. FastTrack opens in your web browser. Sign in there "
                "with your FastTrack email and password.\n\n"
                "Check that the FastTrack page shows this code, then approve:"
            )
        t = Worker(self._login.wait, parent=self)
        t.succeeded.connect(self._sign_in_finished)
        t.failed.connect(self._sign_in_failed)
        self._keep(t)
        t.start()

    def _open_link(self) -> None:
        QDesktopServices.openUrl(QUrl(self._link))
        self._set_status("Waiting for you to finish signing in on the FastTrack page…")

    def _copy_link(self) -> None:
        QGuiApplication.clipboard().setText(self._link)
        self._set_status("Link copied. Paste it into your web browser.")

    def _sign_in_finished(self, ok: bool) -> None:
        if ok:
            self.accept()
        elif self.isVisible():
            self._sign_in_failed(fasttrack.FastTrackError(
                "The sign-in didn't finish (it may have timed out)."))

    def _sign_in_failed(self, err: Exception) -> None:
        if not self.isVisible():
            return
        self._step = "retry"
        self.code.hide()
        self.copy_btn.hide()
        self.action.setText("Try again")
        self.action.setEnabled(True)
        self._set_status(str(err), error=True)

    # ------------------------------------------------------------ plumbing
    def _on_action(self) -> None:
        if self._step == "install":
            self._install()
        elif self._step == "retry":
            self._show_sign_in()
        elif self._link:
            self._open_link()

    def _set_status(self, text: str, error: bool = False) -> None:
        self.status.setStyleSheet(f"color: {LOW if error else MUTED}; font-size: 10pt;")
        self.status.setText(text)

    def _keep(self, t: QThread) -> None:
        self._threads = [x for x in self._threads if x.isRunning()] + [t]

    def done(self, result: int) -> None:  # accept / reject / close
        if any(isinstance(t, _InstallWorker) and t.isRunning() for t in self._threads):
            self._set_status("Please wait for the install to finish.")
            return  # the installer can't be stopped halfway
        if self._login:
            self._login.cancel()
        for t in self._threads:
            if t.isRunning():
                t.wait(3000)
        super().done(result)
