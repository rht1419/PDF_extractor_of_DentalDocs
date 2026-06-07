from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
import uvicorn
import logging
from typing import List
from app.config import get_settings
from app.pdf_extractor import extract_text_from_pdf
from app.pcb_extractor import extract_pcb_data
from app.kpme_extractor import extract_kpme_data
from app.kpme_cert_extractor import extract_kpme_cert_data
from app.labour_extractor import extract_labour_data
from app.sheets_service import update_google_sheet

# Configure structured logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

settings = get_settings()

app = FastAPI(title=settings.APP_NAME)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory="app/static"), name="static")

@app.get("/")
async def read_root():
    return FileResponse("app/static/index.html")


async def process_pcb_upload(files: List[UploadFile], doc_type: str):
    """Process one or more PCB PDFs (works for both Application & Final)."""
    results = []
    for file in files:
        if file.content_type != "application/pdf":
            results.append({"file": file.filename, "status": "error", "message": "Invalid file type. Only PDF allowed."})
            continue

        try:
            logger.info(f"Processing {file.filename} as {doc_type}")
            file_content = await file.read()

            # Step 1: Extract plain text
            extracted_text = extract_text_from_pdf(file_content)
            if not extracted_text:
                results.append({"file": file.filename, "status": "error", "message": "Could not extract text from PDF."})
                continue

            # Step 1.5: Validate anchor keywords for PCB
            if "Form II" not in extracted_text and "Form III" not in extracted_text:
                results.append({"file": file.filename, "status": "error", "message": "choose correct file and then upload"})
                continue

            # Step 2: Regex extraction
            extracted_data = extract_pcb_data(extracted_text)
            logger.info(f"Extracted data from {file.filename}: {extracted_data}")

            # Step 3: Update Google Sheets
            await update_google_sheet(extracted_data, doc_type)
            results.append({"file": file.filename, "status": "success", "message": "Data extracted and sent to Google Sheets."})

        except Exception as e:
            logger.error(f"Error processing {file.filename}: {str(e)}", exc_info=True)
            results.append({"file": file.filename, "status": "error", "message": str(e)})

    return JSONResponse(content={"results": results})


@app.post("/process/pcb-application")
async def process_pcb_application(files: List[UploadFile] = File(...)):
    return await process_pcb_upload(files, "pcb_application")

@app.post("/process/pcb-final")
async def process_pcb_final(files: List[UploadFile] = File(...)):
    return await process_pcb_upload(files, "pcb_final")

async def process_kpme_upload(files: List[UploadFile], doc_type: str):
    """Process one or more KPME PDFs (works for both Application & Final)."""
    results = []
    for file in files:
        if file.content_type != "application/pdf":
            results.append({"file": file.filename, "status": "error", "message": "Invalid file type. Only PDF allowed."})
            continue

        try:
            logger.info(f"Processing {file.filename} as {doc_type}")
            file_content = await file.read()

            extracted_text = extract_text_from_pdf(file_content)
            if not extracted_text:
                results.append({"file": file.filename, "status": "error", "message": "Could not extract text from PDF."})
                continue

            # Validate anchor keywords for KPME
            if "Karnataka Private Medical Establishments" not in extracted_text and "KPME" not in extracted_text and "Establishments Details" not in extracted_text:
                results.append({"file": file.filename, "status": "error", "message": "choose correct file and then upload"})
                continue

            extracted_data = extract_kpme_data(extracted_text)
            
            await update_google_sheet(extracted_data, doc_type)
            results.append({"file": file.filename, "status": "success", "message": "Data extracted and sent to Google Sheets."})

        except Exception as e:
            logger.error(f"Error processing {file.filename}: {str(e)}", exc_info=True)
            results.append({"file": file.filename, "status": "error", "message": str(e)})

    return JSONResponse(content={"results": results})


@app.post("/process/kpme-application")
async def process_kpme_application(files: List[UploadFile] = File(...)):
    return await process_kpme_upload(files, "kpme_application")

@app.post("/process/kpme-final")
async def process_kpme_final(files: List[UploadFile] = File(...)):
    return await process_kpme_upload(files, "kpme_final")

@app.post("/process/kpme-cert")
async def process_kpme_cert(files: List[UploadFile] = File(...)):
    """Process one or more KPME Certificate PDFs."""
    results = []
    for file in files:
        if file.content_type != "application/pdf":
            results.append({"file": file.filename, "status": "error", "message": "Invalid file type. Only PDF allowed."})
            continue

        try:
            logger.info(f"Processing {file.filename} as kpme_cert")
            file_content = await file.read()

            extracted_text = extract_text_from_pdf(file_content)
            if not extracted_text:
                results.append({"file": file.filename, "status": "error", "message": "Could not extract text from PDF."})
                continue

            # Validate anchor keywords for KPME Cert
            if "CERTIFICATE OF REGISTRATION" not in extracted_text:
                results.append({"file": file.filename, "status": "error", "message": "choose correct file and then upload"})
                continue

            extracted_data = extract_kpme_cert_data(extracted_text)
            logger.info(f"Extracted data from {file.filename}: {extracted_data}")

            await update_google_sheet(extracted_data, "kpme_cert")
            results.append({"file": file.filename, "status": "success", "message": "Data extracted and sent to Google Sheets."})

        except Exception as e:
            logger.error(f"Error processing {file.filename}: {str(e)}", exc_info=True)
            results.append({"file": file.filename, "status": "error", "message": str(e)})

    return JSONResponse(content={"results": results})

@app.post("/process/labour")
async def process_labour(files: List[UploadFile] = File(...)):
    """Process one or more Labour Registration PDFs."""
    results = []
    for file in files:
        if file.content_type != "application/pdf":
            results.append({"file": file.filename, "status": "error", "message": "Invalid file type. Only PDF allowed."})
            continue

        try:
            logger.info(f"Processing {file.filename} as labour")
            file_content = await file.read()

            extracted_text = extract_text_from_pdf(file_content)
            if not extracted_text:
                results.append({"file": file.filename, "status": "error", "message": "Could not extract text from PDF."})
                continue

            # Validate anchor keywords for Labour
            if "DEPARTMENT OF LABOUR" not in extracted_text and ("REGISTRATION CERTIFICATE OF ESTABLISHMENT" not in extracted_text and "Karnataka Shops and Commercial Establishments" not in extracted_text):
                results.append({"file": file.filename, "status": "error", "message": "choose correct file and then upload"})
                continue

            extracted_data = extract_labour_data(extracted_text)
            logger.info(f"Extracted data from {file.filename}: {extracted_data}")

            await update_google_sheet(extracted_data, "labour")
            results.append({"file": file.filename, "status": "success", "message": "Data extracted and sent to Google Sheets."})

        except Exception as e:
            logger.error(f"Error processing {file.filename}: {str(e)}", exc_info=True)
            results.append({"file": file.filename, "status": "error", "message": str(e)})

    return JSONResponse(content={"results": results})


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
