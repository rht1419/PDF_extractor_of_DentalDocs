
import pymupdf

def analyze_layout(pdf_path):
    print(f"\n--- Sort Order: {pdf_path} ---")
    try:
        doc = pymupdf.open(pdf_path)
        text = ""
        for page in doc:
            # Sort=True extracts text in physical (top-down, left-to-right) order
            text += page.get_text("text", sort=True) + "\n"
        print(text)
    except Exception as e:
        print(e)
    print("--- Sort Order End ---")

if __name__ == "__main__":
    analyze_layout('lab-samples/LAB1.pdf')
