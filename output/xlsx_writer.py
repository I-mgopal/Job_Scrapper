# output/xlsx_writer.py
"""
Creates a fully formatted .xlsx file with:
  - Sheet 1: Jobs (all 20 columns, color-coded header, filters, frozen row)
  - Sheet 2: Summary (platform breakdown, skill frequency, hiring intent chart)
"""
from openpyxl import Workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side,
    GradientFill,
)
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.filters import AutoFilter
from collections import Counter
import os

from config.settings import REQUIRED_COLUMNS, OUTPUT_XLSX


# ── Color palette ─────────────────────────────────────
HEADER_BG    = "1A3C6E"   # dark navy
HEADER_FG    = "FFFFFF"
ALT_ROW_BG   = "EEF3FB"   # light blue-grey
WHITE        = "FFFFFF"
ACCENT_GREEN = "1E7145"
ACCENT_AMBER = "BF8F00"
ACCENT_RED   = "C00000"
BORDER_COLOR = "C9D4E8"


def _thin_border():
    s = Side(style="thin", color=BORDER_COLOR)
    return Border(left=s, right=s, top=s, bottom=s)


def _header_font():
    return Font(name="Arial", bold=True, color=HEADER_FG, size=10)


def _cell_font(bold=False):
    return Font(name="Arial", size=9, bold=bold)


# ── Column widths for each of the 20 columns ──────────
COL_WIDTHS = [
    14,  # Post ID
    28,  # Role
    22,  # Company Name
    20,  # Location
    35,  # Primary Skills
    30,  # Secondary Skills
    30,  # Must To Have
    18,  # Years of Experience
    22,  # Looking For College Students
    10,  # Intern
    20,  # Salary Package
    26,  # Email
    16,  # Phone
    18,  # Hiring Intent
    22,  # Author Name
    32,  # Author LinkedIn URL
    40,  # Post URL
    16,  # Date Posted
    20,  # Date Processed
    22,  # Keyword Matched
]

# Hiring intent colour map
INTENT_COLORS = {
    "Active Hiring": "C6EFCE",   # green
    "Referral":      "FFEB9C",   # amber
    "Exploring":     "DDEBF7",   # blue
    "Unknown":       "F2F2F2",   # grey
}


def _write_jobs_sheet(ws, jobs: list) -> None:
    """Writes the main Jobs sheet."""

    # ── Header row ────────────────────────────────────
    header_fill = PatternFill("solid", fgColor=HEADER_BG)
    for col_idx, col_name in enumerate(REQUIRED_COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.font      = _header_font()
        cell.fill      = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border    = _thin_border()

    ws.row_dimensions[1].height = 30

    # ── Data rows ─────────────────────────────────────
    for row_idx, job in enumerate(jobs, start=2):
        row_data  = job.to_sheet_row()
        is_alt    = (row_idx % 2 == 0)
        row_fill  = PatternFill("solid", fgColor=ALT_ROW_BG if is_alt else WHITE)

        # Intent-based row highlight (column 14 = Hiring Intent)
        intent = row_data[13] or "Unknown"
        intent_fill_color = INTENT_COLORS.get(intent, WHITE)

        for col_idx, value in enumerate(row_data, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.font      = _cell_font()
            cell.border    = _thin_border()
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=(col_idx in {5, 6, 7}),   # wrap skill columns
            )

            # Hiring intent column gets special colour
            if col_idx == 14:
                cell.fill = PatternFill("solid", fgColor=intent_fill_color)
                cell.font = _cell_font(bold=True)
            else:
                cell.fill = row_fill

            # Make URL columns clickable-looking (blue underline)
            if col_idx in {16, 17} and value:
                cell.font = Font(
                    name="Arial", size=9,
                    color="1155CC", underline="single"
                )

    # ── Column widths ─────────────────────────────────
    for i, width in enumerate(COL_WIDTHS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width

    # ── Freeze header + enable filters ────────────────
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(REQUIRED_COLUMNS))}1"

    # ── Table style ───────────────────────────────────
    if jobs:
        last_row = len(jobs) + 1
        last_col = get_column_letter(len(REQUIRED_COLUMNS))
        tbl = Table(
            displayName="JobsTable",
            ref=f"A1:{last_col}{last_row}",
        )
        tbl.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium9",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
        )
        ws.add_table(tbl)

    ws.sheet_view.zoomScale = 90


def _write_summary_sheet(ws, jobs: list) -> None:
    """Writes a summary / analytics sheet."""

    def section_header(row, text):
        cell = ws.cell(row=row, column=1, value=text)
        cell.font = Font(name="Arial", bold=True, size=11, color=HEADER_FG)
        cell.fill = PatternFill("solid", fgColor=HEADER_BG)
        cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=4)
        ws.row_dimensions[row].height = 20
        return row + 1

    def kv_row(row, label, value, value_color=None):
        lc = ws.cell(row=row, column=1, value=label)
        lc.font = Font(name="Arial", bold=True, size=9)
        lc.fill = PatternFill("solid", fgColor=ALT_ROW_BG)
        vc = ws.cell(row=row, column=2, value=value)
        vc.font = Font(name="Arial", size=9,
                       color=value_color or "000000")
        for c in [lc, vc]:
            c.border    = _thin_border()
            c.alignment = Alignment(vertical="center")
        return row + 1

    r = 1
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 22
    ws.column_dimensions["D"].width = 22

    # ── Overview ──────────────────────────────────────
    r = section_header(r, "📊  Overview")
    r = kv_row(r, "Total Jobs Scraped",   len(jobs))
    r = kv_row(r, "Date Generated",
               __import__("datetime").datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"))
    r += 1

    # ── By Platform ───────────────────────────────────
    r = section_header(r, "🌐  Jobs by Platform")
    platforms = Counter(j.source_platform or "unknown" for j in jobs)
    for plat, count in platforms.most_common():
        r = kv_row(r, plat.capitalize(), count)
    r += 1

    # ── By Hiring Intent ──────────────────────────────
    r = section_header(r, "🎯  Hiring Intent Breakdown")
    intents = Counter(j.hiring_intent or "Unknown" for j in jobs)
    color_map = {
        "Active Hiring": ACCENT_GREEN,
        "Referral":      ACCENT_AMBER,
        "Exploring":     "1A3C6E",
        "Unknown":       "888888",
    }
    for intent, count in intents.most_common():
        r = kv_row(r, intent, count, color_map.get(intent))
    r += 1

    # ── Top Skills ────────────────────────────────────
    r = section_header(r, "🛠️  Top Primary Skills")
    all_skills: list[str] = []
    for j in jobs:
        if j.primary_skills:
            all_skills.extend(
                [s.strip().lower() for s in j.primary_skills.split(",") if s.strip()]
            )
    for skill, count in Counter(all_skills).most_common(15):
        r = kv_row(r, skill.title(), f"{count} jobs")
    r += 1

    # ── By Keyword ────────────────────────────────────
    r = section_header(r, "🔍  Jobs by Keyword")
    keywords = Counter(j.keyword_matched or "—" for j in jobs)
    for kw, count in keywords.most_common():
        r = kv_row(r, kw, count)
    r += 1

    # ── Intern / Fresher ──────────────────────────────
    r = section_header(r, "🎓  College / Intern Signals")
    intern_count  = sum(1 for j in jobs if j.intern)
    fresher_count = sum(1 for j in jobs if j.looking_for_college_students)
    r = kv_row(r, "Internship Roles",     intern_count)
    r = kv_row(r, "Fresher / Campus Roles", fresher_count)

    ws.sheet_view.zoomScale = 95


def write_xlsx(jobs: list, output_path: str = OUTPUT_XLSX) -> str:
    """
    Creates the formatted .xlsx file.
    Returns the file path on success.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    wb = Workbook()

    # Sheet 1 — Jobs
    ws_jobs = wb.active
    ws_jobs.title = "Jobs"
    _write_jobs_sheet(ws_jobs, jobs)

    # Sheet 2 — Summary
    ws_summary = wb.create_sheet("Summary")
    _write_summary_sheet(ws_summary, jobs)

    # Sheet 3 — Column Guide
    ws_guide = wb.create_sheet("Column Guide")
    ws_guide.column_dimensions["A"].width = 30
    ws_guide.column_dimensions["B"].width = 60
    guide_rows = [
        ("Column",            "Description"),
        ("Post ID",           "Unique identifier: platform_originalID"),
        ("Role",              "Job title as extracted"),
        ("Company Name",      "Hiring company"),
        ("Location",          "City / State / Country"),
        ("Primary Skills",    "Top 3-5 core technical skills (comma-separated)"),
        ("Secondary Skills",  "Nice-to-have / additional skills"),
        ("Must To Have",      "Hard requirements stated in posting"),
        ("Years of Experience", "Required experience range"),
        ("Looking For College Students", "True if fresher/campus/0-yrs-exp mentioned"),
        ("Intern",            "True if internship/trainee role"),
        ("Salary Package",    "Compensation range if stated"),
        ("Email",             "Contact email extracted from post"),
        ("Phone",             "Contact phone extracted from post"),
        ("Hiring Intent",     "Active Hiring / Referral / Exploring / Unknown"),
        ("Author Name",       "Name of person who posted"),
        ("Author LinkedIn URL", "LinkedIn profile of poster"),
        ("Post URL",          "Direct link to the job post"),
        ("Date Posted",       "When the post was published"),
        ("Date Processed",    "When our agent scraped and processed this post"),
        ("Keyword Matched",   "Search keyword that returned this post"),
    ]
    hdr_fill = PatternFill("solid", fgColor=HEADER_BG)
    for i, (col, desc) in enumerate(guide_rows, start=1):
        c1 = ws_guide.cell(row=i, column=1, value=col)
        c2 = ws_guide.cell(row=i, column=2, value=desc)
        if i == 1:
            c1.font = c2.font = Font(name="Arial", bold=True,
                                     color=HEADER_FG, size=10)
            c1.fill = c2.fill = hdr_fill
        else:
            c1.font = Font(name="Arial", bold=True, size=9)
            c2.font = Font(name="Arial", size=9)
            if i % 2 == 0:
                c1.fill = c2.fill = PatternFill("solid", fgColor=ALT_ROW_BG)
        for c in [c1, c2]:
            c.border    = _thin_border()
            c.alignment = Alignment(vertical="center", wrap_text=True)
        ws_guide.row_dimensions[i].height = 18

    wb.save(output_path)
    print(f"[XLSX] Saved → {output_path}  ({len(jobs)} jobs)")
    return output_path
