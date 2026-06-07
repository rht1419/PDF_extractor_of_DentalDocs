import asyncio
import sys
from app.sheets_service import update_google_sheet

async def test_mapping():
    # Simulate extracted data
    data = {
        "ESTABLISHMENT_NAME": "Test Clinic",
        "PHONE": "1234567890",
        "EMAIL": "test@example.com",
        "SYSTEM_OF_MEDICINE": "Allopathy"
    }
    
    # We will test against the "kpme_application" tab which maps to "KPME_APPLI"
    try:
        await update_google_sheet(data, "kpme_application")
        print("Successfully updated Google Sheet.")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_mapping())
