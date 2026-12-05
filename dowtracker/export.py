"""Excel export (openpyxl).

Sheet 1 "Dow High-Low": the Dow high and low for each day.
Sheet 2 "FastTrack Data": the CSV the FastTrack export made, unchanged.
"""
from __future__ import annotations

import datetime as dt

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .dowdata import DayResult, parse_date, read_csv

HEADER_FILL = PatternFill("solid", fgColor="1F2A44")
HEADER_FONT = Font(bold=True, color="FFFFFF")
NOTE_FONT = Font(italic=True, color="808080")
THIN = Border(bottom=Side(style="thin", color="BFBFBF"))
NUM = "#,##0.00"
DATE_FMT = "ddd mm/dd/yyyy"


def default_filename(days: list[DayResult]) -> str:
    newest = days[0].date if days else dt.date.today().isoformat()
    return f"Dow High-Low {newest}.xlsx"


def export_workbook(days: list[DayResult], csv_text: str, path: str) -> str:
    wb = Workbook()

    # ---- Dow High-Low
    ws = wb.active
    ws.title = "Dow High-Low"
    ws.append(["Date", "Dow High", "Dow Low"])
    for d in days:
        ws.append([dt.date.fromisoformat(d.date), d.high, d.low])
    _style_header(ws, 3)
    for row in ws.iter_rows(min_row=2, max_row=len(days) + 1):
        row[0].number_format = DATE_FMT
        row[1].number_format = NUM
        row[2].number_format = NUM
    if days:
        note = ws.cell(row=len(days) + 3, column=1,
                       value=f"Sum of the 30 Dow stocks' highs (or lows) ÷ Dow divisor {days[0].divisor!r}")
        note.font = NOTE_FONT
    _widths(ws, [18, 14, 14])
    ws.freeze_panes = "A2"

    # ---- FastTrack Data (as exported)
    raw = wb.create_sheet("FastTrack Data")
    header, rows = read_csv(csv_text)
    raw.append(header)
    names = [h.strip().lower() for h in header]
    for r in rows:
        raw.append([_typed(name, value) for name, value in zip(names, r)])
    _style_header(raw, len(header))
    for row in raw.iter_rows(min_row=2):
        for cell in row:
            if isinstance(cell.value, dt.date):
                cell.number_format = "mm/dd/yyyy"
            elif isinstance(cell.value, float):
                cell.number_format = "#,##0.00##"
    _widths(raw, [12] * len(header))
    raw.freeze_panes = "A2"
    raw.auto_filter.ref = raw.dimensions

    wb.save(path)
    return path


def _typed(name: str, value: str):
    """Numbers as numbers and dates as dates, so Excel can sort and add them."""
    v = value.strip()
    if name == "date":
        iso = parse_date(v)
        return dt.date.fromisoformat(iso) if iso else v
    try:
        return float(v.replace(",", ""))
    except ValueError:
        return v


def _style_header(ws, ncols: int) -> None:
    for c in range(1, ncols + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = THIN
    ws.row_dimensions[1].height = 22


def _widths(ws, widths: list[int]) -> None:
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
