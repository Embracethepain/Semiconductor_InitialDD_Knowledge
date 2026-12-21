"""Re-read generated Markdown, independently of the chunk renderer."""

import csv
import io
import json
import posixpath
import re

from .policy import require


def payload(text):
    fence = text.rsplit("\n", 2)[-2]
    require(re.fullmatch(r"`{3,}", fence), "Missing evidence fence")
    return text.rsplit("\n" + fence + "text\n", 1)[1].rsplit("\n", 2)[0]


def audit_records(entry, meta, parts, source):
    original = csv.reader(
        io.StringIO(source, newline=""), delimiter=meta["delimiter"], strict=True
    )
    require(next(original) == meta["columns"], "Header mismatch")
    count = 0
    fragments = []
    for part in parts:
        label = part.split("\n## Records ", 1)[1].split("\n", 1)[0]
        body = payload(part)
        if " segment " in label:
            number, i, n = map(
                int, re.match(r"(\d+) segment (\d+)/(\d+)", label).groups()
            )
            require(
                number == count + 1 and i == len(fragments) + 1,
                "Record segment mismatch",
            )
            fragments.append(body)
            if i < n:
                continue
            rows = ["".join(fragments)]
            fragments = []
        else:
            rows = body.split("\n")
            require(
                not fragments and label == f"{count + 1}–{count + len(rows)}",
                "Incorrect record reference",
            )
        for row in rows:
            require(json.loads(row) == next(original), "Dataset value changed")
            count += 1
    require(
        not fragments
        and count == entry["records"] == meta["rows"]
        and next(original, None) is None,
        "Truncated dataset",
    )


def audit(root, output, manifest, digests):
    paths = set(digests)
    for p in paths:
        if not p.endswith(".md"):
            continue
        txt = (output / p).read_bytes().decode()
        # Ignore quoted research links, including nested code blocks.
        prose = re.sub(r"(?ms)^(`{3,})text\n.*?^\1\n", "", txt)
        for link in re.findall(r"(?<!\\)\]\(([^)]+)\)", prose):
            if link.startswith("https://") or link == "../docs/CHATGPT.md":
                continue
            require(
                posixpath.normpath(posixpath.join(posixpath.dirname(p), link)) in paths,
                "Broken internal link",
            )
    for e in manifest["files"]:
        if not e["outputs"]:
            continue
        first, *rest = e["outputs"]
        card = (output / first).read_bytes().decode()
        meta = json.loads(payload(card.split("\n## Evidence in original order")[0]))
        parts = ((output / p).read_bytes().decode() for p in rest)
        if e["format"] in ("csv", "psv", "txt", "md", "json"):
            text = (root / e["path"]).read_bytes().decode(meta["encoding"])
            if e["format"] in ("csv", "psv"):
                audit_records(e, meta, parts, text)
            else:
                require("".join(payload(t) for t in parts) == text, "Source lines lost")
