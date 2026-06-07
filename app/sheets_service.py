from google.oauth2 import service_account
from googleapiclient.discovery import build
import logging
from app.config import get_settings
from fastapi import HTTPException

logger = logging.getLogger(__name__)
settings = get_settings()

SCOPES = ['https://www.googleapis.com/auth/spreadsheets']

# Map doc_type to Google Sheet tab name
SHEET_MAP = {
    "pcb_application": "PCB_APPLI",
    "pcb_final": "PCB_FINAL",
    "kpme_application": "KPME_APPLI",
    "kpme_final": "KPME_FINAL",
    "kpme_cert": "KPME_CERT",
    "labour": "LABOUR",
}


def get_sheets_service():
    """Create and return Google Sheets API service."""
    creds = service_account.Credentials.from_service_account_file(
        settings.GOOGLE_SHEETS_CREDENTIALS_FILE, scopes=SCOPES
    )
    return build('sheets', 'v4', credentials=creds)


async def update_google_sheet(data: dict, doc_type: str):
    """Append a row of extracted data to the appropriate Google Sheet tab based on its dynamic headers."""
    try:
        service = get_sheets_service()

        sheet_name = SHEET_MAP.get(doc_type, "Sheet1")

        # Fetch the first row (headers) from the sheet to determine the current column order
        header_range = f"'{sheet_name}'!1:1"
        header_result = service.spreadsheets().values().get(
            spreadsheetId=settings.GOOGLE_SHEET_ID,
            range=header_range
        ).execute()

        headers = header_result.get('values', [[]])[0]
        
        if not headers:
            logger.warning(f"No headers found in sheet '{sheet_name}'. Appending raw values.")
            values = list(data.values())
        else:
            # Build row in the exact column order found in the Google Sheet
            values = [str(data.get(header.strip(), "")) for header in headers]

        body = {
            'values': [values]
        }

        range_name = f"'{sheet_name}'!A:A"

        result = service.spreadsheets().values().append(
            spreadsheetId=settings.GOOGLE_SHEET_ID,
            range=range_name,
            valueInputOption="USER_ENTERED",
            body=body
        ).execute()

        logger.info(f"{result.get('updates', {}).get('updatedCells', 0)} cells updated in '{sheet_name}'.")

    except Exception as e:
        logger.error(f"Google Sheets Error: {e}", exc_info=True)
        raise HTTPException(status_code=502, detail=f"Google Sheets Error: {str(e)}")
