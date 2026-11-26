# First generated candidate that passed the Homework B tests.
from datetime import datetime
import re

def nights_between(check_in: str, check_out: str) -> int:
    pattern = r"^\d{4}-\d{2}-\d{2}$"
    if not re.match(pattern, check_in) or not re.match(pattern, check_out):
        raise ValueError("Dates must be in strictly YYYY-MM-DD format")
    try:
        d_in = datetime.strptime(check_in, "%Y-%m-%d")
        d_out = datetime.strptime(check_out, "%Y-%m-%d")
    except ValueError as e:
        raise ValueError("Invalid date provided") from e
    delta = d_out - d_in
    if delta.days < 0:
        raise ValueError("Check-out date cannot be before check-in date")
    return delta.days
