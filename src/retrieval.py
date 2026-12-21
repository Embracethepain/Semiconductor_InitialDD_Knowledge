"""Path-based retrieval acceptance. Runnable on a published destination without source access."""

import json
import posixpath
import re
from collections import Counter
from pathlib import Path

from .audit import payload
from .policy import permalink, require
from .render import safe


def routes(root, page):
    """Follow the actual directory links, independent of manifest output paths."""
    catalog = (root / page).read_text()
    found = {}
    for path in re.findall(r"\]\((indexes/[a-z0-9_-]+\.md)\)", catalog):
        for line in (root / path).read_text().splitlines():
            match = re.match(
                r"- (s-[a-f0-9]{24}) · .*?\]\((\.\./[^)]+/card.md)\)", line
            )
            if match:
                key, target = match.groups()
                require(key not in found, "Ambiguous discovery route")
                found[key] = (
                    posixpath.normpath(posixpath.join("indexes", target)),
                    line,
                )
    return found


def inspect(root, manifest):
    start = (root / "START_HERE.md").read_text()
    catalogs = {}
    for index in ("SOURCE_INDEX", "TOPIC_INDEX", "DATASET_INDEX", "VERSION_REGISTER"):
        page = index + ".md"
        require(f"]({page})" in start, "Index not reachable from start")
        catalogs[index] = routes(root, page)
    metrics = Counter()
    details = []
    for entry in manifest["files"]:
        if not entry["outputs"]:
            continue
        first, *parts = entry["outputs"]
        key = entry["id"]
        fmt = entry["format"]
        indices = ["SOURCE_INDEX", "TOPIC_INDEX"]
        if fmt in ("csv", "psv", "xlsx"):
            indices.append("DATASET_INDEX")
        if entry["versions"]:
            indices.append("VERSION_REGISTER")
        for index in indices:
            route, line = catalogs[index].get(key, (None, ""))
            require(
                route == first and safe(entry["path"]) in line,
                "Missing discovery route",
            )
            if index == "TOPIC_INDEX" and entry["topics"]:
                require(safe(entry["topics"][0]) in line, "Missing topic")
            if index == "VERSION_REGISTER":
                require(safe(entry["versions"][0]) in line, "Missing version")
            metrics[index] += 1
        card = (root / first).read_bytes().decode()
        require(
            all("- " + safe(w) + "\n" in card for w in entry["warnings"]),
            "Missing card warning",
        )
        meta = json.loads(payload(card.split("\n## Evidence in original order")[0]))
        cited = permalink(manifest["commit"], entry["path"])
        require(
            cited == entry["url"]
            and cited in card
            and key in card
            and entry["sha256"] in card,
            "Incomplete card citation",
        )
        links = re.findall(
            r"\]\((part-\d+\.md)\)\n",
            card.split("\n## Evidence in original order\n", 1)[1],
        )
        require(links == [Path(p).name for p in parts], "Card sequence mismatch")
        if not parts and fmt in ("csv", "psv"):
            require(entry["records"] == 0 and meta["columns"], "Missing dataset body")
            metrics["header_only"] += 1
        slides = set()
        views = set()
        bodies = []
        for path in parts:
            text = (root / path).read_bytes().decode()
            require(
                cited in text
                and key in text
                and entry["sha256"] in text
                and "](card.md)" in text,
                "Evidence citation missing",
            )
            if fmt == "pdf":
                match = re.search(r"· \[View page (\d+)\]\((page-\d+\.png)\)", text)
                require(
                    match
                    and (root / path).with_name(match[2]).is_file()
                    and match[2] == f"page-{int(match[1]):04d}.png",
                    "Page link lost",
                )
                views.add(int(match[1]))
                require(f"## Page {match[1]} " in text, "Page locator mismatch")
            if fmt == "pptx":
                slide = re.search(r"(?m)^## Slide (\d+) ", text)
                require(slide, "Missing slide locator")
                slides.add(int(slide[1]))
            bodies.append(payload(text))
            metrics["parts"] += 1
        if fmt == "pdf":
            require(
                views == set(range(1, meta["page_count"] + 1))
                and entry["page_views"] == len(views),
                "Page coverage lost",
            )
            metrics["pages"] += len(views)
            metrics["ocr_regions"] += meta["ocr_regions"]
            metrics["tables"] += meta["ruled_tables"]
            note = f"{len(views)} pages · {meta['ruled_tables']} ruled tables · {meta['ocr_regions']} OCR regions"
            if meta["short_or_uncertain_pages"]:
                note += " · inspect pages " + ", ".join(
                    map(str, meta["short_or_uncertain_pages"])
                )
        elif fmt == "xlsx":
            checks = meta["comparison"]["totals"]
            count = sum(s["formulas"] for s in meta["sheets"])
            require(
                sum(checks.values()) == count
                and "".join(bodies).count('"cache_check":') == count,
                "Missing formula checks",
            )
            metrics["formulas"] += count
            metrics["agree"] += checks.get("agrees", 0)
            note = f"{count} formulas · {checks.get('agrees', 0)} agree"
            for name, value in checks.items():
                if name != "agrees":
                    note += f" · {value} {name}"
        elif fmt == "pptx":
            require(
                slides == set(range(1, meta["slides"] + 1)), "Slide evidence missing"
            )
            metrics["slides"] += meta["slides"]
            metrics["shapes"] += meta["shapes"]
            note = f"{meta['slides']} slides · {meta['shapes']} shapes including {meta['tables']} tables"
        elif fmt == "html":
            metrics["exhibit_items"] += meta["embedded_items"]
            metrics["viewers"] += bool(meta["embedded_items"])
            note = f"{meta['embedded_items']} embedded JSON items · {len(meta['embedded_groups'])} groups"
        else:
            continue
        details.append((entry, note))
    return metrics, details


def report(writer, manifest):
    from .render import link

    metrics, details = inspect(writer.root, manifest)
    text = f"""# Evidence retrieval and visual coverage

Source commit `{manifest["commit"]}`

The build followed source and topic indexes to **{metrics["SOURCE_INDEX"]}** cards and checked the links and citations for **{metrics["parts"]}** numbered parts. It checked **{metrics["DATASET_INDEX"]}** data routes and **{metrics["VERSION_REGISTER"]}** version routes. **{metrics["header_only"]}** datasets have headers with no records.

These checks test navigation and evidence locations in the published files. Search ranking, ChatGPT account access and factual accuracy require separate review. Repeated paths can contain identical evidence.

| Format | Evidence available | What to verify |
|---|---|---|
| PDF | {metrics["pages"]} rendered pages, {metrics["tables"]} detected ruled tables and {metrics["ocr_regions"]} OCR regions | Compare labels, numbers and units with the page image and original. Row grouping and OCR are approximate. |
| Excel | {metrics["agree"]} of {metrics["formulas"]} formula results agree with an independent engine | Inspect precedents, scope, units, exceptions and input freshness. |
| PowerPoint | {metrics["slides"]} slides and {metrics["shapes"]} positioned shapes | Check grouping, overlap, visual emphasis and suggested reading order. |
| HTML | {metrics["exhibit_items"]} embedded JSON items from {metrics["viewers"]} viewers | Inspect table headers and viewer context. Scripts, filters and display logic are omitted. |

## Inspect individual documents

"""
    for entry, note in sorted(
        details, key=lambda pair: (pair[0]["format"], pair[0]["path"])
    ):
        text += f"- {link(entry, '../')} · {note}\n"
    writer.put("indexes/readability.md", text)


if __name__ == "__main__":
    root = Path("knowledge")
    print(
        json.dumps(
            inspect(root, json.loads((root / "MANIFEST.json").read_text()))[0],
            sort_keys=True,
        )
    )
