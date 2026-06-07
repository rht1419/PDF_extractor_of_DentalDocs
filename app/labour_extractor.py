import re
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


def extract_labour_data(text: str) -> dict:
    """
    Extract Labour Registration Certificate fields from PDF text.
    Handles multi-line fields (Name, Address, Email), different Circle formats,
    and extracts the latest validity/expiry date.
    
    Fields: REGISTRATION_NO, ESTABLISHMENT_NAME, VALID_UPTO, CIRCLE, 
            OWNER_NAME, LABOUR_ADDRESS, PHONE, EMAIL, NATURE_OF_BUSINESS
    """
    result = {
        "REGISTRATION_NO": "",
        "ESTABLISHMENT_NAME": "",
        "VALID_UPTO": "",
        "CIRCLE": "",
        "OWNER_NAME": "",
        "LABOUR_ADDRESS": "",
        "PHONE": "",
        "EMAIL": "",
        "NATURE_OF_BUSINESS": "",
    }

    if not text:
        return result

    # To handle multi-line matching more easily, create a single-line version
    # where lines are joined by spaces, while preserving the original for line-based logic.
    single_line = re.sub(r'\s*\n\s*', ' ', text)
    lines = [line.strip() for line in text.split('\n') if line.strip()]

    # --- REGISTRATION_NO ---
    # Usually in the format 10/100/CE/0139/2019 or similar
    reg_match = re.search(r'([A-Z0-9]+/[A-Z0-9]+/[A-Z]+/\d+/\d{4})', text)
    if reg_match:
        result["REGISTRATION_NO"] = reg_match.group(1).strip()

    # --- VALID_UPTO ---
    # Can be strictly "valid upto DD-MM-YYYY" or in a renewal table
    # We find all DD-MM-YYYY dates that could represent an expiry date and take the latest one.
    # Look for "valid upto <DATE>" or "Date of expiry\n<DATE>"
    all_dates = []
    
    # 1. Look for explicit "valid upto"
    valid_matches = re.finditer(r'valid\s+upto\s+(\d{2}-\d{2}-\d{4})', single_line, re.IGNORECASE)
    for m in valid_matches:
        all_dates.append(m.group(1))

    # 2. Look for renewal table format (Date of expiry usually has dates like 31-12-2028 below it)
    # Just grab all dates that end in a typical expiry year (e.g., 2023, 2028, 2030)
    # A safer approach is to find all dates after "Date of expiry"
    expiry_match = re.search(r'Date of expiry\s*\n\s*.*?\n\s*(\d{2}-\d{2}-\d{4})', text, re.IGNORECASE)
    if expiry_match:
        all_dates.append(expiry_match.group(1))
        
    # Also just grab all dates in the document and assume the latest one that is Dec 31st 
    # (labour certs often expire on Dec 31) is the expiry date, or just take the maximum date.
    general_dates = re.findall(r'(\d{2}-\d{2}-\d{4})', text)
    
    parsed_dates = []
    for d_str in set(all_dates + general_dates):
        try:
            d_obj = datetime.strptime(d_str, "%d-%m-%Y")
            # Usually labour certs expire years in the future. Just collect valid dates.
            parsed_dates.append(d_obj)
        except ValueError:
            pass

    if parsed_dates:
        # Find the latest date
        latest_date = max(parsed_dates)
        result["VALID_UPTO"] = latest_date.strftime("%d-%m-%Y")

    # --- CIRCLE ---
    # "10th circle", "Circle 49", "Circle\n15"
    circle_match = re.search(r'(?:Senior\s+Labour\s+Inspector\s*-?\s*)?(Circle\s*\n?\s*\d+|\d+(?:st|nd|rd|th)\s*circle)', text, re.IGNORECASE)
    if circle_match:
        circle_val = circle_match.group(1).replace('\n', ' ').strip()
        result["CIRCLE"] = circle_val

    # Structure usually goes:
    # 1. Reg No line (handled)
    # 2. Establishment Name (can split lines)
    # 3. Email
    # 4. Phone
    # 5. Male count
    # 6. Female count
    # 7. Total count
    # 8. Owner Name
    # 9. Nature of business (can split lines)
    # 10. Address (can split lines)

    # Let's find the anchors based on the known format in the samples
    
    # --- PHONE ---
    # 10 digit number block (standalone line usually)
    phone_match = re.search(r'\n\s*(\d{10})\s*\n', text)
    if phone_match:
        result["PHONE"] = phone_match.group(1).strip()
    
    # --- EMAIL ---
    # contains @
    for i, line in enumerate(lines):
        if '@' in line:
            email_cand = line
            if i + 1 < len(lines) and not (' ' in lines[i+1]) and not re.match(r'^\d+$', lines[i+1]):
                email_cand += lines[i+1]
            if re.match(r'^\S+@\S+\.\S+$', email_cand, re.IGNORECASE):
                result["EMAIL"] = email_cand
                break

    # The narrative sentence at the bottom is very reliable for Establishment Name
    cert_match = re.search(r'certified\s+that\s+the\s+(.+?)\s+has\s+been\s+Registered', single_line, re.IGNORECASE)
    if cert_match:
        result["ESTABLISHMENT_NAME"] = cert_match.group(1).strip()

    # To find Owner, Nature of Business, and Address, we anchor on the Registration No.
    # The values always appear sequentially after the Reg No:
    # 1. Registration No (found)
    # 2. Establishment Name (already found via narrative, but appears here too)
    # 3. Owner Name
    # 4. Nature of Business
    # 5. Address
    # This block ends when we hit headers like "Telephone", "Number of Persons", etc.
    
    # To find Owner, Nature of Business, and Address, we need to handle TWO radically different layouts:
    # Type 1 (e.g. LAB1.pdf): Labels and values are interleaved.
    #   Reg No Value -> Est Name Value -> Owner Value -> Nature Value -> Address Value -> Telephone LABEL -> ...
    # Type 2 (e.g. labour.pdf): All labels top, all values bottom.
    #   Telephone LABEL -> ... -> Reg No Value -> Est Name -> Phone Value -> Email Value -> Counts -> Owner -> Nature -> Address -> Narrative
    
    reg_val_idx = -1
    for i, line in enumerate(lines):
        if result["REGISTRATION_NO"] and result["REGISTRATION_NO"] in line:
            reg_val_idx = i
            break
            
    tel_label_idx = -1
    for i, line in enumerate(lines):
        if "Telephone" in line or "Mobile No" in line:
            tel_label_idx = i
            break
            
    narrative_idx = -1
    for i, line in enumerate(lines):
        if "It is hereby certified" in line:
            narrative_idx = i
            break

    block_lines = []
    
    if reg_val_idx != -1:
        if tel_label_idx > reg_val_idx:
            # Type 1: Values are interleaved. The block is right after Reg No and before Telephone Label
            # Skip Reg No line itself
            est_name_lower = result["ESTABLISHMENT_NAME"].lower() if result["ESTABLISHMENT_NAME"] else ""
            
            # Collect lines before the next header section
            raw_block = []
            for line in lines[reg_val_idx+1:tel_label_idx]:
                if line.strip() == ':' or re.match(r'^\d+$', line.strip()):
                    continue
                raw_block.append(line.strip())
                
            # raw_block has [Est Name, Owner, Nature, Address]
            # Skip Est Name
            owner_start = 0
            for i in range(min(3, len(raw_block))):
                if raw_block[i].lower() in est_name_lower:
                    owner_start = i + 1
                    
            block_lines = raw_block[owner_start:]
            
        else:
            # Type 2: All values bottom. The block is right before the narrative.
            # It comes after Phone, Email, and raw numbers (Male/Female counts)
            phone_val_idx = -1
            if result["PHONE"]:
                for i, line in enumerate(lines):
                    if result["PHONE"] in line:
                        phone_val_idx = i
                        break
                        
            email_val_idx = -1
            if result["EMAIL"]:
                for i, line in enumerate(lines):
                    if result["EMAIL"].startswith(line.strip()):
                        email_val_idx = i
                        break
                        
            start_search_idx = max(reg_val_idx, phone_val_idx, email_val_idx)
            if start_search_idx != -1 and narrative_idx != -1:
                # Iterate from start_search_idx to narrative_idx, skip trailing email parts and pure numbers
                for i in range(start_search_idx + 1, narrative_idx):
                    line_str = lines[i].strip()
                    if not line_str or line_str == ':':
                        continue
                    if result["EMAIL"] and line_str in result["EMAIL"]: # skip wrapped email
                        continue
                    if re.match(r'^\d{1,3}$', line_str): # skip employee counts
                        continue
                    block_lines.append(line_str)

    # Now we have block_lines = [Owner, Nature, Address...] for BOTH types
    if block_lines:
        result["OWNER_NAME"] = block_lines[0].strip()
        
        # Address starts with typical features like "#", "no", "road", ","
        addr_start_idx = 1
        for i in range(1, len(block_lines)):
            line_lower = block_lines[i].lower()
            if ',' in line_lower or any(kw in line_lower for kw in ['no.', 'no ', '#', 'road', 'bangalore']):
                addr_start_idx = i
                break
                
        nature_lines = block_lines[1:addr_start_idx]
        address_lines = block_lines[addr_start_idx:]
        
        if not nature_lines and address_lines:
            nature_lines = [block_lines[1]] if len(block_lines) > 1 else []
            address_lines = block_lines[2:] if len(block_lines) > 2 else []
            
        if nature_lines:
            result["NATURE_OF_BUSINESS"] = " ".join(nature_lines).strip()
            
        if address_lines:
            raw_addr = " ".join(address_lines)
            raw_addr = re.sub(r'\s{2,}', ' ', raw_addr)
            raw_addr = re.sub(r',\s*,', ',', raw_addr)
            result["LABOUR_ADDRESS"] = raw_addr.strip()

    # Clean up fields
    for key in result:
        result[key] = result[key].strip()

    return result
