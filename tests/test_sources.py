"""Offline checks for the frozen UCI input and both CSV export paths."""
import csv
from decimal import Decimal
import hashlib
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import openpyxl

from pipeline.csv_export import spreadsheet_row, write_dicts
from pipeline.sources import WORKBOOK, copy_bounded, stage_snapshot


class SourceAcceptance(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.raw = Path(temp.name)

    def snapshot(self, sheets=1):
        book = openpyxl.Workbook()
        for _ in range(sheets - 1):
            book.create_sheet()
        data = BytesIO()
        book.save(data)
        archive = BytesIO()
        with ZipFile(archive, 'w') as package:
            package.writestr(WORKBOOK, data.getvalue())
        lock = {'archiveSha256': hashlib.sha256(archive.getvalue()).hexdigest(),
                'workbookSha256': hashlib.sha256(data.getvalue()).hexdigest(),
                'workbookBytes': len(data.getvalue())}
        return archive.getvalue(), lock

    def stage(self, archive, lock):
        with patch('pipeline.sources.urllib.request.urlopen', return_value=BytesIO(archive)):
            return stage_snapshot(self.raw, 'https://example.test/fixture.zip', lock)

    def test_verified_sources_install_and_cached_files_are_rechecked(self):
        archive, lock = self.snapshot()
        path = self.stage(archive, lock)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), lock['workbookSha256'])
        path.write_bytes(b'0' * lock['workbookBytes'])
        with self.assertRaisesRegex(ValueError, 'checksum'):
            self.stage(archive, lock)

    def test_changed_inputs_never_replace_the_baseline_or_leave_staged_files(self):
        archive, lock = self.snapshot()
        for key in ('archiveSha256', 'workbookSha256'):
            with self.assertRaisesRegex(ValueError, 'checksum'):
                self.stage(archive, {**lock, key: '0' * 64})
            self.assertEqual(list(self.raw.iterdir()), [])

    def test_size_and_sheet_limits(self):
        with self.assertRaisesRegex(ValueError, 'byte budget'):
            copy_bounded(BytesIO(b'abc'), self.raw / 'small', limit=2)
        self.assertLessEqual((self.raw / 'small').stat().st_size, 2)
        with self.assertRaisesRegex(ValueError, 'worksheet count'):
            self.stage(*self.snapshot(3))
        self.assertFalse((self.raw / WORKBOOK).exists())

    def test_csv_text_and_amounts(self):
        text = ['=label', '+label', '-label', '@label', '\tname', '\rname', '\nname',
                '\ufefflabel', ' label', '\u00a0name']
        self.assertEqual(list(spreadsheet_row(text)), ["'" + value for value in text])
        row = {'country': '-name', 'quantity': -2, 'amount': Decimal('-2.25'), 'comment': 'two, words'}
        path = self.raw / 'report.csv'
        write_dicts(path, [row])
        with path.open(encoding='utf-8', newline='') as stream:
            self.assertEqual(list(csv.reader(stream))[1], ["'-name", '-2', '-2.25', 'two, words'])
        self.assertEqual(row['country'], '-name')
