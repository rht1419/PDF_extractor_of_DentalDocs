import re
import logging

logger = logging.getLogger(__name__)


def extract_kpme_data(text: str) -> dict:
    """
    Extract KPME Application/Final fields from PDF plain text.
    Handles variations in layout (admin on page 1 or 2, multi-line names,
    0-3 staff members, etc.)
    Returns a dict with all 22 fields.
    """
    result = {
        "ESTABLISHMENT_NAME": "",
        "ESTABLISHMENT_ADDRESS": "",
        "SYSTEM_OF_MEDICINE": "",
        "CATEGORY_NAME": "",
        "NO_OF_BEDS": "",
        "EMAIL": "",
        "PHONE": "",
        "ADMIN_NAME": "",
        "ADMIN_MOBILE": "",
        "ADMIN_EMAIL": "",
        "STAFF_1_REG_NO": "",
        "STAFF_1_NAME": "",
        "STAFF_1_QUALIFICATION": "",
        "STAFF_1_MOBILE": "",
        "STAFF_2_REG_NO": "",
        "STAFF_2_NAME": "",
        "STAFF_2_QUALIFICATION": "",
        "STAFF_2_MOBILE": "",
        "STAFF_3_REG_NO": "",
        "STAFF_3_NAME": "",
        "STAFF_3_QUALIFICATION": "",
        "STAFF_3_MOBILE": "",
    }

    if not text:
        return result

    # --- Establishment Details ---

    # ESTABLISHMENT_NAME
    name_match = re.search(r'Name\s+of\s*\n?\s*Establishment\s*:\s*\n?\s*(.+)', text)
    if not name_match:
        name_match = re.search(r'Name\s+of\s+Establishment\s*:\s*(.+)', text)
    if name_match:
        result["ESTABLISHMENT_NAME"] = name_match.group(1).strip()

    # ESTABLISHMENT_ADDRESS - can span multiple lines until "Latitude:"
    addr_match = re.search(
        r'Establiment\s*\n?\s*Address\s*:\s*\n?\s*(.+?)(?=\n\s*Latitude\s*:)',
        text, re.DOTALL
    )
    if addr_match:
        address = addr_match.group(1).strip()
        address = re.sub(r'\s*\n\s*', ' ', address)
        result["ESTABLISHMENT_ADDRESS"] = address

    # SYSTEM_OF_MEDICINE
    med_match = re.search(r'System\s+of\s*\n?\s*Medicine\s*:\s*\n?\s*(.+)', text)
    if med_match:
        result["SYSTEM_OF_MEDICINE"] = med_match.group(1).strip()

    # CATEGORY_NAME
    cat_match = re.search(r'Catagory\s*\n?\s*Name\s*:\s*\n?\s*(.+)', text)
    if cat_match:
        result["CATEGORY_NAME"] = cat_match.group(1).strip()

    # NO_OF_BEDS
    beds_match = re.search(r'No\s+of\s+beds\s*:\s*\n?\s*(\d+)', text)
    if beds_match:
        result["NO_OF_BEDS"] = beds_match.group(1).strip()

    # EMAIL (establishment email)
    email_match = re.search(r'\nEmail\s*:\s*\n?\s*(\S+@\S+)', text)
    if email_match:
        result["EMAIL"] = email_match.group(1).strip()

    # PHONE (establishment phone)
    phone_match = re.search(r'\nPhone\s*:\s*\n?\s*(\d+)', text)
    if phone_match:
        result["PHONE"] = phone_match.group(1).strip()

    # --- Administrator / Manager ---
    _extract_admin(text, result)

    # --- Staff Details ---
    _extract_staff(text, result)

    # Clean up all values
    for key in result:
        if isinstance(result[key], str):
            result[key] = result[key].strip()

    return result


def _extract_admin(text: str, result: dict):
    """
    Extract admin details. The admin value block always ends with:
    <designation_line>  (Administrator or Manager)
    Attachment Name

    Work backwards from that anchor to find name, gender, age, mobile, email.
    """
    # Find the anchor: "Administrator" or "Manager" followed by "Attachment Name" or "Name of (Establishment)"
    anchor = re.search(
        r'(Administrator|Manager)\s*\n\s*(Attachment\s+Name|Name\s+of)',
        text, re.IGNORECASE
    )
    if not anchor:
        return

    # Get text before the anchor's designation line
    before_text = text[:anchor.start()].rstrip()
    all_lines = before_text.split('\n')

    # Take last 10 lines as candidates (admin block is ~6 lines)
    candidate_lines = [l.strip() for l in all_lines[-10:] if l.strip()]

    if not candidate_lines:
        return

    # Find gender line (searching from the end)
    gender_idx = None
    for i in range(len(candidate_lines) - 1, -1, -1):
        if candidate_lines[i].lower() in ('male', 'female', 'other'):
            gender_idx = i
            break

    if gender_idx is None:
        return

    # After gender: Age (2-3 digit), Mobile (10-digit), Email (@)
    after_gender = candidate_lines[gender_idx + 1:]
    for line in after_gender:
        if re.match(r'^\d{10}$', line) and not result["ADMIN_MOBILE"]:
            result["ADMIN_MOBILE"] = line
        elif '@' in line and not result["ADMIN_EMAIL"]:
            result["ADMIN_EMAIL"] = line

    # Before gender: Name lines (skip known header keywords)
    skip_keywords = {
        'photo', 'designation', 'email id', 'mobile no', 'age', 'gender',
        'name', 'administrator or manager', 'attachment name', 'expiry date',
        'view', 'floor plans', 'establishments details',
        'category of establishment', 'contact details of the establishment',
        'contact details', 'infrastructure',
        'specialties or super specialties details',
        'specialties', 'type', 'no records found',
    }

    name_parts = []
    for line in candidate_lines[:gender_idx]:
        line_lower = line.lower()
        # Skip header keywords and page markers
        if line_lower in skip_keywords:
            continue
        if line.startswith('---') or re.match(r'^\d{1,3}$', line):
            continue
        # Skip known specialty entries like "MD Psychiatry"
        if re.match(r'^MD\s', line) and 'DR' not in line.upper():
            continue
        # Skip URLs
        if 'http' in line_lower or '.gov.' in line_lower or 'www.' in line_lower:
            continue
        # Skip date patterns like "07/07/2023, 11:30"
        if re.match(r'^\d{2}/\d{2}/\d{4}', line):
            continue
        # Skip page fractions like "1/3", "2/3"
        if re.match(r'^\d+/\d+$', line):
            continue
        # Skip lines with Area/Building/Land/Latitude/Longitude
        if any(kw in line_lower for kw in ('area(sq', 'buliding', 'land ', 'latitude', 'longitude')):
            continue
        # Skip "Home | Karnataka..." browser title lines
        if 'Home |' in line or 'Karnataka Private' in line:
            continue
        name_parts.append(line)

    if name_parts:
        result["ADMIN_NAME"] = ' '.join(name_parts)


def _extract_staff(text: str, result: dict):
    """
    Extract staff details from 'Details of Staff' section.
    Each staff member's data appears as sequential lines after the header,
    delimited by 'Medical' or 'Dental' professional type markers.
    """
    # Find the staff section - everything after the column headers
    staff_match = re.search(
        r'Details\s+of\s+Staff\s*\n'
        r'(?:Professional\s*\n)?'
        r'(?:Type\s*\n)?'
        r'(?:Registration\s*\n)?'
        r'(?:No\.\s*\n)?'
        r'(?:Name\s*\n)?'
        r'(?:Qualification\s*\n)?'
        r'(?:JobType\s*\n)?'
        r'(?:Mobile\s+No\.\s*\n)?'
        r'(?:Photo\s*\n)?'
        r'(.+)',
        text, re.DOTALL
    )

    if not staff_match:
        return

    staff_block = staff_match.group(1).strip()

    # Check for "No records Found"
    if re.search(r'No\s+records?\s+Found', staff_block[:50], re.IGNORECASE):
        return

    # Truncate at known end markers
    for marker in [r'\nInternal\s+Grievances', r'\nSurgery\s+Fee',
                   r'\nConsultation\s+Fee', r'\nDescription\s*:',
                   r'\nTreatment\s+Charges']:
        end_match = re.search(marker, staff_block)
        if end_match:
            staff_block = staff_block[:end_match.start()]

    lines = [l.strip() for l in staff_block.split('\n') if l.strip()]

    if not lines:
        return

    # Split into entries using "Medical" or "Dental" as delimiters
    staff_entries = []
    current_entry = []

    for line in lines:
        if line.lower() in ('medical', 'dental') and current_entry:
            staff_entries.append(current_entry)
            current_entry = [line]
        else:
            current_entry.append(line)

    if current_entry:
        staff_entries.append(current_entry)

    for idx, entry in enumerate(staff_entries):
        if idx >= 3:
            break
        _parse_single_staff(entry, result, idx + 1)


def _parse_single_staff(entry_lines: list, result: dict, staff_num: int):
    """Parse a single staff member's lines into the result dict."""
    if not entry_lines:
        return

    prefix = f"STAFF_{staff_num}_"

    # Skip professional type line (Medical/Dental)
    start = 0
    if entry_lines[0].lower() in ('medical', 'dental'):
        start = 1

    remaining = entry_lines[start:]
    if not remaining:
        return

    # Reg No is first line after professional type
    result[prefix + "REG_NO"] = remaining[0]

    if len(remaining) < 2:
        return

    # Mobile is the last 10-digit number
    mobile = ""
    mobile_idx = len(remaining)
    for i in range(len(remaining) - 1, 0, -1):
        if re.match(r'^\d{10}$', remaining[i]):
            mobile = remaining[i]
            mobile_idx = i
            break
    result[prefix + "MOBILE"] = mobile

    # Job type is right before mobile
    job_type_idx = mobile_idx
    job_keywords = ('fulltime', 'parttime', 'part time', 'full time',
                    'consultants', 'consultant')
    if mobile_idx > 1 and remaining[mobile_idx - 1].lower() in job_keywords:
        job_type_idx = mobile_idx - 1

    # Middle lines: between reg_no and job_type → split into name & qualification
    middle = remaining[1:job_type_idx]

    if not middle:
        return

    name_lines = []
    qual_lines = []
    in_qualification = False

    qual_keywords = (
        'bachelor', 'master', 'doctor of', 'diploma', 'bds', 'mds',
        'mbbs', 'bhms', 'bams', 'bums', 'surgery', 'medicine',
        'ayurvedic', 'homeopathy', 'physiotherapy',
        'b.sc', 'm.sc', 'ph.d', 'dnb',
    )

    for line in middle:
        line_lower = line.lower()
        if not in_qualification:
            # Check if this line IS a qualification keyword on its own (like "MD")
            # or starts a qualification phrase
            if any(kw in line_lower for kw in qual_keywords):
                in_qualification = True
                qual_lines.append(line)
            elif re.match(r'^MD\b', line) or re.match(r'^MS\b', line):
                in_qualification = True
                qual_lines.append(line)
            else:
                name_lines.append(line)
        else:
            qual_lines.append(line)

    if name_lines:
        result[prefix + "NAME"] = ' '.join(name_lines)
    if qual_lines:
        result[prefix + "QUALIFICATION"] = ' '.join(qual_lines)
