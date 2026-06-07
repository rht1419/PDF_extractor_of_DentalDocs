import re
import logging

logger = logging.getLogger(__name__)


def extract_pcb_data(text: str) -> dict:
    """
    Extract PCB fields from PDF plain text.
    Auto-detects Form II (Application) vs Form III (Final).
    Returns a dict with all 17 fields.
    """
    result = {
        "PCB": "",
        "PCB_CITY": "",
        "PCB_ID": "",
        "DATE": "",
        "OCCUPIER_1": "",
        "OCCUPIER_2": "",
        "MOBILE": "",
        "FAX": "",
        "EMAIL": "",
        "ADDRESS": "",
        "CLINIC_NAME_1": "",
        "CLINIC_NAME_2": "",
        "CLINIC_NAME_3": "",
        "BED_1": "",
        "BED_2": "",
        "BED_3": "",
        "TYPE_OF_HEALTH_CARE_ESTABLISHMENT": "",
    }

    if not text:
        return result

    # Auto-detect form type
    is_form2 = bool(re.search(r'Form\s+II\s*-?\s*\[', text))
    is_form3 = bool(re.search(r'Form\s+III\s*-?\s*\[', text))

    logger.info(f"Detected form type: {'Form II (Application)' if is_form2 else 'Form III (Final)' if is_form3 else 'Unknown'}")

    # --- Common extractions ---

    # PCB Board Name - look for "Pollution Control Board" line
    pcb_match = re.search(r'(.*?(?:State\s+)?Pollution\s+Control\s+Board)', text)
    if pcb_match:
        result["PCB"] = pcb_match.group(1).strip()

    # PCB_CITY - line immediately after the board name
    city_match = re.search(r'(?:State\s+)?Pollution\s+Control\s+Board\s*\n(.+)', text)
    if city_match:
        result["PCB_CITY"] = city_match.group(1).strip()

    # PCB_ID
    pcb_id_match = re.search(r'PCB\s+ID\s*:\s*(\d+)', text)
    if pcb_id_match:
        result["PCB_ID"] = pcb_id_match.group(1).strip()

    # DATE
    date_match = re.search(r'Date\s*:\s*(\d{2}/\d{2}/\d{4})', text)
    if date_match:
        result["DATE"] = date_match.group(1).strip()

    # TYPE_OF_HEALTH_CARE_ESTABLISHMENT
    type_match = re.search(r'Type\s+of\s+health\s+care\s+establishment\s*:\s*(.+)', text)
    if type_match:
        result["TYPE_OF_HEALTH_CARE_ESTABLISHMENT"] = type_match.group(1).strip()

    if is_form2:
        _extract_form2(text, result)
    else:
        _extract_form3(text, result)

    # Clean up all values
    for key in result:
        if isinstance(result[key], str):
            result[key] = result[key].strip()

    return result


def _extract_form2(text: str, result: dict):
    """Extract fields specific to Form II (Application) format."""

    # OCCUPIER_1 - Name of the Applicant
    applicant_match = re.search(r'Name\s+of\s+the\s+Applicant\s*:\s*(.+)', text)
    if applicant_match:
        result["OCCUPIER_1"] = applicant_match.group(1).strip()

    # CLINIC_NAME_1 - Name of the health care facility
    hcf_match = re.search(r'Name\s+of\s+the\s+health\s+care\s+facility\s*\(HCF\)\s*:\s*(.+)', text)
    if hcf_match:
        result["CLINIC_NAME_1"] = hcf_match.group(1).strip()

    # FAX - from "Tele No., Fax No :" line
    fax_match = re.search(r'(?:Tele\s*No\.?,?\s*)?Fax\s+No\s*:\s*(\S+)', text)
    if fax_match:
        result["FAX"] = fax_match.group(1).strip()

    # MOBILE - from "Mobile No :" line
    mobile_match = re.search(r'Mobile\s+No\s*:\s*(\S+)', text)
    if mobile_match:
        result["MOBILE"] = mobile_match.group(1).strip()

    # EMAIL
    email_match = re.search(r'Email\s*:\s*(\S+)', text)
    if email_match:
        result["EMAIL"] = email_match.group(1).strip()

    # ADDRESS - from section 4) Address field
    # Look for "Address:" after section 4
    addr_match = re.search(r'Address\s+of\s+the\s+health\s+care\s+facility.*?\n\s*Address:\s*(.+?)(?:\n\s*Taluk:|\n\s*District:)', text, re.DOTALL)
    if addr_match:
        address = addr_match.group(1).strip()
        # Clean up multi-line address
        address = re.sub(r'\s*\n\s*', ' ', address)
        result["ADDRESS"] = address
    else:
        # Fallback: try simpler pattern for address
        addr_match2 = re.search(r'Address:\s*(.+?)(?:\n\s*Taluk:)', text, re.DOTALL)
        if addr_match2:
            address = addr_match2.group(1).strip()
            address = re.sub(r'\s*\n\s*', ' ', address)
            result["ADDRESS"] = address

    # BED_1
    bed_match = re.search(r'Number\s+of\s+beds\s+of\s+HCF\s*:\s*(\d+)', text)
    if bed_match:
        result["BED_1"] = bed_match.group(1).strip()


def _extract_form3(text: str, result: dict):
    """Extract fields specific to Form III (Final) format."""

    # Find the "2. M/s." line which contains occupier, address, phones, email
    # This is a long line that spans multiple line breaks sometimes
    ms_section = re.search(
        r'2\.\s*M/s\.?\s+(.+?)(?=\n\s*3\.\s*M/s)',
        text, re.DOTALL
    )

    if ms_section:
        ms_text = ms_section.group(1)
        ms_text_single = re.sub(r'\s*\n\s*', ' ', ms_text)

        # OCCUPIER(s) - extract name(s) before "an occupier"
        occupier_match = re.search(r'^(.+?)\s+an\s+occupier', ms_text_single)
        if occupier_match:
            occupier_str = occupier_match.group(1).strip()
            # Split on " and " to get multiple occupiers
            occupiers = re.split(r'\s+and\s+', occupier_str, maxsplit=1)
            if len(occupiers) >= 1:
                result["OCCUPIER_1"] = occupiers[0].strip()
            if len(occupiers) >= 2:
                result["OCCUPIER_2"] = occupiers[1].strip()

        # EMAIL - find email pattern
        email_match = re.search(r'[\w.+-]+@[\w-]+\.[\w.]+', ms_text_single)
        if email_match:
            result["EMAIL"] = email_match.group(0).strip()

        # MOBILE numbers - find all 10-digit numbers
        phone_numbers = re.findall(r'\b(\d{10})\b', ms_text_single)
        if phone_numbers:
            result["MOBILE"] = ', '.join(phone_numbers)

        # FAX - explicit Fax label (rare in Form III)
        fax_match = re.search(r'Fax\s+No\s*:\s*(\d+)', ms_text_single)
        if fax_match:
            result["FAX"] = fax_match.group(1).strip()

    # Find "3. M/s" sections for clinic names, addresses, beds
    # There can be multiple "3. M/s" blocks
    ms3_sections = re.finditer(
        r'3\.\s*M/s\s+(.+?)(?=\n\s*\(i\)\s*Number\s+of\s+beds)',
        text, re.DOTALL
    )

    clinic_idx = 0
    for match in ms3_sections:
        ms3_text = match.group(1)
        ms3_single = re.sub(r'\s*\n\s*', ' ', ms3_text)

        # Clinic name - text before first comma or "is hereby"
        clinic_match = re.search(r'^(.+?)\s*,', ms3_single)
        if clinic_match:
            clinic_name = clinic_match.group(1).strip()
            if clinic_idx == 0:
                result["CLINIC_NAME_1"] = clinic_name
            elif clinic_idx == 1:
                result["CLINIC_NAME_2"] = clinic_name
            elif clinic_idx == 2:
                result["CLINIC_NAME_3"] = clinic_name

        # Address - text between clinic name and "is hereby"
        if clinic_idx == 0:
            addr_match = re.search(r'^.+?,\s*(.+?)\s+is\s+hereby', ms3_single)
            if addr_match:
                result["ADDRESS"] = addr_match.group(1).strip()

        clinic_idx += 1

    # BED numbers - find all "Number of beds of HCF: X"
    bed_matches = re.findall(r'Number\s+of\s+beds\s+of\s+HCF\s*:\s*(\d+)', text)
    if len(bed_matches) >= 1:
        result["BED_1"] = bed_matches[0]
    if len(bed_matches) >= 2:
        result["BED_2"] = bed_matches[1]
    if len(bed_matches) >= 3:
        result["BED_3"] = bed_matches[2]
