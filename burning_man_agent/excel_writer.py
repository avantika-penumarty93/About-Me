"""
Writes camps to a color-coded Excel workbook (All Camps, Top Picks, Emails Sent).
"""

from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import config
from scraper import Camp

HEADER_FILL = PatternFill("solid", fgColor="1F3864")
TOP_FILL    = PatternFill("solid", fgColor="E2EFDA")
UNKNOWN_FILL= PatternFill("solid", fgColor="FFF2CC")
YES_FILL    = PatternFill("solid", fgColor="C6EFCE")
NO_FILL     = PatternFill("solid", fgColor="FFC7CE")
THIN  = Side(border_style="thin", color="CCCCCC")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

BOOL_COLS = {"has_electricity","has_shower","has_shade","has_tent_provided","has_bed","has_meals","has_ac","has_rv_hookup","has_wifi","has_storage","has_shuttle","has_bar","work_shifts_required","accepting_members"}

FRIENDLY_HEADERS = {
    "name": "Camp Name", "profile_url": "BM Profile URL", "external_url": "Camp Website",
    "contact_email": "Contact Email", "description": "Description", "location": "Location",
    "camp_size": "Camp Size", "has_electricity": "Electricity", "has_shower": "Shower",
    "has_shade": "Shade Structure", "has_tent_provided": "Tent Provided", "has_bed": "Bed/Mattress",
    "has_meals": "Meals", "has_ac": "A/C", "has_rv_hookup": "RV Hookup", "has_wifi": "WiFi",
    "has_storage": "Storage/Locker", "has_shuttle": "Shuttle/Transport", "has_bar": "Bar/Drinks",
    "dues_per_person": "Dues/Person", "dues_for_two": "Dues for 2",
    "work_shifts_required": "Work Shifts Req?", "accepting_members": "Accepting Members?",
    "spots_available": "Spots Available", "amenity_score": "Amenity Score (0-12)",
    "budget_fit": "Budget Fit", "no_work_fit": "No-Work Fit",
    "ai_summary": "AI Summary", "unanswered_questions": "Open Questions (emailed)",
}
COLUMN_WIDTHS = {"name": 30, "profile_url": 40, "external_url": 35, "contact_email": 30, "description": 50, "location": 20, "camp_size": 15, "ai_summary": 60, "unanswered_questions": 60}


def _header_style(cell):
    cell.fill = HEADER_FILL
    cell.font = Font(bold=True, color="FFFFFF", size=11)
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    cell.border = BORDER


def _bool_cell(cell, value):
    if value is True:
        cell.value = "✓ Yes"; cell.fill = YES_FILL
    elif value is False:
        cell.value = "✗ No"; cell.fill = NO_FILL
    else:
        cell.value = "?"; cell.fill = UNKNOWN_FILL
    cell.alignment = Alignment(horizontal="center")
    cell.border = BORDER


def _write_rows(ws, camps, col_names):
    for row_idx, camp in enumerate(camps, start=2):
        is_top = camp.budget_fit == "yes" and camp.amenity_score >= 8
        for col_idx, col in enumerate(col_names, start=1):
            cell = ws.cell(row=row_idx, column=col_idx)
            val = getattr(camp, col, "")
            if col in BOOL_COLS:
                _bool_cell(cell, val)
            else:
                cell.value = val if val is not None else ""
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                cell.border = BORDER
                if is_top:
                    cell.fill = TOP_FILL


def write_excel(camps: list[Camp], emails_sent: list[dict], path: str = None):
    path = path or config.OUTPUT_EXCEL
    wb = Workbook()
    col_names = list(FRIENDLY_HEADERS.keys())

    ws1 = wb.active; ws1.title = "All Camps"; ws1.freeze_panes = "B2"
    for i, col in enumerate(col_names, 1):
        _header_style(ws1.cell(row=1, column=i, value=FRIENDLY_HEADERS[col]))
    _write_rows(ws1, camps, col_names)
    for i, col in enumerate(col_names, 1):
        ws1.column_dimensions[get_column_letter(i)].width = COLUMN_WIDTHS.get(col, 18)
    ws1.auto_filter.ref = ws1.dimensions

    top_picks = [c for c in camps if c.budget_fit in ("yes", "unknown") and c.amenity_score >= 6][:30]
    ws2 = wb.create_sheet("Top Picks"); ws2.freeze_panes = "B2"
    for i, col in enumerate(col_names, 1):
        _header_style(ws2.cell(row=1, column=i, value=FRIENDLY_HEADERS[col]))
    _write_rows(ws2, top_picks, col_names)
    for i, col in enumerate(col_names, 1):
        ws2.column_dimensions[get_column_letter(i)].width = COLUMN_WIDTHS.get(col, 18)
    ws2.auto_filter.ref = ws2.dimensions

    ws3 = wb.create_sheet("Emails Sent")
    for i, h in enumerate(["Camp Name","Email Address","Subject","Status","Questions Asked"], 1):
        _header_style(ws3.cell(row=1, column=i, value=h))
    for row_idx, e in enumerate(emails_sent, 2):
        ws3.cell(row=row_idx, column=1, value=e.get("camp_name",""))
        ws3.cell(row=row_idx, column=2, value=e.get("email",""))
        ws3.cell(row=row_idx, column=3, value=e.get("subject",""))
        ws3.cell(row=row_idx, column=4, value=e.get("status",""))
        ws3.cell(row=row_idx, column=5, value=e.get("questions",""))
    for i in range(1, 5):
        ws3.column_dimensions[get_column_letter(i)].width = 30
    ws3.column_dimensions["E"].width = 60

    wb.save(path)
    print(f"\n[excel] Saved → {path}")
    return path
