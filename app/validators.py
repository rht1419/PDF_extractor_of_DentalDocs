import re
from pydantic import ValidationError

def validate_mobile(value: str) -> str:
    """Validates that the mobile number is exactly 10 digits, or multiple 10-digit numbers separated by comma and space."""
    # Split by comma and space, allowing for just comma or extra spaces if AI is slightly off
    parts = [p.strip() for p in value.split(',')]
    for part in parts:
        if not re.fullmatch(r"^\d{10}$", part):
             raise ValueError(f"Each mobile number must be exactly 10 digits. Invalid part: '{part}'")
    return value

def validate_pcb_id(value: str) -> str:
    """Validates PCB ID format (example pattern, adjust as needed)."""
    # Example: PCB-12345 or similar. Adjust regex based on actual PCB ID format.
    # For now, just ensuring it's not empty and has some length.
    if len(value) < 3:
        raise ValueError("PCB ID is too short")
    return value

def validate_date(value: str) -> str:
    """Validates date format YYYY-MM-DD."""
    if not re.fullmatch(r"^\d{4}-\d{2}-\d{2}$", value):
        raise ValueError("Date must be in YYYY-MM-DD format")
    return value
