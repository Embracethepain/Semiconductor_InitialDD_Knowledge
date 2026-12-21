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

from .policy import CONFIG, Unsafe, path_ok, require, sha


@dataclass
class Result:
    method: str
    meta: dict = field(default_factory=dict)
    units: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    topics: list = field(default_factory=list)
    partial: bool = False
    views: list = field(default_factory=list)
    companion_folder: str = ""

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
        from .exhibits import embedded

        doc = BeautifulSoup(text, "html.parser")
        r.method = "HTML blocks, tables and embedded JSON exhibits"
        r.warn(
            "Static text blocks and JSON data only. Scripts, filters and external content never run. Check interactive layout in the original."
        )
        embedded(doc, r)
        r.meta["locator"] = (
            "Script and block numbers start at 1. Embedded JSON array indices start at 0. A quoted path names the binding and nested JSON pointer."
        )
        for img in doc.find_all("img"):
            if img.get("alt"):
                img.replace_with("[image description] " + img["alt"])
        for svg in doc.find_all("svg"):
            r.units.append(
                (
                    "SVG labels",
                    compact(
                        [
                            el.get_text(" ", strip=True)
                            for el in svg.find_all(["title", "desc", "text"])
                        ]
                    ),
                )
            )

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
        r.units = [
            (f"Block {n}", s) for n, s in enumerate(doc.stripped_strings, 1)
        ] + r.units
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


class MacroPresent(Exception):
    pass


def inspect_zip(data, fmt, hashes):
    r = Result("ZIP member inventory")
    totals = Counter()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in members(z):
            name = info.filename
            b = z.read(info)
            require(len(b) == info.file_size, "Incorrect ZIP size")
            if fmt != "zip":
                if name.lower().endswith("vbaproject.bin"):
                    raise MacroPresent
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
    from .visual import add_pdf_evidence

    r = Result("PDF text, aligned rows, ruled tables, rendered pages and regional OCR")
    add_pdf_evidence(r, data, compact)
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
    r = Result(
        "PowerPoint slide geometry, shape relationships and chart caches", core(data)
    )
    r.meta.update(
        slides=len(deck.slides),
        width_emu=deck.slide_width,
        height_emu=deck.slide_height,
        layout="Top-left x,y,width,height in English Metric Units. Shapes in stacking order, back to front. Group children use local coordinates. Reading order is a geometric suggestion.",
        shapes=0,
        tables=0,
        charts=0,
    )

    def shapes(items, label):
        for shape in items:
            r.meta["shapes"] += 1
            xml = ET.fromstring(shape.element.xml)
            props = xml.find(".//{*}cNvPr")
            preset = xml.find("./{*}spPr/{*}prstGeom")
            fill = xml.find("./{*}spPr/{*}solidFill")
            info = {
                "id": shape.shape_id,
                "name": shape.name,
                "kind": str(shape.shape_type),
                "xywh": [shape.left, shape.top, shape.width, shape.height],
                "rotation": shape.rotation,
            }
            if props is not None:
                for key in ("descr", "title"):
                    if props.get(key):
                        info[key] = props.get(key)
            if preset is not None:
                info["geometry"] = preset.get("prst")
            if fill is not None and len(fill):
                info["fill"] = [fill[0].tag.split("}")[-1], fill[0].get("val")]
            for edge in ("stCxn", "endCxn", "headEnd", "tailEnd"):
                node = xml.find(f".//{{*}}{edge}")
                if node is not None:
                    info[edge] = node.attrib
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                info["children"] = list(shapes(shape.shapes, label))
                info["group_transform"] = {
                    v.tag.split("}")[-1]: v.attrib
                    for v in xml.findall("./{*}grpSpPr/{*}xfrm/*")
                }
            elif shape.has_text_frame:
                info["paragraphs"] = [
                    {"level": p.level, "text": p.text}
                    for p in shape.text_frame.paragraphs
                ]
            elif shape.has_table:
                r.meta["tables"] += 1
                info["table"] = [
                    [c.text for c in row.cells] for row in shape.table.rows
                ]
                info["column_widths"] = [col.width for col in shape.table.columns]
                info["row_heights"] = [row.height for row in shape.table.rows]
                info["merged"] = [
                    [i, j, c.span_height, c.span_width]
                    for i, row in enumerate(shape.table.rows)
                    for j, c in enumerate(row.cells)
                    if c.is_merge_origin
                ]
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
                r.meta["charts"] += 1
                info["chart_cache_unverified"] = series
                info["chart_labels"] = [t.text for t in xml.findall(".//{*}t")]
                info["chart_type"] = str(shape.chart.chart_type)
                r.warn(
                    label
                    + ": cached chart data may be stale or missing. No embedded workbook opened."
                )
            elif shape.shape_type != MSO_SHAPE_TYPE.LINE:
                r.warn(
                    label
                    + ": visual object pixels omitted. Check description and source."
                )
            yield info

    for n, slide in enumerate(deck.slides, 1):
        label = f"Slide {n}"
        title = slide.shapes.title
        title = title.text if title is not None else None
        content = list(shapes(slide.shapes, label))
        ordered = sorted(content, key=lambda o: (o["xywh"][1] or 0, o["xywh"][0] or 0))
        lead = next(
            (
                p["text"]
                for o in ordered
                for p in o.get("paragraphs", [])
                if p["text"].strip()
            ),
            None,
        )
        if title or lead:
            r.topics.append(title or lead)
        notes = slide.notes_slide.notes_text_frame if slide.has_notes_slide else None
        r.units.append(
            (
                label,
                compact(
                    {
                        "title": title,
                        "content": content,
                        "suggested_top_to_bottom": [o["id"] for o in ordered],
                        "first_text_candidate": lead if not title else None,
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

    from .calculations import cross_check

    rows = []

    from openpyxl import load_workbook
    from openpyxl.styles.numbers import is_date_format
    from openpyxl.utils.cell import coordinate_from_string

    book = load_workbook(
        io.BytesIO(data), read_only=True, keep_links=False, data_only=False
    )
    r = Result(
        "OOXML cells, formula dependencies and independent cache comparison",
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
                    "hidden_rows": [
                        v.get("r")
                        for v in root.findall(".//{*}row")
                        if v.get("hidden") in ("1", "true")
                    ],
                    "hidden_columns": [
                        [v.get("min"), v.get("max")]
                        for v in root.findall(".//{*}col")
                        if v.get("hidden") in ("1", "true")
                    ],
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
                        rows.append((name, cells))
                if sheet["missing_cache"]:
                    r.warn(f"{name}: {sheet['missing_cache']} missing formula caches")
        comparison = cross_check(r.meta["sheets"], rows, book.epoch)
        r.meta["comparison"] = comparison
        for reason, count in comparison["totals"].items():
            if reason != "agrees":
                r.warn(
                    f"Formula comparison {reason} for {count} cells. Inspect individual cell checks."
                )
        for name, cells in rows:
            r.units.append(
                (f"{name}!{cells[0]['cell']}:{cells[-1]['cell']}", compact(cells))
            )
    finally:
        book.close()
    r.warn(
        "Check headers, units, hidden data and visuals. Agreement with an independent formula engine cannot establish that inputs are current or correct."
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
