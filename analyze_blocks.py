
import pymupdf
import json

def analyze_blocks(pdf_path):
    print(f"\n--- Blocks: {pdf_path} ---")
    try:
        doc = pymupdf.open(pdf_path)
        blocks = []
        for page in doc:
            page_blocks = page.get_text("blocks")
            for b in page_blocks:
                if b[6] == 0: # text block
                    # Capture everything, sorted
                    blocks.append({
                        "x0": b[0],
                        "y0": b[1],
                        "text": b[4].strip().replace('\n', ' ')
                    })
        
        # Sort by Y (top to bottom), then X (left to right)
        blocks.sort(key=lambda b: (round(b["y0"] / 5) * 5, b["x0"]))
        
        for b in blocks:
            # Print ALL blocks to debug fully
            print(f"Y={b['y0']:.1f} | X={b['x0']:.1f} | {b['text'][:60]}")
            
    except Exception as e:
        print(e)

if __name__ == "__main__":
    analyze_blocks('lab-samples/LAB1.pdf')
