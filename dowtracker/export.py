"""Excel export (openpyxl)."""
from __future__ import annotations

import datetime as dt
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .dowdata import DayResult

HEADER_FILL = PatternFill("solid", fgColor="1F2A44")
HEADER_FONT = Font(bold=True, color="FFFFFF")
BOLD = Font(bold=True)
THIN = Border(bottom=Side(style="thin", color="BFBFBF"))
NUM = "#,##0.00"


def export_workbook(days: list[DayResult], folder: str) -> str:
    """Write the workbook into `folder` and return the full path."""
    wb = Workbook()

    # ---- Summary
    ws = wb.active
    ws.title = "Summary"
    headers = ["Date", "Dow High", "Dow Low", "Range", "Divisor"]
    ws.append(headers)
    for d in days:
        ws.append([dt.date.fromisoformat(d.date), d.high, d.low, d.range, d.divisor])
    _style_header(ws, len(headers))
    for row in ws.iter_rows(min_row=2):
        row[0].number_format = "ddd mm/dd/yyyy"
        for c in row[1:4]:
            c.number_format = NUM
        row[4].number_format = "0.00000000000000"
    _widths(ws, [18, 14, 14, 12, 20])
    ws.freeze_panes = "A2"

    # ---- Stock detail: one High/Low column pair per day (oldest -> newest)
    ds = wb.create_sheet("Stock Detail")
    ordered = sorted(days, key=lambda d: d.date)
    ds.cell(row=1, column=1, value="Ticker")
    for j, d in enumerate(ordered):
        col = 2 + j * 2
        label = dt.date.fromisoformat(d.date).strftime("%a %m/%d")
        ds.cell(row=1, column=col, value=f"{label} High")
        ds.cell(row=1, column=col + 1, value=f"{label} Low")
    _style_header(ds, 1 + 2 * len(ordered))

    tickers = sorted({t for d in ordered for t in d.stocks})
    for i, t in enumerate(tickers, start=2):
        ds.cell(row=i, column=1, value=t)
        for j, d in enumerate(ordered):
            h, l = d.stocks.get(t, [None, None])
            ds.cell(row=i, column=2 + j * 2, value=h).number_format = NUM
            ds.cell(row=i, column=3 + j * 2, value=l).number_format = NUM

    r = len(tickers) + 2
    for label, attr_h, attr_l in (("Sum", "sum_high", "sum_low"), ("÷ Divisor", "high", "low")):
        ds.cell(row=r, column=1, value=label).font = BOLD
        for j, d in enumerate(ordered):
            for k, attr in enumerate((attr_h, attr_l)):
                c = ds.cell(row=r, column=2 + j * 2 + k, value=getattr(d, attr))
                c.number_format = NUM
                c.font = BOLD
        r += 1
    _widths(ds, [10] + [15] * (2 * len(ordered)))
    ds.freeze_panes = "B2"

    newest = days[0].date if days else dt.date.today().isoformat()
    path = os.path.join(folder, f"Dow High-Low {newest}.xlsx")
    wb.save(path)
    return path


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
