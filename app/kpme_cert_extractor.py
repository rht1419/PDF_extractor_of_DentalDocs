import re
import logging

logger = logging.getLogger(__name__)


def extract_kpme_cert_data(text: str) -> dict:
    """
    Extract KPME Certificate fields from PDF plain text.
    The certificate is a single-page document with a fixed narrative structure:
    
    "This is to certify that <CLINIC_NAME> located at <ADDRESS> owned by <OWNER_NAME>
     has been granted registration ... as a <ESTABLISHMENT_TYPE> under <SYSTEM_OF_MEDICINE>
     system of medicine."
    
    Followed by: Reg No, Date of Issue, Valid Till, Place
    
    Returns a dict with all 9 fields.
    """
    result = {
        "REGION": "",
        "CLINIC_NAME": "",
        "ADDRESS": "",
        "OWNER_NAME": "",
        "CERT_NO": "",
        "VALID_TILL": "",
        "SYSTEM_OF_MEDICINE": "",
        "ESTABLISHMENT_TYPE": "",
        "DATE_OF_ISSUE": "",
    }

    if not text:
        return result

    # Normalize multi-line text into single line for parsing the narrative
    # (some PDFs break the sentence across many lines)
    single_line = re.sub(r'\s*\n\s*', ' ', text)

    # --- REGION ---
    # Line 5 in the original text (after "District Registration and Grievance Redressal Authority")
    region_match = re.search(
        r'District\s+Registration\s+and\s+Grievance\s+Redressal\s+Authority\s*\n\s*(.+?)\s*\n',
        text
    )
    if region_match:
        result["REGION"] = region_match.group(1).strip()

    # --- CLINIC_NAME ---
    # "certify that <CLINIC_NAME> located at"
    clinic_match = re.search(
        r'certify\s+that\s+(.+?)\s+located\s+at',
        single_line
    )
    if clinic_match:
        result["CLINIC_NAME"] = clinic_match.group(1).strip()

    # --- ADDRESS ---
    # "located at <ADDRESS> owned by"
    addr_match = re.search(
        r'located\s+at\s+(.+?)\s+owned\s+by',
        single_line
    )
    if addr_match:
        address = addr_match.group(1).strip()
        # Clean up extra spaces
        address = re.sub(r'\s{2,}', ' ', address)
        result["ADDRESS"] = address

    # --- OWNER_NAME ---
    # "owned by <OWNER_NAME> has been granted"
    owner_match = re.search(
        r'owned\s+by\s+(.+?)\s+has\s+been\s+granted',
        single_line
    )
    if owner_match:
        owner = owner_match.group(1).strip()
        owner = re.sub(r'\s{2,}', ' ', owner)
        result["OWNER_NAME"] = owner

    # --- ESTABLISHMENT_TYPE ---
    # "as a <ESTABLISHMENT_TYPE> under"
    est_match = re.search(
        r'as\s+a\s+(.+?)\s+under\s+(\w+)\s+system\s+of\s+medicine',
        single_line
    )
    if est_match:
        result["ESTABLISHMENT_TYPE"] = est_match.group(1).strip()
        result["SYSTEM_OF_MEDICINE"] = est_match.group(2).strip()

    # --- CERT_NO, DATE_OF_ISSUE, VALID_TILL ---
    # These appear as label-value pairs:
    # "Reg No:" / "Date of Issue:" / "Valid Till:" / "Place:"
    # Followed by their values on subsequent lines

    # Find the block with Reg No, Date of Issue, Valid Till, Place
    # Values appear after all 4 labels, in the same order
    reg_block = re.search(
        r'Reg\s+No\s*:\s*\n?\s*'
        r'Date\s+of\s+Issue\s*:\s*\n?\s*'
        r'Valid\s+Till\s*:\s*\n?\s*'
        r'Place\s*:\s*\n?\s*'
        r'(.+?)\n\s*'   # Reg No value
        r'(.+?)\n\s*'   # Date of Issue value
        r'(.+?)\n\s*'   # Valid Till value
        r'(.+?)\n',     # Place value
        text
    )

    if reg_block:
        result["CERT_NO"] = reg_block.group(1).strip()
        result["DATE_OF_ISSUE"] = reg_block.group(2).strip()
        result["VALID_TILL"] = reg_block.group(3).strip()
        # Place is already captured as REGION above

    # Clean up all values
    for key in result:
        if isinstance(result[key], str):
            result[key] = result[key].strip()

    return result
