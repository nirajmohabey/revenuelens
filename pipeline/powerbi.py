"""Embed the two frozen Census releases in RevenueLens's offline import model."""
import argparse
import base64
import gzip
import io
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

import openpyxl

from pipeline import market


ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / 'powerbi/RevenueLens.SemanticModel/model.bim'
ARCHIVE_DATE = '2026-10-15'
ARCHIVE_NAME = 'rs2609.xlsx'
ARCHIVE_SHA256 = '56629b17222b0b1f20c34efccda92bc5679091b2bf5048f8e05b7e79e38ca306'
COLUMNS = {
    'Period': ('Month', 'Month start'),
    'Sector': ('Sector ID', 'Sector', 'Series type'),
    'Adjustment': ('Basis',),
    'Release': ('Vintage', 'Data through', 'Latest month start'),
    'Observation': ('Point key', 'Release key', 'Month key', 'Sector key', 'Basis key', 'Level',
                    'Observed state', 'Estimate flag', 'Source file', 'Source sheet', 'Source cell',
                    'Reported low', 'Reported high', 'Reported rate'),
}


def archived_rows():
    path = ROOT / 'data/snapshots/market' / ARCHIVE_DATE / ARCHIVE_NAME
    if market.sha(path) != ARCHIVE_SHA256:
        raise ValueError(f'Archived Census source checksum mismatch: {path.name}')
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        rows = list(workbook['Table 1.'].values)
    finally:
        workbook.close()
    if not any('October 15, 2026' in str(row[0]) for row in rows):
        raise ValueError('Unexpected archive release date')
    months = ['2026-09', '2026-08', '2026-07', '2025-09', '2025-08']
    for sector, (row, values) in market.find_release_rows(rows, 10).items():
        if sector not in market.BY_ID:
            continue
        for basis, first_column in [('SA', 10), ('NSA', 5)]:
            for offset, month in enumerate(months):
                column = first_column + offset
                coordinate = openpyxl.utils.get_column_letter(column) + str(row)
                amount, state = market.numeric(values[column - 1])
                flag = rows[8][column - 1]
                status = {'(a)': 'advance', '(p)': 'preliminary', '(r)': 'revised',
                          None: 'comparison'}[flag]
                yield [ARCHIVE_DATE, month, sector, basis, amount, state, status,
                       ARCHIVE_NAME, 'Table 1.', coordinate, None, None, None]


def current_rows(snapshot):
    """Check each exported amount and missing token against its exact workbook cell."""
    vintage = snapshot['meta']['releaseDate']
    files = {item['id']: item for item in snapshot['meta']['files']}
    lock = json.loads((ROOT / 'data/market-source-lock.json').read_text(encoding='utf-8'))
    if vintage != lock['releaseVintage'] or not all(c['passed'] for c in snapshot['quality']['checks']):
        raise ValueError('Expected the validated, locked RevenueLens market snapshot')
    months = set(snapshot['periods'])
    months.update(market.month_before(month, 12) for month in snapshot['periods'])
    expected = {f'{sector}|{month}' for sector in market.BY_ID for month in months}
    if (snapshot['categories'] != market.CATEGORIES or set(snapshot['points']) != expected
            or snapshot['meta']['latestMonth'] != market.LATEST):
        raise ValueError('Market export is missing expected series or months for the frozen release')
    books = {}
    try:
        for source in ['marts', 'mrts', 'release']:
            name = files[source]['name']
            path = ROOT / 'data/snapshots/market' / vintage / name
            if market.sha(path) != lock['files'][name]:
                raise ValueError(f'Current-vintage source checksum mismatch: {name}')
            if source == 'release':
                headline = market.headline_uncertainty(path)
            else:
                books[source] = openpyxl.load_workbook(path, data_only=True)
        latest = snapshot['meta']['latestMonth']
        for point_key, point in snapshot['points'].items():
            if point_key != f"{point['category']}|{point['month']}" or point['vintage'] != vintage:
                raise ValueError('Unexpected observation identity or vintage')
            for basis in ('SA', 'NSA'):
                key = basis.lower()
                ref = point['source'][key]
                coordinate = f"{ref['column']}{ref['row']}"
                cell = books[ref['file']][ref['sheet']][coordinate]
                amount, state = market.numeric(cell.value)
                if (amount, state) != (point[key], point['valueStatus'][key]):
                    raise ValueError(f'Export/source mismatch at {ref["file"]}/{ref["sheet"]}!{coordinate}')
                lower = upper = published = None
                if (point['month'], point['category'], basis) == (latest, 'total', 'SA'):
                    if point['reported'] != headline or headline['confidenceLevel'] != 0.90:
                        raise ValueError('Headline sampling interval differs from the frozen release')
                    lower, upper = (round(bound / 100, 8) for bound in headline['momInterval'])
                    published = headline['momPct'] / 100
                yield [vintage, point['month'], point['category'], basis, amount, state,
                       point['status'], files[ref['file']]['name'], ref['sheet'], coordinate,
                       lower, upper, published]
    finally:
        for workbook in books.values():
            workbook.close()


def model_rows(snapshot):
    observations = sorted([*current_rows(snapshot), *archived_rows()])
    months = sorted({row[1] for row in observations})
    sectors = [[s['id'], s['shortName'], 'Sector' if s['additive'] else 'Market total']
               for s in snapshot['categories']]
    data = {
        'Period': [[month, month + '-01'] for month in months],
        'Sector': sectors,
        'Adjustment': [['SA'], ['NSA']],
        'Release': [[ARCHIVE_DATE, '2026-09', '2026-09-01'],
                    [snapshot['meta']['releaseDate'], snapshot['meta']['latestMonth'],
                     snapshot['meta']['latestMonth'] + '-01']],
        'Observation': [['|'.join(row[:4]), *row] for row in observations],
    }
    if len({row[0] for row in data['Observation']}) != len(observations):
        raise ValueError('Duplicate release/month/sector/adjustment observation')
    return data


def encode_rows(rows):
    raw = json.dumps(rows, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
    stream = io.BytesIO()
    with gzip.GzipFile(fileobj=stream, mode='wb', mtime=0, filename='') as zipped:
        zipped.write(raw)
    return base64.b64encode(stream.getvalue()).decode('ascii')


def render_partition(columns, encoded):
    names = '{' + ', '.join(json.dumps(c['sourceColumn']) for c in columns) + '}'
    types = {'string': 'type text', 'int64': 'Int64.Type', 'double': 'type number',
             'dateTime': 'type date'}
    casts = ', '.join('{' + json.dumps(c['sourceColumn']) + ', ' + types[c['dataType']] + '}'
                      for c in columns)
    return [
        'let',
        f'    Payload = Binary.FromText("{encoded}", BinaryEncoding.Base64),',
        '    Rows = Json.Document(Binary.Decompress(Payload, Compression.GZip)),',
        f'    Data = Table.FromRows(Rows, {names})',
        'in',
        f'    Table.TransformColumnTypes(Data, {{{casts}}}, "en-US")',
    ]


def refresh(check=False):
    snapshot = json.loads((ROOT / 'dist/data/market.json').read_text(encoding='utf-8'))
    rows_by_table = model_rows(snapshot)
    model = json.loads(MODEL.read_text(encoding='utf-8'))
    tables = model['model']['tables']
    if {table['name'] for table in tables} != set(COLUMNS):
        raise ValueError('Power BI tables differ from the Census import contract')
    for table in tables:
        names = COLUMNS[table['name']]
        columns = table['columns']
        source_columns = [column['sourceColumn'] for column in columns]
        if set(source_columns) != set(names) or len(source_columns) != len(names):
            raise ValueError(f"Model source fields differ from the Census schema in {table['name']}")
        order = [names.index(name) for name in source_columns]
        rows = [[row[index] for index in order] for row in rows_by_table[table['name']]]
        source = table['partitions'][0]['source']
        if check:
            # Byte encodings can vary across zlib implementations. The row content and M must match.
            expression = source['expression']
            payload = re.fullmatch(r'    Payload = Binary.FromText\("([A-Za-z0-9+/=]+)", BinaryEncoding.Base64\),', expression[1])
            if not payload or expression != render_partition(columns, payload[1]):
                raise ValueError(f"Unexpected Power Query in {table['name']}")
            actual = json.loads(gzip.decompress(base64.b64decode(payload[1], validate=True)))
            if actual != rows:
                raise ValueError(f"Model data differs from sources in {table['name']}")
        else:
            source['expression'] = render_partition(columns, encode_rows(rows))
    if not check:
        content = json.dumps(model, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
        with NamedTemporaryFile(dir=MODEL.parent, suffix='.tmp', delete=False) as temporary:
            path = Path(temporary.name)
        try:
            path.write_text(content, encoding='utf-8', newline='\n')
            path.replace(MODEL)
        finally:
            path.unlink(missing_ok=True)
    print(f"{len(rows_by_table['Observation'])} observations across {len(rows_by_table['Release'])} releases.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='verify embedded data without writing')
    refresh(parser.parse_args().check)
