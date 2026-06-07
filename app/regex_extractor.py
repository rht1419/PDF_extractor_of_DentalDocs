
import re
import pymupdf
import logging

logger = logging.getLogger(__name__)

def get_physical_text(pdf_content):
    """
    Reconstructs text from PDF preserving physical layout (rows and columns).
    """
    try:
        doc = pymupdf.open(stream=pdf_content, filetype="pdf")
        page = doc[0]
        blocks = page.get_text("blocks")
        
        text_blocks = []
        for b in blocks:
            if b[6] == 0:
                text_blocks.append({
                    "x0": b[0],
                    "y0": b[1],
                    "x1": b[2],
                    "y1": b[3],
                    "text": b[4].strip().replace('\n', ' '),
                    "height": b[3] - b[1]
                })

        # Sort primarily by Y
        text_blocks.sort(key=lambda b: b["y0"])
        
        rows = []
        if text_blocks:
            current_row = [text_blocks[0]]
            # Use top of the block as reference
            current_y = text_blocks[0]["y0"]
            
            for b in text_blocks[1:]:
                # Lenient Y-tolerance (15px) to catch slightly misaligned columns
                if abs(b["y0"] - current_y) < 15:
                    current_row.append(b)
                else:
                    rows.append(current_row)
                    current_row = [b]
                    current_y = b["y0"]
            rows.append(current_row)

        output_lines = []
        for row in rows:
            # Sort by X inside the row
            row.sort(key=lambda b: b["x0"])
            
            # Smart Join: 
            # If large gap (> 50px), insert \t
            # Else insert space
            line_parts = []
            if row:
                line_parts.append(row[0]["text"])
                last_x1 = row[0]["x1"]
                
                for b in row[1:]:
                    gap = b["x0"] - last_x1
                    if gap > 20: 
                        line_parts.append("\t" + b["text"])
                    else:
                        line_parts.append(" " + b["text"])
                    last_x1 = b["x1"]
            
            output_lines.append("".join(line_parts))
            
        full_text = "\n".join(output_lines)
        # print("--- DEBUG: reconstructed layout (first 20 lines) ---")
        # print(full_text[:1000])
        # print("-----------------------------------")
        return full_text

    except Exception as e:
        logger.error(f"Error extracting physical text: {e}")
        return ""

def extract_labour_data(pdf_content):
    data = {"REGISTRATION_NO": "", "ESTABLISHMENT_NAME": "", "OWNER_NAME": "", "LABOUR_ADDRESS": "", "NATURE_OF_BUSINESS": "", "PHONE": "", "EMAIL": "", "VALID_UPTO": "", "CIRCLE": ""}
    
    physical_text = get_physical_text(pdf_content)
    lines = physical_text.split('\n')
    
    # Helper to clean value
    def get_val(line_text):
        if "\t" in line_text: return line_text.split("\t")[-1].strip()
        return ""

    for i, line in enumerate(lines):
        line = line.strip()
        
        # Helper to get merged text (current + next 2 lines)
        combined_text = line
        if i + 1 < len(lines): combined_text += " " + lines[i+1].strip()
        if i + 2 < len(lines): combined_text += " " + lines[i+2].strip()

        # 1. Registration No
        if not data["REGISTRATION_NO"]:
             if "Registration" in line:
                 print(f"DEBUG_REG: Checking '{combined_text}'")
             
             # Try merged first (handles wrap)
             # Regex for standard 10/100/CE format
             # Remove spaces to handle spread out digits
             clean_text = combined_text.replace(" ", "")
             match = re.search(r'\d{2}/\d{3,4}/[A-Z]{2,3}/\d{4}/\d{4}', clean_text)
             if match:
                  data["REGISTRATION_NO"] = match.group(0)
             else:
                  # Fallback: maybe split is weird
                  # Look for just the start? \d{2}/\d{3}
                  partial = re.search(r'\d{2}/\d{3,4}/[A-Z]{2,3}', clean_text)
                  if partial: data["REGISTRATION_NO"] = partial.group(0)
                  
                  # Look in original line for tokens
                  tokens = line.split()
                  for t in tokens:
                       if re.search(r'\d{2}/\d{3,4}', t):
                            data["REGISTRATION_NO"] = t.split(" ")[0]

        # 2. Establishment Name
        if "Name of the Establishment" in line or "Establishment Name" in line:
            val = get_val(line)
            if val: 
                data["ESTABLISHMENT_NAME"] = val
            # If empty or extremely short, check next line
            if (not val or len(val) < 3) and i+1 < len(lines):
                 data["ESTABLISHMENT_NAME"] = lines[i+1].strip()

        # 3. Owner Name
        if "Name of the Employer" in line or "Employer Name" in line:
            val = get_val(line)
            if val:
                data["OWNER_NAME"] = val
            if (not val or len(val) < 3) and i+1 < len(lines):
                 data["OWNER_NAME"] = lines[i+1].strip()

        # 4. Nature of Business
        if "Nature of" in line and ("Bussiness" in line or "Business" in line):
             val = get_val(line)
             if val:
                 data["NATURE_OF_BUSINESS"] = val
             if (not val or len(val) < 3) and i+1 < len(lines):
                 data["NATURE_OF_BUSINESS"] = lines[i+1].strip()

        # 5. Telephone
        if not data["PHONE"]:
            phones = re.findall(r'[6-9]\d{9}', line)
            if phones: data["PHONE"] = ", ".join(phones)

        # 6. Email
        if not data["EMAIL"]:
            emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', line)
            if emails: data["EMAIL"] = emails[0].lower()

        # 7. Valid Upto
        if "Valid Upto" in line:
             match = re.search(r'\d{2}-\d{2}-\d{4}', line)
             if match: data["VALID_UPTO"] = match.group(0)
             else:
                  val = get_val(line)
                  match = re.search(r'\d{2}-\d{2}-\d{4}', val)
                  if match: data["VALID_UPTO"] = match.group(0)

        # 8. Circle
        if "Senior Labour Inspector" in line:
             match = re.search(r'(\d+[a-z]{2}\s+Circle)', line, re.IGNORECASE)
             if match: data["CIRCLE"] = match.group(1)
             elif i+1 < len(lines):
                  match = re.search(r'(\d+[a-z]{2}\s+Circle)', lines[i+1], re.IGNORECASE)
                  if match: data["CIRCLE"] = match.group(1)

        # 9. Labour Address 
        if "Postal Address" in line:
             val = get_val(line)
             if len(val) > 4:
                  data["LABOUR_ADDRESS"] = val
             
             # Capture lines below
             addr_lines = []
             if data["LABOUR_ADDRESS"]: addr_lines.append(data["LABOUR_ADDRESS"])
             
             for j in range(i+1, min(i+6, len(lines))):
                  l_next = lines[j]
                  if "Telephone" in l_next or "Email" in l_next or "Nature of" in l_next or "Name of" in l_next:
                       break
                  addr_lines.append(l_next.strip())
             
             data["LABOUR_ADDRESS"] = ", ".join(addr_lines)

    # Cleanup artifacts
    for k, v in data.items():
         if v:
              clean = v.strip(" :")
              if k == "LABOUR_ADDRESS" and "of the Establishment" in clean:
                   clean = clean.replace("of the Establishment", "").strip(" :")
                   if clean.startswith("Address"): clean = clean[7:].strip(" :")
              data[k] = clean

    # Global Valid Upto Fallback
    if not data["VALID_UPTO"]:
         dates = re.findall(r'\d{2}-\d{2}-\d{4}', physical_text)
         valid_dates = [d for d in dates if "202" in d]
         if valid_dates: data["VALID_UPTO"] = valid_dates[-1]

    return data
