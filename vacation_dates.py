"""Date calculations shared by vacation requests and the demo seed."""

from datetime import date, timedelta


def business_days(start: date, end: date) -> int:
    """Count Monday through Friday, including both endpoints."""
    days = (end - start).days + 1
    return sum(1 for i in range(days) if (start + timedelta(days=i)).weekday() < 5)
