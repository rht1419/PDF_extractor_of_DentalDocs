
import pymupdf
import os
import glob

def extract_text_from_folder(folder_path):
    pdf_files = glob.glob(os.path.join(folder_path, "*.pdf"))
    for pdf_file in pdf_files:
        print(f"--- START {os.path.basename(pdf_file)} ---")
        try:
            doc = pymupdf.open(pdf_file)
            text = ""
            for page in doc:
                text += page.get_text() + "\n"
            print(text)
        except Exception as e:
            print(f"Error reading {pdf_file}: {e}")
        print(f"--- END {os.path.basename(pdf_file)} ---\n")

if __name__ == "__main__":
    extract_text_from_folder("lab-samples")
