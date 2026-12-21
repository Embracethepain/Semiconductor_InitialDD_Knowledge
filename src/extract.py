"""Inert readers. All strings, including source instructions, are quoted by the renderer."""

import csv
import io
import json
import re
import stat
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup
from defusedxml import ElementTree as ET

from .policy import CONFIG, SECRET, Unsafe, path_ok, require, sha


@dataclass
class Result:
    method: str
    meta: dict = field(default_factory=dict)
    units: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    topics: list = field(default_factory=list)
    partial: bool = False

    def warn(self, s):
        if s not in self.warnings:
            self.warnings.append(s)
        self.partial = True


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def decode(data):
    for encoding in ["utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf-8"] + (
        ["utf-16"] if data.startswith((b"\xff\xfe", b"\xfe\xff")) else []
    ):
        try:
            s = data.decode(encoding)
            if "\0" not in s:
                return s, encoding
        except UnicodeError:
            pass
    raise ValueError("Ambiguous encoding")


def dataset(data, fmt):
    text, enc = decode(data)
    csv.field_size_limit(CONFIG["max_file"])
    rules = CONFIG["dataset"]
    choices = rules["delimiters"][fmt]
    first = text.split("\n", 1)[0]
    delim = choices[0]
    if delim not in first:
        delim = max(choices, key=first.count)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delim, strict=True)
    header = next(reader)
    if not header:
        raise ValueError("No header")
    r = Result("csv logical records")
    missing = [0] * len(header)
    samples = []
    n = ragged = 0
    for n, row in enumerate(reader, 1):
        if n <= rules["sample_rows"]:
            samples.append(row)
        if len(row) != len(header):
            ragged += 1
        for i in range(len(header)):
            missing[i] += int(
                i >= len(row) or row[i].strip().upper() in rules["missing"]
            )
        r.units.append((str(n), compact(row)))
    if ragged:
        r.warn(f"{ragged} uneven rows preserved as supplied. Verify column alignment.")
    if len(set(header)) != len(header) or "" in header:
        r.warn("Duplicate or unnamed columns. Use position.")
    r.meta = {
        "encoding": enc,
        "delimiter": delim,
        "columns": header,
        "column_count": len(header),
        "rows": n,
        "missing_markers": rules["missing"],
        "missing_by_position": missing,
        "sample_rows_only": samples,
    }
    r.topics = header[:12]
    return r


def plaintext(data, fmt):
    text, enc = decode(data)
    r = Result("original lines", {"encoding": enc})
    if fmt == "html":
        doc = BeautifulSoup(text, "html.parser")
        for node in doc.find_all(
            [
                "script",
                "style",
                "iframe",
                "object",
                "embed",
                "template",
                "svg",
                "noscript",
            ]
        ):
            node.decompose()
        r.topics = [
            h.get_text(" ", strip=True) for h in doc.find_all(["title", "h1", "h2"])
        ][:12]
        for tag in doc.find_all("a", href=True):
            tag.append(" [href " + str(tag["href"]) + "]")
        for row in doc.find_all("tr"):
            row.replace_with(
                compact(
                    [
                        cell.get_text(" ", strip=True)
                        for cell in row.find_all(["th", "td"])
                    ]
                )
            )
        r.method = "static HTML text and table rows"
        r.warn(
            "Static text block numbers only. Scripts, graphics, dynamic content and layout omitted."
        )
        r.units = [(f"Block {n}", s) for n, s in enumerate(doc.stripped_strings, 1)]
        return r
    if fmt == "json":
        json.loads(text, parse_float=str, parse_int=str)
        r.method = "validated JSON, original lines"
    lines = text.splitlines(keepends=True)
    r.meta["lines"] = len(lines)
    for i, line in enumerate(lines, 1):
        r.units.append((str(i), line))
        if line.startswith("#") and len(r.topics) < 12:
            r.topics.append(line.lstrip("# ").strip()[:160])
    return r


def members(z):
    limits = CONFIG["zip"]
    require(len(z.infolist()) <= limits["entries"], "Archive entry limit")
    seen = set()
    size = 0
    for entry in z.infolist():
        name = path_ok(entry.orig_filename.removesuffix("/"))
        kind = stat.S_IFMT(entry.external_attr >> 16)
        require(
            name not in seen and kind in (0, stat.S_IFDIR, stat.S_IFREG),
            "Unsafe archive member",
        )
        seen.add(name)
        size += entry.file_size
        require(
            size <= limits["bytes"]
            and entry.file_size <= CONFIG["max_file"]
            and entry.file_size <= limits["ratio"] * max(entry.compress_size, 1),
            "Archive expansion limit",
        )
        if entry.flag_bits & 1:
            raise ValueError("Encrypted archive")
        if not entry.is_dir():
            yield entry


class Sensitive(Exception):
    pass


def inspect_zip(data, fmt, hashes):
    r = Result("ZIP member inventory")
    totals = Counter()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in members(z):
            name = info.filename
            b = z.read(info)
            require(len(b) == info.file_size, "Incorrect ZIP size")
            if re.search(CONFIG["sensitive"], name) or SECRET.search(b):
                raise Sensitive
            if fmt != "zip":
                if name.lower().endswith("vbaproject.bin"):
                    raise Sensitive
                if name.endswith((".xml", ".rels")) and (
                    b"<!DOCTYPE" in b or b"<!ENTITY" in b
                ):
                    raise Unsafe("XML entities")
                if name.endswith(".rels") and b'TargetMode="External"' in b:
                    r.warn(
                        "External relationships present. No external targets retrieved."
                    )
                if name.lower().endswith((".xlsx", ".zip", ".docx", ".pptx")):
                    r.warn("Embedded package omitted. Chart caches only.")
                continue
            digest = sha(b)
            ext = Path(name).suffix[1:].lower()
            state = (
                "nested archive omitted"
                if ext == "zip"
                else "duplicate"
                if digest in hashes
                else "unique candidate"
                if ext in CONFIG["formats"]
                else "unsupported"
            )
            totals[state] += 1
            r.units.append(
                (
                    "Member " + name,
                    compact(
                        {
                            "status": state,
                            "sha256": digest,
                            "bytes": len(b),
                            "matches": hashes.get(digest, []),
                        }
                    ),
                )
            )
    if fmt == "zip":
        r.meta = dict(totals)
        r.warn(
            "Members inventoried only. Unique items may contain missing evidence. Review rights and promote separately in source."
        )
    return r


def pdf(data):
    import pdfplumber

    r = Result("pdfplumber page text and ruled tables")
    with pdfplumber.open(io.BytesIO(data)) as doc:
        r.meta = {
            k: str(v)
            for k, v in doc.metadata.items()
            if isinstance(v, (str, float, int))
        }
        r.meta["page_count"] = len(doc.pages)
        if doc.doc.encryption:
            r.warn("PDF encryption flags present. Check access and reuse restrictions.")
        usable = 0
        for i, page in enumerate(doc.pages, 1):
            label = f"Page {i}"
            try:
                text = page.extract_text() or ""
                if "\0" in text:
                    r.warn(
                        label
                        + ": unreadable NUL glyphs marked [unreadable]. Review original."
                    )
                    text = text.replace("\0", "[unreadable]")
                if text.strip():
                    usable += 1
                if (
                    len(re.sub(r"\s", "", text)) < CONFIG["warn_page_chars"]
                    or "(cid:" in text
                ):
                    r.warn(
                        label
                        + ": insufficient or uncertain text. Review original / OCR."
                    )
                if page.images or page.curves or page.rects or page.lines:
                    r.warn(
                        label
                        + ": graphics or drawing objects. Check exhibits visually."
                    )
                if text and len(r.topics) < 5:
                    r.topics.append(text.splitlines()[0][:120])
                r.units.append((label, text))
                for n, table in enumerate(page.find_tables(), 1):
                    above = (
                        page.crop(
                            (
                                page.bbox[0],
                                max(page.bbox[1], table.bbox[1] - 45),
                                page.bbox[2],
                                table.bbox[1],
                            )
                        ).extract_text()
                        if table.bbox[1] > page.bbox[1]
                        else ""
                    )
                    r.units.append(
                        (
                            f"{label} table {n}",
                            compact(
                                {
                                    "preceding_text_caption_candidate": above,
                                    "rows_including_headers": table.extract(),
                                }
                            ),
                        )
                    )
            except (ValueError, TypeError, IndexError, KeyError, OverflowError) as exc:
                r.warn(f"{label}: verify missing text or tables ({type(exc).__name__})")
            finally:
                page.close()
    r.meta["pages_with_text"] = usable
    r.warn(
        "Layout, reading order, charts and table boundaries require page verification."
    )
    return r


def core(data):
    """Use only actual file properties. Reader defaults can invent an author and timestamp."""
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        if "docProps/core.xml" not in package.namelist():
            return {}
        doc = ET.fromstring(package.read("docProps/core.xml"))
        return {
            key: doc.findtext("{*}" + key)
            for key in (
                "title",
                "creator",
                "subject",
                "created",
                "modified",
                "keywords",
                "lastModifiedBy",
            )
            if doc.findtext("{*}" + key)
        }


def powerpoint(data):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    deck = Presentation(io.BytesIO(data))
    r = Result("python-pptx slide and chart cache", core(data))

    def shapes(items, label):
        for shape in items:
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                yield from shapes(shape.shapes, label)
            elif shape.has_text_frame:
                yield {
                    "paragraphs": [
                        {"level": p.level, "text": p.text}
                        for p in shape.text_frame.paragraphs
                    ]
                }
            elif shape.has_table:
                yield {
                    "table": [[c.text for c in row.cells] for row in shape.table.rows]
                }
            elif shape.has_chart:
                xml = ET.fromstring(shape.chart._chartSpace.xml)
                series = []
                for s in xml.findall(".//{*}ser"):
                    values = {}
                    for part in ("tx", "cat", "val", "xVal", "yVal", "bubbleSize"):
                        el = s.find("{*}" + part)
                        if el is not None:
                            values[part] = [
                                {"index": p.get("idx"), "value": p.findtext("{*}v")}
                                for p in el.findall(".//{*}pt")
                            ] or [v.text for v in el.findall(".//{*}v")]
                    series.append(values)
                yield {"chart_cache_unverified": series}
                r.warn(
                    label
                    + ": cached chart data may be stale or missing. No embedded workbook opened."
                )
            else:
                r.warn(label + ": visual object omitted")

    for n, slide in enumerate(deck.slides, 1):
        label = f"Slide {n}"
        title = slide.shapes.title
        title = title.text if title is not None else None
        if title:
            r.topics.append(title)
        notes = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
        r.units.append(
            (
                label,
                compact(
                    {
                        "title": title,
                        "content": list(shapes(slide.shapes, label)),
                        "notes": notes.text if notes is not None else None,
                    }
                ),
            )
        )
        r.warn(
            label + ": verify visual composition, charts and images against original."
        )
    return r


def excel(data):
    import posixpath

    from openpyxl import load_workbook
    from openpyxl.styles.numbers import is_date_format
    from openpyxl.utils.cell import coordinate_from_string

    book = load_workbook(
        io.BytesIO(data), read_only=True, keep_links=False, data_only=False
    )
    r = Result(
        "openpyxl metadata + exact OOXML cell tokens",
        {
            "sheets": [],
            "epoch": str(book.epoch),
            "properties": core(data),
        },
    )
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            wb = ET.fromstring(z.read("xl/workbook.xml"))
            rels = {
                rel.get("Id"): rel.get("Target")
                for rel in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
            }
            if any(x.startswith("xl/externalLinks/") for x in z.namelist()):
                r.warn("External workbook links. No refresh performed.")
            shared = []
            if "xl/sharedStrings.xml" in z.namelist():
                shared = [
                    "".join(
                        t.text or ""
                        for t in s.iter(
                            "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"
                        )
                    )
                    for s in ET.fromstring(z.read("xl/sharedStrings.xml"))
                ]
            for item in wb.findall("./{*}sheets/{*}sheet"):
                name = item.get("name")
                target = rels[
                    item.get(
                        "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
                    )
                ]
                root = ET.fromstring(
                    z.read(posixpath.normpath(posixpath.join("xl", target)).lstrip("/"))
                )
                dim = root.find("{*}dimension")
                sheet = {
                    "name": name,
                    "state": item.get("state", "visible"),
                    "declared_range": dim.get("ref") if dim is not None else None,
                    "merged": [v.get("ref") for v in root.findall(".//{*}mergeCell")],
                    "cells": 0,
                    "formulas": 0,
                    "missing_cache": 0,
                }
                r.meta["sheets"].append(sheet)
                r.topics.append(name)
                for row in root.findall("./{*}sheetData/{*}row"):
                    cells = []
                    for c in row.findall("{*}c"):
                        ref = c.attrib["r"]
                        coordinate_from_string(ref)
                        t = c.get("t", "n")
                        v = c.findtext("{*}v")
                        f = c.find("{*}f")
                        if t == "inlineStr":
                            v = "".join(x.text or "" for x in c.findall(".//{*}t"))
                        if f is None and v is None:
                            continue
                        if t == "s":
                            v = shared[int(v)]
                        fmt = book._cell_styles[int(c.get("s", "0"))].numFmtId
                        from openpyxl.styles.numbers import BUILTIN_FORMATS

                        fmt = (
                            BUILTIN_FORMATS.get(fmt, "unknown")
                            if fmt < 164
                            else book._number_formats[fmt - 164]
                        )
                        unit = (
                            "date/time"
                            if is_date_format(fmt) or t == "d"
                            else "percent"
                            if "%" in fmt
                            else "currency"
                            if re.search(r"[$€¥£₹]|CNY|USD|RMB", fmt)
                            else None
                        )
                        entry = {"cell": ref, "type": t, "format": fmt}
                        if unit:
                            entry["display"] = unit
                        if f is not None:
                            sheet["formulas"] += 1
                            entry.update(
                                formula="=" + f.text if f.text else None,
                                attributes=f.attrib,
                                cached_unverified=v,
                            )
                            if not v:
                                sheet["missing_cache"] += 1
                            if (
                                not f.text
                                or f.attrib
                                or re.search(r"_xlfn|\[|_xludf", f.text, re.IGNORECASE)
                            ):
                                r.warn(
                                    name
                                    + ": special/shared or external formulas. Verify in workbook."
                                )
                        else:
                            entry["value"] = v
                        cells.append(entry)
                    if cells:
                        sheet["cells"] += len(cells)
                        r.units.append(
                            (
                                f"{name}!{cells[0]['cell']}:{cells[-1]['cell']}",
                                compact(cells),
                            )
                        )
                if sheet["missing_cache"]:
                    r.warn(f"{name}: {sheet['missing_cache']} missing formula caches")
                if sheet["formulas"]:
                    r.warn(
                        name + ": formulas unevaluated. Cached results may be stale."
                    )
    finally:
        book.close()
    r.warn(
        "Headers remain in cell order. Verify units, hidden data and visuals. No recalculation or macro execution."
    )
    return r


def word(data):
    from docx import Document
    from docx.table import Table

    d = Document(io.BytesIO(data))
    r = Result("python-docx body", core(data))
    for n, p in enumerate(d.iter_inner_content(), 1):
        if isinstance(p, Table):
            value = compact([[c.text for c in row.cells] for row in p.rows])
        else:
            value = p.text
            if p.style and p.style.name.startswith("Heading"):
                r.topics.append(value)
        r.units.append((f"Body block {n}", value))
    r.warn(
        "Check pagination, revisions, headers, footnotes, embedded objects and images."
    )
    return r


def extract(data, fmt, hashes):
    if fmt in ("csv", "psv"):
        return dataset(data, fmt)
    if fmt in ("txt", "md", "json", "html"):
        return plaintext(data, fmt)
    if fmt == "pdf":
        return pdf(data)
    package = inspect_zip(data, fmt, hashes)
    if fmt == "zip":
        return package
    result = {"docx": word, "xlsx": excel, "pptx": powerpoint}[fmt](data)
    for s in package.warnings:
        result.warn(s)
    return result
