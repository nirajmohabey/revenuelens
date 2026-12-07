"""Validate report bindings and a real revision across the two Census workbooks."""
import hashlib
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

import openpyxl


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "powerbi"
REPORT = PROJECT / "RevenueLens.Report"
MODEL = PROJECT / "RevenueLens.SemanticModel"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def visual_fields(value):
    if isinstance(value, list):
        for item in value:
            yield from visual_fields(item)
    elif isinstance(value, dict):
        for key, child in value.items():
            if key in {"Column", "Measure"} and isinstance(child, dict):
                source = child.get("Expression", {}).get("SourceRef", {})
                if "Entity" in source and "Property" in child:
                    yield key, source["Entity"], child["Property"]
            yield from visual_fields(child)


class PowerBIRelease(unittest.TestCase):
    def test_all_report_fields_resolve_on_the_linked_model(self):
        report_link = read_json(PROJECT / "RevenueLens.pbip")["artifacts"][0]["report"]["path"]
        self.assertEqual((PROJECT / report_link).resolve(), REPORT.resolve())
        model_link = read_json(REPORT / "definition.pbir")["datasetReference"]["byPath"]["path"]
        self.assertEqual((REPORT / model_link).resolve(), MODEL.resolve())
        tables = read_json(MODEL / "model.bim")["model"]["tables"]
        fields = {
            (kind, table["name"], field["name"])
            for table in tables
            for kind, collection in (("Measure", "measures"), ("Column", "columns"))
            for field in table.get(collection, [])
        }
        pages = REPORT / "definition/pages"
        order = read_json(pages / "pages.json")["pageOrder"]
        titles = [read_json(pages / page / "page.json")["displayName"] for page in order]
        self.assertEqual([name.casefold() for name in titles], ["market overview", "sector drivers", "source detail"])
        for page in order:
            page_fields = set()
            for path in (pages / page / "visuals").glob("*/visual.json"):
                used = set(visual_fields(read_json(path)))
                self.assertFalse(used - fields, f"Unresolved fields in {path}: {used - fields}")
                page_fields.update(used)
            self.assertTrue(any(kind == "Measure" for kind, _, _ in page_fields), page)

    def test_two_workbooks_show_the_same_months_revision(self):
        snapshots = ROOT / "data/snapshots/market"
        values = []
        for file, cell in [("2026-10-15/rs2609.xlsx", "J12"), ("2026-11-17/marts_current.xlsx", "K12")]:
            workbook = openpyxl.load_workbook(snapshots / file, read_only=True, data_only=True)
            try:
                sheet = workbook["Table 1."]
                self.assertIn("Sep", sheet[f"{cell[0]}8"].value)
                values.append(sheet[cell].value)
            finally:
                workbook.close()
        self.assertEqual(values, [745021, 746637])
        self.assertEqual(values[1] - values[0], 1616)

    def test_public_download_is_a_report_with_an_imported_model(self):
        downloads = ROOT / "dist/downloads"
        with ZipFile(downloads / "RevenueLens.pbix") as report:
            members = set(report.namelist())
            self.assertIn("DataModel", members)
            self.assertGreater(report.getinfo("DataModel").file_size, 0)
            self.assertTrue(any(member.startswith("Report/") for member in members))
            self.assertIsNone(report.testzip())
        self.assertTrue((downloads / "RevenueLens-report.pdf").read_bytes().startswith(b"%PDF-"))
        release = read_json(ROOT / "artifacts/powerbi_release.json")
        expected = {"RevenueLens.pbix", "RevenueLens-report.pdf", "RevenueLens-Power-BI.zip"}
        self.assertEqual(set(release["sha256"]), expected)
        for name in sorted(expected):
            self.assertEqual(hashlib.sha256((downloads / name).read_bytes()).hexdigest(), release["sha256"][name], name)
