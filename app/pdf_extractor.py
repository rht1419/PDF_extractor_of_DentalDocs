import fitz  # PyMuPDF

def extract_text_from_pdf(file_content: bytes) -> str:
    """
    Extracts text from a PDF file content.
    """
    try:
        doc = fitz.open(stream=file_content, filetype="pdf")
        text = ""
        for page in doc:
            text += page.get_text()
        return text
    except Exception as e:
        print(f"Error extracting PDF: {e}")
        return ""
