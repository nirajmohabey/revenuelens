"""Spreadsheet-safe text for exported CSVs. Keep numbers and analytical data intact."""
import csv
import unicodedata


def spreadsheet_row(values):
    for value in values:
        if isinstance(value, str) and value and (
            value[0] in '=+-@' or value[0].isspace() or unicodedata.category(value[0]) in {'Cf', 'Cc'}
        ):
            yield "'" + value
        else:
            yield value


def write_dicts(path, rows):
    if not rows:
        return
    fields = list(rows[0])
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(spreadsheet_row(fields))
        for row in rows:
            writer.writerow(spreadsheet_row(row.get(field) for field in fields))
