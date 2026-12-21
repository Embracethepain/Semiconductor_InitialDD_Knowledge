"""Verify inert artifact bytes again outside the parser container and before publication."""

import hashlib
import io
import json
import os
import re
import sys
import tarfile
import tempfile
from collections import Counter
from pathlib import Path

from .page_view import LIMIT, verify_view
from .policy import (
    CONFIG,
    MARKER,
    SECRET,
    SOURCE,
    STATUSES,
    VERSION,
    commit_ok,
    extract_folder,
    fingerprint,
    implementation,
    outputs_ok,
    permalink,
    require,
    sha,
)


def validate_folder(root):
    require(not root.is_symlink() and root.is_dir(), "Invalid generated root")
    observed = {}
    for file in sorted(root.rglob("*")):
        require(not file.is_symlink(), "Symlink in managed output")
        if file.is_dir():
            continue
        p = file.relative_to(root).as_posix()
        require(file.is_file(), "Not a regular file")
        if p == "FILES.json":
            continue
        outputs_ok(p)
        observed[p] = sha(file.read_bytes())
    require(
        (root / "MANAGED").read_text() == MARKER
        and json.loads((root / "FILES.json").read_text()) == observed,
        "Unmanaged or edited knowledge folder",
    )
    return set(observed) | {"FILES.json"}


def bundle_digest(file):
    require(
        not file.is_symlink()
        and file.is_file()
        and 0 < file.stat().st_size <= 512 * 1024**2,
        "Invalid bundle",
    )
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pack(root, dest):
    with tarfile.open(dest, "x", format=tarfile.USTAR_FORMAT) as tar:
        for path in sorted(root.rglob("*")):
            if path.is_dir():
                continue
            data = path.read_bytes()
            info = tarfile.TarInfo(path.relative_to(root).as_posix())
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))


def unpack(file, root):
    root.mkdir()
    with tarfile.open(file, "r:") as tar:
        for i, m in enumerate(tar):
            require(
                i < 30000
                and m.type == b"0"
                and not m.pax_headers
                and not m.sparse
                and m.mode == 0o644,
                "Unsafe artifact member",
            )
            p = m.name
            if p != "FILES.json":
                outputs_ok(p)
            limit = 32 * 1024**2 if p in ("MANIFEST.json", "FILES.json") else 320 * 1024
            if p.endswith(".png"):
                limit = LIMIT
            require(0 < m.size <= limit, "Unexpected output size")
            data = tar.extractfile(m).read()
            require(len(data) == m.size, "Truncated output")
            if p.endswith(".png"):
                verify_view(data)
            else:
                require(
                    not SECRET.search(data) and b"\0" not in data,
                    "Potential credential or invalid output",
                )
                data.decode()
            target = root / p
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as f:
                f.write(data)
    paths = validate_folder(root)
    m = json.loads((root / "MANIFEST.json").read_text())
    commit = commit_ok(m["commit"])
    require(
        m["repository"] == SOURCE
        and m["version"] == VERSION
        and m["implementation"] == implementation()
        and m["config"] == fingerprint(),
        "Build identity mismatch",
    )
    required = {
        "MANIFEST.json",
        "MANAGED",
        "FILES.json",
        "START_HERE.md",
        "SOURCE_INDEX.md",
        "DATASET_INDEX.md",
        "MODEL_INDEX.md",
        "REGISTER_INDEX.md",
        "TOPIC_INDEX.md",
        "VERSION_REGISTER.md",
        "EXTRACTION_REPORT.md",
    }
    ids = set()
    counts = Counter()
    for e in m["files"]:
        require(
            e["id"] == "s-" + sha(e["path"].encode())[:24]
            and e["id"] not in ids
            and e["url"] == permalink(commit, e["path"]),
            "Citation mismatch",
        )
        ids.add(e["id"])
        counts[e["status"]] += 1
        require(
            bool(e["outputs"]) == (e["status"] in ("full", "partial")),
            "Status inconsistent",
        )
        if e["outputs"]:
            folder = extract_folder(e)
            parts = [folder + "/card.md"] + [
                f"{folder}/part-{i:04d}.md" for i in range(1, len(e["outputs"]))
            ]
            path = Path(e["path"])
            require(
                e["outputs"] == parts
                and e["format"] in CONFIG["formats"]
                and e["format"] == path.suffix[1:].lower()
                and not any(
                    part.startswith(".")
                    or part.casefold() in {v.casefold() for v in CONFIG["exclude"]}
                    for part in path.parts
                ),
                "Unexpected publication mapping",
            )
        if e["format"] == "pdf" and e["outputs"]:
            n = e.get("page_views", 0)
            require(type(n) is int and 0 < n <= 12000, "Invalid page count")
            card = (root / e["outputs"][0]).read_text()
            for page in range(1, n + 1):
                name = f"page-{page:04d}.png"
                path = f"{folder}/{name}"
                require(
                    path in paths
                    and path not in required
                    and f"[View page {page}]({name})" in card,
                    "Page view mismatch",
                )
                required.add(path)
        else:
            require("page_views" not in e, "Unexpected views")
        for p in e["outputs"]:
            require(
                p in paths and p not in required and ("-" + e["id"] + "/") in p,
                "Invalid mapping",
            )
            required.add(p)
            b = (root / p).read_bytes()
            require(
                e["url"].encode() in b and e["sha256"].encode() in b,
                "Missing provenance",
            )
    require(
        ids
        and counts.total() == sum(counts[s] for s in STATUSES)
        and m["counts"] == {s: counts[s] for s in STATUSES},
        "Invalid counts",
    )
    require(
        required == {p for p in paths if not p.startswith("indexes/")}
        and "indexes/readability.md" in paths
        and any(p.endswith("-sources.md") for p in paths),
        "Incomplete or unexpected output",
    )
    return m


def summary(line):
    print(line)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            print(line, file=f)


def verify(file, snapshot):
    digest = bundle_digest(file)
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "knowledge"
        m = unpack(file, tree)
        # Reject uninspected bytes in trailing blocks, tar headers or padding before upload.
        rebuilt = Path(tmp) / "canonical.tar"
        pack(tree, rebuilt)
        require(bundle_digest(rebuilt) == digest, "Noncanonical publication archive")
    expected = json.loads(snapshot.read_text())
    require(
        expected["commit"] == m["commit"]
        and expected["files"] == {e["path"]: e["sha256"] for e in m["files"]},
        "Source inventory mismatch",
    )
    from .diff import changes

    previous = Path("knowledge/MANIFEST.json")
    old = json.loads(previous.read_text())["files"] if previous.exists() else []
    delta = changes(old, m["files"])
    summary(
        f"### Validated {len(m['files'])} source files at `{m['commit']}`\n\n"
        + " · ".join(f"{s} **{m['counts'][s]}**" for s in STATUSES)
    )
    summary(
        "\nChanges by path and content · "
        + " · ".join(f"{k} {v}" for k, v in delta.items())
    )
    flagged = Counter(
        e["format"]
        for e in m["files"]
        if e["status"] in ("partial", "failed", "unsupported")
    )
    summary(
        "\nReview exceptions by format · "
        + ", ".join(
            f"{k} {v}"
            for k, v in sorted(flagged.items())
            if re.fullmatch("[a-z0-9]{1,12}", k)
        )
    )
    summary(
        "\nCheck EXTRACTION_REPORT, original visuals, model caches, archive-only evidence and failed files before use. Validation itself writes nothing to Git."
    )
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            print("digest=" + digest, file=f)


if __name__ == "__main__":
    try:
        verify(Path(sys.argv[1]), Path(sys.argv[2]))
    except Exception as exc:
        raise SystemExit(
            f"Independent verification failed ({type(exc).__name__}). No publication."
        ) from exc
