import io
import json
import stat
import unittest
import zipfile
from unittest.mock import patch

from docx import Document
from pptx import Presentation
from pptx.chart.data import ChartData
from pptx.enum.chart import XL_CHART_TYPE
from reportlab.pdfgen.canvas import Canvas
from xlsxwriter import Workbook

from src.extract import (
    MacroPresent,
    dataset,
    excel,
    extract,
    inspect_zip,
    pdf,
    plaintext,
    powerpoint,
    word,
)
from src.policy import Unsafe
from src.render import chunk_units


def archive(name, content, mode=stat.S_IFREG):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        a = zipfile.ZipInfo(name)
        a.external_attr = (mode | 0o644) << 16
        z.writestr(a, content, compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


class Readers(unittest.TestCase):
    def test_logical_rows_precision(self):
        for sep, fmt in [(",", "csv"), ("|", "psv"), ("~", "psv")]:
            data = 'id#value#comment\r\n001#3.1415926535897932384626#"first\r\nsecond"\r\n002##x'.replace(
                "#", sep
            )
            r = dataset(data.encode("utf-8-sig"), fmt)
            self.assertEqual(r.meta["delimiter"], sep)
            self.assertEqual(r.meta["rows"], 2)
            self.assertEqual(r.meta["missing_by_position"], [0, 1, 0])
            self.assertEqual(
                json.loads(r.units[0][1]),
                ["001", "3.1415926535897932384626", "first\r\nsecond"],
            )
            self.assertEqual(next(iter(chunk_units(r)))[0], "Records 1–2")

    def test_secret_boundaries(self):
        from src.policy import SECRET

        self.assertIsNone(SECRET.search(b"cash-at-risk-s-" + b"0" * 24))
        self.assertTrue(SECRET.search(b"key sk-" + b"0" * 24))

    def test_long_record(self):
        r = dataset(("a,b\n1," + "b" * 100000).encode(), "csv")
        parts = list(chunk_units(r))
        self.assertGreater(len(parts), 1)
        self.assertEqual("".join(p[1] for p in parts), r.units[0][1])

    def test_text_lines(self):
        for fmt in ("md", "txt"):
            b = b"# assumptions\r\n|test|\n\n### conclusion"
            r = plaintext(b, fmt)
            self.assertEqual(list(chunk_units(r)), [("Lines 1–4", b.decode())])

    def test_html_and_lossless_json(self):
        b = b'<script>throw 1</script><img src="https://invalid"><table><tr><td>003</td></tr></table><a href="/abc">Study</a>'
        with patch("socket.socket", side_effect=AssertionError):
            r = plaintext(b, "html")
        self.assertIn("003", str(r.units))
        self.assertIn("/abc", str(r.units))
        self.assertNotIn("throw", str(r.units))
        self.assertTrue(r.partial)
        raw = b'{"price":0.012345678901234567890}'
        self.assertEqual(plaintext(raw, "json").units[0][1].encode(), raw)

    def test_pdf_page_and_blank(self):
        b = io.BytesIO()
        c = Canvas(b)
        c.drawString(40, 710, "Annual disclosure")
        c.grid([30, 130, 230], [400, 500, 600])
        c.drawString(40, 550, "Table header")
        c.showPage()
        c.showPage()
        c.save()
        r = pdf(b.getvalue())
        self.assertIn(("Page 1", "Annual disclosure\nTable header"), r.units)
        self.assertTrue(any(label.startswith("Page 1 table") for label, _ in r.units))
        self.assertIn("Page 2: insufficient", str(r.warnings))
        self.assertTrue(r.partial)
        with patch("pdfplumber.page.Page.extract_text", return_value="bad\0glyph"):
            bad = pdf(b.getvalue())
            self.assertIn("Page 2: unreadable NUL", str(bad.warnings))
            self.assertIn("[unreadable]", bad.units[0][1])

    def test_pptx(self):
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = "Baseline"
        p = slide.placeholders[1].text_frame.add_paragraph()
        p.level = 2
        p.text = "Caution"
        slide.shapes.add_table(1, 1, 1, 1, 50000, 50000).table.cell(
            0, 0
        ).text = "123.00"
        slide.notes_slide.notes_text_frame.text = "Notes"
        chart = ChartData()
        chart.categories = ["FY"]
        chart.add_series("series one", [9.5])
        slide.shapes.add_chart(
            XL_CHART_TYPE.COLUMN_CLUSTERED, 0, 0, 400000, 400000, chart
        )
        out = io.BytesIO()
        deck.save(out)
        r = powerpoint(out.getvalue())
        self.assertEqual(r.units[0][0], "Slide 1")
        for s in [
            "Baseline",
            '"level":2',
            "Caution",
            "123.00",
            "Notes",
            "9.5",
            "FY",
            "series one",
        ]:
            self.assertIn(s, r.units[0][1])
        self.assertTrue(r.partial)

    def test_sheet(self):
        out = io.BytesIO()
        book = Workbook(out, {"in_memory": True})
        ws = book.add_worksheet("IRR")
        ws.write("A1", "Year")
        ws.write("A2", 0.10, book.add_format({"num_format": "0.00%"}))
        ws.write_formula("B2", "=A2*2", None, 0.2)
        ws.write_formula("C2", "=1", None, "")
        ws.write("D2", 20000, book.add_format({"num_format": "yyyy-mm-dd"}))
        ws.write("E2", 4, book.add_format({"num_format": "$0.00"}))
        book.add_worksheet("Audit").hide()
        book.close()
        r = excel(out.getvalue())
        self.assertEqual(r.meta["sheets"][1]["state"], "hidden")
        self.assertEqual(r.units[1][0], "IRR!A2:E2")
        self.assertEqual(r.meta["sheets"][0]["missing_cache"], 1)
        row = json.loads(r.units[1][1])
        self.assertEqual(row[1]["formula"], "=A2*2")
        self.assertEqual(row[1]["cached_unverified"], "0.2")
        self.assertEqual(
            [row[i]["display"] for i in [0, 3, 4]], ["percent", "date/time", "currency"]
        )

    def test_missing_workbook_metadata_stays_absent(self):
        raw = io.BytesIO()
        workbook = Workbook(raw, {"in_memory": True})
        workbook.add_worksheet().write("A1", 1)
        workbook.close()
        stripped = io.BytesIO()
        with zipfile.ZipFile(raw) as before, zipfile.ZipFile(stripped, "w") as after:
            for name in before.namelist():
                if name != "docProps/core.xml":
                    after.writestr(name, before.read(name))
        first = excel(stripped.getvalue())
        self.assertEqual(first.meta["properties"], {})
        self.assertEqual(first, excel(stripped.getvalue()))

    def test_docx(self):
        d = Document()
        d.add_heading("Limitations")
        d.add_table(1, 1).cell(0, 0).text = "100"
        out = io.BytesIO()
        d.save(out)
        r = word(out.getvalue())
        self.assertIn("100", r.units[1][1])
        self.assertTrue(r.partial)

    def test_zip(self):
        self.assertEqual(
            inspect_zip(archive("doc.txt", "hello"), "zip", {}).meta[
                "unique candidate"
            ],
            1,
        )
        self.assertIn(
            "nested archive omitted",
            str(inspect_zip(archive("a.zip", b"zip"), "zip", {}).units),
        )
        self.assertIn(
            "credentials.txt",
            str(inspect_zip(archive("credentials.txt", "research"), "zip", {}).units),
        )
        with self.assertRaises(MacroPresent):
            inspect_zip(archive("xl/vbaProject.bin", "x"), "xlsx", {})
        for data in [
            archive("../bad", "a"),
            archive("link", "x", stat.S_IFLNK),
            archive("bomb", "X" * 500000),
        ]:
            with self.assertRaises(Unsafe):
                extract(data, "zip", {})
