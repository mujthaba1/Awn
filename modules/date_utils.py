from datetime import datetime, date, timezone
from zoneinfo import ZoneInfo

UAE_TIMEZONE = ZoneInfo("Asia/Dubai")


def format_display_datetime(value):

    if not value:
        return ""

    try:
        if isinstance(value, datetime):
            dt = value
        else:
            dt = datetime.fromisoformat(str(value))

        # SQLite CURRENT_TIMESTAMP produces UTC without timezone info.
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        return dt.astimezone(UAE_TIMEZONE).strftime(
            "%d/%m/%Y %H:%M"
        )

    except (ValueError, TypeError):
        return str(value)
    
def format_display_date(value):
    if not value:
        return ""

    try:
        if isinstance(value, (datetime, date)):
            return value.strftime("%d/%m/%Y")

        return datetime.fromisoformat(
            str(value)
        ).strftime("%d/%m/%Y")

    except (ValueError, TypeError):
        return str(value)
