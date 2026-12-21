"""Bound the UCI snapshot before it reaches the workbook parser."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import urllib.request
from zipfile import ZipFile

MIB = 1024 * 1024
MAX_FILE = 64 * MIB
WORKBOOK = 'online_retail_II.xlsx'


def source_lock(root):
    lock = json.loads((root / 'data/uci-source-lock.json').read_text(encoding='utf-8'))
    if not 0 < lock['workbookBytes'] <= MAX_FILE:
        raise ValueError('Workbook size exceeds source budget')
    return lock


def copy_bounded(source, target, limit=MAX_FILE):
    total = 0
    with target.open('xb') as output:
        while chunk := source.read(min(MIB, limit - total + 1)):
            total += len(chunk)
            if total > limit:
                raise ValueError('Source byte budget exceeded')
            output.write(chunk)


def verify_file(path, expected, size=None):
    with path.open('rb') as stream:
        data = stream.read(MAX_FILE + 1)
    if not 0 < len(data) <= MAX_FILE or (size is not None and len(data) != size):
        raise ValueError(f'Unexpected file size for {path.name}')
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f'Source checksum mismatch for {path.name}')
    # Give the parser exactly the bytes that passed verification.
    return BytesIO(data)


def check_members(package, *, workbook):
    members = package.infolist()
    if not 1 <= len(members) <= (256 if workbook else 16):
        raise ValueError('Unexpected package entry count')
    total = 0
    names = set()
    for entry in members:
        total += entry.file_size
        if (entry.filename in names or entry.flag_bits & 1 or
                entry.file_size > (384 * MIB if workbook else MAX_FILE) or
                entry.file_size > 200 * max(1, entry.compress_size) or
                total > (768 * MIB if workbook else MAX_FILE)):
            raise ValueError('Duplicate, encrypted or oversized package entry')
        names.add(entry.filename)
    if workbook and not 1 <= sum(name.startswith('xl/worksheets/sheet') and name.endswith('.xml')
                                for name in names) <= 2:
        raise ValueError('Unexpected worksheet count')
    return members


def verify_workbook(path, lock):
    data = verify_file(path, lock['workbookSha256'], lock['workbookBytes'])
    with ZipFile(data) as package:
        check_members(package, workbook=True)
    data.seek(0)
    return data


def stage_snapshot(raw, url, lock):
    raw.mkdir(parents=True, exist_ok=True)
    archive = raw / 'online-retail-ii.zip'
    workbook = raw / WORKBOOK
    with TemporaryDirectory(dir=raw) as directory:
        source = archive
        if not archive.exists():
            source = Path(directory) / archive.name
            request = urllib.request.Request(url, headers={'User-Agent': 'RevenueLens/1.0 educational analysis'})
            with urllib.request.urlopen(request, timeout=120) as response:
                copy_bounded(response, source)
        with ZipFile(verify_file(source, lock['archiveSha256'])) as package:
            entries = check_members(package, workbook=False)
            matches = [item for item in entries if Path(item.filename).name == WORKBOOK]
            if len(matches) != 1 or matches[0].file_size != lock['workbookBytes']:
                raise ValueError('Expected one official workbook in UCI archive')
            extracted = Path(directory) / WORKBOOK
            with package.open(matches[0]) as stream:
                copy_bounded(stream, extracted, lock['workbookBytes'])
        verify_workbook(extracted, lock)
        if workbook.exists():
            verify_workbook(workbook, lock)
        else:
            extracted.replace(workbook)
        if source != archive:
            source.replace(archive)
    return workbook
