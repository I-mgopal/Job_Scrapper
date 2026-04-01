# output/sheets_writer.py
"""
Pushes JobPost rows to a Google Sheet using gspread.

Setup:
  1. Create a Google Cloud project
  2. Enable Sheets API + Drive API
  3. Create a Service Account → download JSON key
  4. Share your Google Sheet with the service account email
  5. Set GOOGLE_CREDS_FILE and GOOGLE_SHEET_ID in .env
"""
import os
from config.settings import (
    GOOGLE_SHEET_ID, GOOGLE_CREDS_FILE,
    WORKSHEET_NAME, REQUIRED_COLUMNS
)


def _get_sheet():
    import gspread
    from google.oauth2.service_account import Credentials

    scopes = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds  = Credentials.from_service_account_file(GOOGLE_CREDS_FILE, scopes=scopes)
    client = gspread.authorize(creds)
    wb     = client.open_by_key(GOOGLE_SHEET_ID)

    # Get or create worksheet
    try:
        ws = wb.worksheet(WORKSHEET_NAME)
    except Exception:
        ws = wb.add_worksheet(title=WORKSHEET_NAME, rows=5000, cols=25)

    return ws


def ensure_header(ws) -> None:
    """Write header row if sheet is empty."""
    if ws.row_count == 0 or not ws.row_values(1):
        ws.insert_row(REQUIRED_COLUMNS, index=1)
        # Bold the header via batch update
        try:
            ws.spreadsheet.batch_update({
                "requests": [{
                    "repeatCell": {
                        "range": {
                            "sheetId": ws.id,
                            "startRowIndex": 0, "endRowIndex": 1,
                        },
                        "cell": {
                            "userEnteredFormat": {
                                "textFormat": {"bold": True},
                                "backgroundColor": {
                                    "red": 0.2, "green": 0.4, "blue": 0.8
                                },
                            }
                        },
                        "fields": "userEnteredFormat(textFormat,backgroundColor)",
                    }
                }]
            })
        except Exception:
            pass


def append_job(job) -> bool:
    """Append one JobPost row to Google Sheets. Returns True on success."""
    if not GOOGLE_SHEET_ID or not os.path.exists(GOOGLE_CREDS_FILE):
        return False
    try:
        ws = _get_sheet()
        ensure_header(ws)
        ws.append_row(job.to_sheet_row(), value_input_option="USER_ENTERED")
        return True
    except Exception as e:
        print(f"  [Sheets] Error appending row: {e}")
        return False


def append_batch(jobs: list) -> int:
    """Append multiple JobPost rows at once (faster for bulk writes)."""
    if not GOOGLE_SHEET_ID or not os.path.exists(GOOGLE_CREDS_FILE):
        return 0
    try:
        ws   = _get_sheet()
        ensure_header(ws)
        rows = [job.to_sheet_row() for job in jobs]
        ws.append_rows(rows, value_input_option="USER_ENTERED")
        return len(rows)
    except Exception as e:
        print(f"  [Sheets] Batch error: {e}")
        return 0
