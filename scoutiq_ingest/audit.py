"""Profile CSV rows without guessing that blanks are zero."""

from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation


def value_type(value):
    if not value or not value.strip():
        return "missing"
    try:
        int(value)
        return "integer"
    except ValueError:
        pass
    try:
        if Decimal(value).is_finite():
            return "decimal"
    except InvalidOperation:
        pass
    try:
        date.fromisoformat(value)
        return "date"
    except ValueError:
        return "text"


def describe(rows, key):
    columns = list(rows[0]) if rows else []
    counts = Counter(tuple(row[column] for column in key) for row in rows)
    exact = Counter(tuple(row[column] for column in columns) for row in rows)
    return {
        "rows": len(rows),
        "columns": {column: dict(Counter(value_type(row[column]) for row in rows))
                    for column in columns},
        "duplicate_keys": sum(count - 1 for count in counts.values()),
        "duplicate_rows": sum(count - 1 for count in exact.values()),
    }
