"""Page layout, figures and local OCR. No network or document actions."""

import os
import re

from .page_view import SIDE, encode_view
from .policy import require


def layout(page):
    """Group native words into approximate rows and column spans, in PDF points."""
    lines = []
    for word in sorted(page.extract_words(), key=lambda w: (w["top"], w["x0"])):
        if not lines or word["top"] - lines[-1][0] > 3:
            lines.append((word["top"], []))
        lines[-1][1].append(word)
    rows = []
    for y, words in lines:
        runs = []
        end = None
        for word in sorted(words, key=lambda w: w["x0"]):
            s = word["text"].replace("\0", "[unreadable]")
            if end is None or word["x0"] - end > 10:
                runs.append([round(word["x0"], 1), s])
            else:
                runs[-1][1] += " " + s
            end = word["x1"]
        rows.append([round(y, 1), runs])
    return rows


def recognize(image):
    import tesserocr

    with tesserocr.PyTessBaseAPI(
        path=os.environ.get("OCR_DATA_PATH", "/wheels"),
        lang="chi_sim+eng",
        psm=tesserocr.PSM.SPARSE_TEXT,
    ) as api:
        api.SetImage(image)
        text = api.GetUTF8Text().strip()
        return {
            "text": text,
            "mean_confidence": api.MeanTextConf(),
            "languages": "chi_sim+eng",
        }


def page_evidence(page, native, weak):
    w, h = native.get_size()
    require(min(w, h) > 0, "Invalid page geometry")
    scale = min(3, (SIDE - 1) / max(w, h))
    bitmap = native.render(scale=scale)
    try:
        coords = bitmap.get_posconv(native)
        image = bitmap.to_pil().convert("RGB")
    finally:
        bitmap.close()
    figures = []
    crops = []
    for obj in native.get_objects(filter=[3]):
        x0, y0, x1, y1 = obj.get_bounds()
        x0, y0 = coords.to_bitmap(x0, y0)
        x1, y1 = coords.to_bitmap(x1, y1)
        box = (
            max(0, min(x0, x1)),
            max(0, min(y0, y1)),
            min(image.width, max(x0, x1)),
            min(image.height, max(y0, y1)),
        )
        x, t, r, b = box
        if r <= x or b <= t:
            continue
        figures.append(box)
        if (r - x) * (b - t) >= image.width * image.height * 0.015 and box not in crops:
            crops.append(box)
    # A short native section with no image can simply be a mostly blank page.
    if weak and (
        figures or not page.chars or any("(cid:" in c["text"] for c in page.chars)
    ):
        crops = [(0, 0, *image.size)]
    ocr = []
    for box in crops[:12]:
        ocr.append(dict(box=box, **recognize(image.crop(box))))
    data = {
        "view_pixels": image.size,
        "image_boxes_pixels": figures,
        "ocr_unverified": ocr,
        "ocr_regions_skipped": max(0, len(crops) - 12),
        "drawing_counts": {
            "lines": len(page.lines),
            "rectangles": len(page.rects),
            "curves": len(page.curves),
        },
        "page_points": [round(page.width, 2), round(page.height, 2)],
        "rows_y_and_x_text_points": layout(page),
    }
    return encode_view(image), data


def add_pdf_evidence(result, data, compact):
    import io

    import pdfplumber
    import pypdfium2

    from .policy import CONFIG

    with (
        pdfplumber.open(io.BytesIO(data)) as doc,
        pypdfium2.PdfDocument(data) as renderer,
    ):
        require(len(doc.pages) == len(renderer) > 0, "PDF page count mismatch")
        result.meta.update(
            {
                k: str(v)
                for k, v in doc.metadata.items()
                if isinstance(v, (str, float, int))
            }
        )
        result.meta.update(
            page_count=len(doc.pages),
            pages_with_text=0,
            ruled_tables=0,
            ocr_regions=0,
            short_or_uncertain_pages=[],
            layout="Rows are [y, [[x, text], ...]] in points. Coordinates start at top left. Image boxes are left, top, right, bottom in page view pixels. Verify grouping against page view.",
        )
        if doc.doc.encryption:
            result.warn(
                "PDF encryption flags present. Check access and reuse restrictions."
            )
        result.warn(
            "Use page views to verify chart labels, table alignment and any OCR text. No plotted values inferred."
        )
        for i, page in enumerate(doc.pages, 1):
            label = f"Page {i}"
            native = renderer[i - 1]
            try:
                text = page.extract_text() or ""
                weak = (
                    len(re.sub(r"\s", "", text)) < CONFIG["warn_page_chars"]
                    or "(cid:" in text
                    or "\0" in text
                )
                if "\0" in text:
                    result.warn(
                        label
                        + ": unreadable NUL glyphs marked [unreadable]. Review original."
                    )
                    text = text.replace("\0", "[unreadable]")
                if text.strip():
                    result.meta["pages_with_text"] += 1
                if weak:
                    result.meta["short_or_uncertain_pages"].append(i)
                    result.warn(
                        label
                        + ": insufficient or uncertain native text. Inspect page view."
                    )
                if text.strip() and len(result.topics) < 5:
                    result.topics.append(text.splitlines()[0][:120])
                result.units.append((label, text))
                view, details = page_evidence(page, native, weak)
                result.views.append(view)
                result.meta["ocr_regions"] += len(details["ocr_unverified"])
                if details["ocr_unverified"] or details["ocr_regions_skipped"]:
                    result.warn(
                        f"{label}: OCR may miss or misread labels. Regions skipped by limit {details['ocr_regions_skipped']}."
                    )
                # Split layouts by row group so numeric alignment survives chunking.
                rows = details.pop("rows_y_and_x_text_points")
                result.units.append((label + " graphics", compact(details)))
                for offset in range(0, len(rows), 20):
                    result.units.append(
                        (
                            f"{label} layout row {offset + 1}",
                            compact(rows[offset : offset + 20]),
                        )
                    )
                try:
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
                        result.units.append(
                            (
                                f"{label} table {n}",
                                compact(
                                    {
                                        "bbox_points": table.bbox,
                                        "preceding_text_caption_candidate": above,
                                        "rows_including_headers": table.extract(),
                                    }
                                ).replace("\\u0000", "[unreadable]"),
                            )
                        )
                        result.meta["ruled_tables"] += 1
                except (
                    ValueError,
                    TypeError,
                    IndexError,
                    KeyError,
                    OverflowError,
                ) as exc:
                    result.warn(
                        f"{label}: verify missing tables ({type(exc).__name__})"
                    )
            finally:
                native.close()
                page.close()
