"""Full, offline rebuild. The previous knowledge tree is never opened for writing."""

import csv
import io
import json
import logging
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import jsonschema

from .audit import audit
from .extract import MacroPresent, extract
from .policy import (
    CONFIG,
    ROOT,
    SOURCE,
    STATUSES,
    VERSION,
    Unsafe,
    commit_ok,
    encode,
    extract_folder,
    fingerprint,
    implementation,
    path_ok,
    permalink,
    require,
    sha,
)
from .render import Writer, card, catalogs
from .verify import pack


def inventory(root):
    result = {}
    for file in sorted(root.rglob("*")):
        require(not file.is_symlink(), "Source symlink")
        if file.is_dir():
            continue
        require(
            file.is_file() and file.stat().st_size <= CONFIG["max_file"],
            "Unsafe source file",
        )
        p = path_ok(file.relative_to(root).as_posix())
        result[p] = sha(file.read_bytes())
    require(result, "Empty source")
    return result


def register(root, p, key):
    file = root / p
    if not file.exists():
        return {}
    b = file.read_bytes()
    rows = csv.DictReader(io.StringIO(b.decode("utf-8-sig"), newline=""), strict=True)
    return {row[key]: row for row in rows if row[key]}


def make_entry(p, data, commit, context):
    byhash, sources, tasks, lookup = context
    parts = p.split("/")
    folder = parts[0]
    ext = Path(p).suffix[1:].lower() or "none"
    category = CONFIG["directories"].get(folder, CONFIG["directories"]["*"])
    if p in CONFIG["root_documents"]:
        category = "methodology"
    if ext in CONFIG["code"]:
        category = "executable code"
    elif ext in CONFIG["technical"] or ext == "none":
        category = "technical configuration"
    elif ext == "zip":
        category = "archive"
    elif folder == "02_Research":
        if ext == "xlsx":
            category = "financial model"
        elif ext in ("csv", "psv"):
            category = (
                "quantitative exhibit" if "EXHIBITS" in parts else "research dataset"
            )
    if folder == "00_Sources" and p in sources:
        label = sources[p]["primary_or_secondary"]
        if label in ("PRIMARY", "SECONDARY"):
            category = label.lower() + " external evidence"
    if p == "AGENTS.md":
        category = "prompt"
    versions = [m.group() for m in re.finditer(CONFIG["version"], p)]
    relation = (
        "Inferred family " + re.sub(CONFIG["version"], "{version}", p)
        if versions
        else "No version verified"
    )
    if set(parts) & set(CONFIG["historical"]):
        relation = "Historical path. " + relation
    task = tasks.get(parts[1], {}) if folder == "02_Research" and len(parts) > 1 else {}
    if task:
        relation += f" · Tracker status {task['status']}, accepted version {task['accepted_version'] or 'unset'}. Check scope."
    if p in CONFIG["versions_verified"]:
        rule = CONFIG["versions_verified"][p]
        anchors = (p, rule["supersedes"], rule["evidence"])
        if all(k in lookup and rule["hashes"][k] == lookup[k] for k in anchors):
            relation = f"Verified supersession ({rule['scope']}) of {rule['supersedes']} per {rule['evidence']} {rule['locator']}"
        else:
            relation += " · Supersession evidence changed. Recheck before relying on this version."
    for newer, rule in CONFIG["versions_verified"].items():
        if p == rule["supersedes"]:
            relation += f" · Check later record {newer} for {rule['scope']}."
    digest = sha(data)
    e = {
        "id": "s-" + sha(p.encode())[:24],
        "path": p,
        "bytes": len(data),
        "sha256": digest,
        "category": category,
        "format": ext,
        "versions": versions,
        "relation": relation,
        "method": "inventory",
        "url": permalink(commit, p),
        "status": "excluded",
        "warnings": [],
        "outputs": [],
        "topics": [],
        "duplicates": [x for x in byhash[digest] if x != p] if data else [],
        "records": None,
    }

    def skip(reason, status="excluded"):
        e.update(status=status, warnings=[reason])
        return e, None

    if data.startswith(b"version https://git-lfs.github.com/spec/"):
        return skip(
            "Unresolved Git LFS pointer. Obtain approved bytes separately.", "failed"
        )
    if category in ("prompt", "technical configuration", "executable code") or any(
        part.startswith(".")
        or part.casefold() in {v.casefold() for v in CONFIG["exclude"]}
        for part in parts
    ):
        return skip(
            "Excluded by path or type policy. Operational or non-evidence material."
        )
    included = CONFIG["included_directories"]
    if len(parts) > 1 and "*" not in included and folder not in included:
        return skip("Directory outside approved scope")
    if ext not in CONFIG["formats"]:
        return skip("No approved reader", "unsupported")
    try:
        r = extract(data, ext, byhash)
        if not r.units and ext not in ("csv", "psv"):
            r.warn("No body content recovered. Review source.")
        if ext == "pdf" and category == "primary external evidence":
            require(
                r.meta["pages_with_text"]
                >= max(
                    1, r.meta["page_count"] * CONFIG["fatal"]["min_primary_text_ratio"]
                ),
                "Primary PDF text coverage lost",
            )
        companion = CONFIG["visual_companions"].get(p)
        if companion:
            target = companion["evidence"]
            if (
                digest == companion["sha256"]
                and lookup.get(target) == companion["evidence_sha256"]
            ):
                r.warnings.insert(0, companion["notice"])
                r.partial = True
                r.meta["verified_companion"] = {
                    "path": target,
                    "sha256": lookup[target],
                }
                r.companion_folder = extract_folder(
                    {
                        "path": target,
                        "format": "md",
                        "id": "s-" + sha(target.encode())[:24],
                    }
                )
            else:
                r.warn(
                    "Visual cross-reference changed. Recheck original and companion before use."
                )
        if p in sources:
            r.meta["register_reference"] = sources[p]
        if ext in ("csv", "psv", "xlsx"):
            e["records"] = r.meta.get("rows")
            parents = [str(path) for path in Path(p).parents if path != Path(".")]
            r.meta["context_candidates"] = [
                s
                for s in sorted(lookup)
                if str(Path(s).parent) in parents
                and (
                    re.search(
                        r"(?i)dictionary|^(README|REPORT|HANDOVER|SOURCES)\.",
                        Path(s).name,
                    )
                )
            ]
            r.meta["shared_definitions"] = (
                "04_Financial_Models/MODEL_DICTIONARY.md"
                if "04_Financial_Models/MODEL_DICTIONARY.md" in lookup
                else None
            )
        terms = (
            ([task["assignment_name"]] if task else [])
            + r.topics
            + [Path(p).stem.replace("_", " ")]
        )
        e.update(
            method=r.method,
            status="partial" if r.partial else "full",
            warnings=r.warnings,
            topics=[" ".join(s.split())[:150] for s in terms if s][:14],
        )
        return e, r
    except MacroPresent:
        return skip("Macro-enabled Office package withheld")
    except (Unsafe, MemoryError, RecursionError):
        raise
    except Exception as exc:
        # Only known reader failures are eligible for isolated failure reporting.
        if not isinstance(
            exc,
            (
                ValueError,
                TypeError,
                KeyError,
                IndexError,
                UnicodeError,
                EOFError,
                OverflowError,
                OSError,
                StopIteration,
            ),
        ) and type(exc).__module__.split(".")[0] not in {
            "pdfminer",
            "zipfile",
            "csv",
            "_csv",
            "pptx",
            "lxml",
            "openpyxl",
            "xml",
            "docx",
            "defusedxml",
            "struct",
            "_struct",
        }:
            raise
        return skip(
            f"Parse error ({type(exc).__name__}). Check corruption, encryption, encoding or unsupported structure.",
            "failed",
        )


def validate(m, expected, old):
    schema = json.loads((ROOT / "config/manifest.schema.json").read_text())
    jsonschema.Draft202012Validator(schema).validate(m)
    files = m["files"]
    require(
        len(files) == len(expected) == len({e["id"] for e in files})
        and {e["path"]: e["sha256"] for e in files} == expected,
        "Inventory mismatch",
    )
    c = Counter(e["status"] for e in files)
    require(m["counts"] == {s: c[s] for s in STATUSES}, "Unreconciled counts")
    for e in files:
        require(
            e["url"] == permalink(m["commit"], e["path"])
            and e["id"] == "s-" + sha(e["path"].encode())[:24],
            "Invalid citation",
        )
        require(
            bool(e["outputs"]) == (e["status"] in ("full", "partial"))
            and (e["status"] == "full" or e["warnings"]),
            "Missing outputs or warning",
        )
    rules = CONFIG["fatal"]
    ok = {e["path"]: e for e in files if e["outputs"]}
    require(
        c["failed"] <= rules["max_failed"]
        and len(ok) > 0
        and len(ok)
        >= rules["min_coverage"] * (len(ok) + c["failed"] + c["unsupported"]),
        "Insufficient coverage",
    )
    require(all(p in ok for p in rules["required"]), "Missing critical research")
    require(
        sum(e["category"] == "primary external evidence" for e in ok.values())
        >= rules["min_primary"],
        "Primary evidence missing",
    )
    counts = Counter(e["format"] for e in ok.values())
    require(
        all(counts[k] >= v for k, v in rules["min_by_format"].items()),
        "Format coverage dropped",
    )
    if old:
        prev = [e for e in old if e["status"] in ("full", "partial")]
        require(len(ok) >= len(prev) * rules["min_retained"], "Material snapshot loss")
        for e in prev:
            if e["path"] in ok and e["records"]:
                require(
                    ok[e["path"]]["records"] >= rules["min_retained"] * e["records"],
                    "Material dataset loss",
                )


def build(root, output, commit, expected, old=()):
    commit_ok(commit)
    require(
        CONFIG["ocr"] == "regional-chi_sim-eng" and CONFIG["zip"]["depth"] == 0,
        "Unsupported policy",
    )
    require(inventory(root) == expected, "Snapshot changed")
    hashes = defaultdict(list)
    for p, d in sorted(expected.items()):
        hashes[d].append(p)
    context = (
        hashes,
        register(root, "03_Registers/SOURCE_REGISTER.csv", "local_path"),
        register(root, "05_Quality_Control/TASK_TRACKER.csv", "assignment_id"),
        expected,
    )
    writer = Writer(output)
    entries = []
    for p in sorted(expected):
        e, r = make_entry(p, (root / p).read_bytes(), commit, context)
        if r:
            card(writer, e, r, commit)
        entries.append(e)
    m = {
        "repository": SOURCE,
        "commit": commit,
        "config": fingerprint(),
        "version": VERSION,
        "implementation": implementation(),
        "files": entries,
        "counts": {s: sum(e["status"] == s for e in entries) for s in STATUSES},
    }
    validate(m, expected, old)
    catalogs(writer, m)
    require(
        all(p in writer.digests for e in entries for p in e["outputs"]),
        "Missing extract",
    )
    audit(root, output, m, writer.digests)
    (output / "FILES.json").write_text(encode(writer.digests))
    return m


def main():
    logging.disable(logging.CRITICAL)
    base = Path("/snapshot")
    src = json.loads((base / "snapshot.json").read_text())
    prev = Path("/previous/MANIFEST.json")
    old = json.loads(prev.read_text())["files"] if prev.exists() else []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "knowledge"
        build(base / "source", folder, src["commit"], src["files"], old)
        pack(folder, Path("/out/knowledge.tar"))


if __name__ == "__main__":
    try:
        main()
    except Unsafe as exc:
        sys.exit(str(exc))
    except Exception as exc:
        raise SystemExit(
            "Build stopped: " + type(exc).__name__ + ". Inspect privately."
        ) from exc
