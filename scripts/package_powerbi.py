"""Package the editable, offline Power BI project or verify the published download."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "powerbi"
DOWNLOAD = ROOT / "dist/downloads/RevenueLens-Power-BI.zip"


def project_files():
    files = [PROJECT / "README.md", PROJECT / "RevenueLens.pbip"]
    for folder in ("RevenueLens.Report", "RevenueLens.SemanticModel"):
        for path in sorted((PROJECT / folder).rglob("*")):
            relative = path.relative_to(PROJECT)
            if path.is_file() and not any(part.startswith(".") for part in relative.parts):
                files.append(path)
    for path in files:
        data = path.read_bytes()
        if path.suffix.lower() in {".md", ".pbip", ".pbir", ".pbism", ".bim", ".json", ".tmdl", ".dax"}:
            data = data.replace(b"\r\n", b"\n")
        yield path.relative_to(PROJECT).as_posix(), data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare archive members with the current project.")
    check = parser.parse_args().check
    files = dict(project_files())
    if check:
        with ZipFile(DOWNLOAD) as archive:
            if sorted(archive.namelist()) != sorted(files):
                raise SystemExit("Power BI download has stale or missing project files.")
            for name, data in files.items():
                if archive.read(name) != data:
                    raise SystemExit(f"Power BI download differs from source: {name}")
    else:
        DOWNLOAD.parent.mkdir(parents=True, exist_ok=True)
        temporary = DOWNLOAD.with_suffix(".zip.tmp")
        with ZipFile(temporary, "w") as archive:
            for name, data in files.items():
                info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data, compress_type=ZIP_DEFLATED)
        temporary.replace(DOWNLOAD)
    print(f"{'Verified' if check else 'Packaged'} {len(files)} editable Power BI project files.")


if __name__ == "__main__":
    main()
