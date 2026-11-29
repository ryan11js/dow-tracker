"""Dark theme (same palette as the Heritage Capital Excel tool) + extras."""
from __future__ import annotations

from PyQt5 import QtWidgets
from PyQt5.QtGui import QColor, QPalette
from PyQt5.QtWidgets import QApplication, QProxyStyle, QStyle, QWidget

BG = "#1C1C1E"
PANEL = "#242426"
RAISED = "#2A2A2C"
TEXT = "#ECECF0"
MUTED = "#9A9AA3"
ACCENT = "#78A0FF"
HIGH = "#4CC38A"
LOW = "#FF6B6B"

TOOLTIP_DELAY_MS = 1500  # extra info only shows on a long hover


class LongHoverStyle(QProxyStyle):
    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.SH_ToolTip_WakeUpDelay:
            return TOOLTIP_DELAY_MS
        if hint == QStyle.SH_ToolTip_FallAsleepDelay:
            return 0
        return super().styleHint(hint, option, widget, returnData)


def apply_dark_palette(app: QApplication) -> None:
    p = QPalette()
    base, panel = QColor(28, 28, 30), QColor(36, 36, 38)
    text, acc = QColor(235, 235, 240), QColor(120, 160, 255)
    p.setColor(QPalette.Window, base)
    p.setColor(QPalette.WindowText, text)
    p.setColor(QPalette.Base, panel)
    p.setColor(QPalette.AlternateBase, base)
    p.setColor(QPalette.ToolTipBase, panel)
    p.setColor(QPalette.ToolTipText, text)
    p.setColor(QPalette.Text, text)
    p.setColor(QPalette.Button, panel)
    p.setColor(QPalette.ButtonText, text)
    p.setColor(QPalette.Highlight, acc)
    p.setColor(QPalette.HighlightedText, QColor(0, 0, 0))
    p.setColor(QPalette.Link, QColor(90, 160, 255))
    p.setColor(QPalette.BrightText, QColor(255, 85, 85))
    p.setColor(QPalette.PlaceholderText, QColor(130, 130, 138))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor(120, 120, 126))
    app.setPalette(p)


def stylesheet() -> str:
    return f"""
    QWidget {{
        font-family: "Segoe UI", "Inter", Arial, sans-serif;
        font-size: 11pt;
        color: {TEXT};
    }}
    QWidget#Root, QDialog {{ background: {BG}; }}
    QLabel {{ background: transparent; }}

    QFrame#Card {{
        background: {PANEL};
        border: 1px solid rgba(255,255,255,0.06);
        border-radius: 16px;
    }}
    QLabel#Title    {{ font-size: 19pt; font-weight: 600; color: #F2F2F6; }}
    QLabel#Subtitle {{ font-size: 10pt; color: {MUTED}; }}
    QLabel#Section  {{ font-size: 10pt; font-weight: 600; color: {MUTED}; }}
    QLabel#Folder   {{ font-size: 10pt; color: {MUTED}; }}
    QLabel#Footer   {{ font-size: 9pt; color: #6E6E76; }}
    QLabel#Link     {{ font-size: 10pt; }}

    QPushButton {{
        background: {RAISED};
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 10px;
        padding: 9px 16px;
        font-weight: 600;
    }}
    QPushButton:hover   {{ background: #323236; border-color: rgba(255,255,255,0.16); }}
    QPushButton:pressed {{ background: #262628; }}
    QPushButton:disabled {{ color: #77777E; }}
    QPushButton:focus {{ outline: none; }}

    QPushButton#Primary {{
        background: {ACCENT};
        color: #0F1424;
        border: none;
        border-radius: 12px;
        padding: 13px 18px;
        font-size: 12.5pt;
        font-weight: 700;
    }}
    QPushButton#Primary:hover    {{ background: #8DB0FF; }}
    QPushButton#Primary:pressed  {{ background: #6A90EE; }}
    QPushButton#Primary:disabled {{ background: #3A4466; color: #AEB8D6; }}

    QPushButton#Ghost {{
        background: transparent;
        border: none;
        padding: 4px 8px;
        color: {ACCENT};
        font-weight: 600;
    }}
    QPushButton#Ghost:hover {{ color: #A6C0FF; background: rgba(120,160,255,0.08); }}

    QPushButton#Icon {{
        background: transparent;
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 10px;
        padding: 6px;
    }}
    QPushButton#Icon:hover {{ background: #303033; }}

    QLineEdit, QPlainTextEdit {{
        background: {BG};
        border: 1px solid rgba(255,255,255,0.12);
        border-radius: 10px;
        padding: 9px 12px;
        selection-background-color: {ACCENT};
        selection-color: #000;
    }}
    QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {ACCENT}; }}

    QTableWidget {{
        background: transparent;
        border: none;
        gridline-color: transparent;
        font-size: 14pt;
        outline: none;
    }}
    QTableWidget::item {{
        border-bottom: 1px solid rgba(255,255,255,0.06);
        padding: 0 14px;
    }}
    QTableWidget::item:selected {{ background: rgba(120,160,255,0.10); color: {TEXT}; }}
    QHeaderView::section {{
        background: transparent;
        color: {MUTED};
        border: none;
        border-bottom: 1px solid rgba(255,255,255,0.10);
        padding: 6px 14px;
        font-size: 9.5pt;
        font-weight: 600;
    }}

    QToolTip {{
        background: #2E2E32;
        color: {TEXT};
        border: 1px solid rgba(255,255,255,0.12);
        padding: 6px 8px;
        font-size: 10pt;
    }}

    QMessageBox {{ background: {PANEL}; }}
    QMessageBox QLabel {{ font-size: 11pt; }}
    QMessageBox QPushButton {{ min-width: 80px; }}

    QScrollBar:vertical {{ background: transparent; width: 10px; }}
    QScrollBar::handle:vertical {{ background: #3A3A3E; border-radius: 5px; min-height: 24px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    """


def add_drop_shadow(widget: QWidget, radius=28, opacity=0.35, dx=0, dy=8) -> None:
    effect = QtWidgets.QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(radius)
    effect.setColor(QColor(0, 0, 0, int(255 * opacity)))
    effect.setOffset(dx, dy)
    widget.setGraphicsEffect(effect)


def apply(app: QApplication) -> None:
    app.setStyle(LongHoverStyle("Fusion"))
    apply_dark_palette(app)
    app.setStyleSheet(stylesheet())
