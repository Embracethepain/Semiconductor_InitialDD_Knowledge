"""Static trust anchors and shared fail-closed checks. Standard library only."""

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config/ingestion.json").read_text())
SOURCE = "Embracethepain/Semiconductor_InitialDD"
DEST = SOURCE + "_Knowledge"
REMOTE = "https://github.com/" + DEST
SOURCE_ID = 1503641263
DEST_ID = 1505964379
VERSION = "2.1.0"
STATUSES = ("full", "partial", "excluded", "failed", "unsupported")
MARKER = "Semiconductor_InitialDD_Knowledge managed v1\n"
SECRET = re.compile(
    rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|(?:gh[pousr]_|github_pat_|(?<![a-zA-Z0-9])sk-(?:proj-)?|xox[baprs]-)[a-zA-Z0-9_-]{20,}|(?:AKIA|ASIA)[A-Z0-9]{16}|(?i:https?://[^\s/@:]+:[^\s/@]{3,}@|\b(?:api[_-]?key|password|access[_-]?token|client[_-]?secret|authorization)[\x22\x27 ]*[:=][\x22\x27 ]*(?:Bearer +)?[a-z0-9.+_=/~-]{8,})"
)


class Unsafe(Exception):
    """Stop the build without printing attacker-supplied values."""


def require(condition, reason):
    if not condition:
        raise Unsafe(reason)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def encode(data):
    return (
        json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        + "\n"
    )


def path_ok(name):
    require(
        len(name.encode()) <= 2048
        and not re.search(r"[\x00-\x1f\x7f\\:\u202a-\u202e\u2066-\u2069]", name)
        and all(
            x.lower() not in ("", ".", "..", ".git") and len(x.encode()) <= 255
            for x in name.split("/")
        ),
        "Unsafe path",
    )
    return name


def permalink(commit, p):
    return f"https://github.com/{SOURCE}/blob/{commit}/" + quote(path_ok(p), safe="/")


def identity(data, source):
    repo, number = (SOURCE, SOURCE_ID) if source else (DEST, DEST_ID)
    require(
        data["id"] == number
        and data["full_name"] == repo
        and data["default_branch"] == "main"
        and data["private"] is False
        and data["visibility"] == "public",
        "Repository identity, privacy or default branch changed. Stop and contact owner.",
    )


def commit_ok(commit):
    require(
        re.fullmatch("[a-f0-9]{40}", commit) and commit != "0" * 40, "Invalid commit"
    )
    return commit


def outputs_ok(p):
    require(
        re.fullmatch(
            r"documents/[A-Za-z0-9_-]+/page-[0-9]{4,}\.png|(?:START_HERE|SOURCE_INDEX|TOPIC_INDEX|DATASET_INDEX|MODEL_INDEX|REGISTER_INDEX|VERSION_REGISTER|EXTRACTION_REPORT)\.md|MANIFEST\.json|MANAGED|indexes/[a-z0-9_-]+\.md|(?:datasets|documents|financial_models)/[A-Za-z0-9_-]+/(?:card|part-[0-9]+)\.md",
            path_ok(p),
        ),
        "Unexpected output path",
    )


def fingerprint():
    return sha(encode(CONFIG).encode())


def implementation():
    paths = sorted((ROOT / "src").glob("*.py")) + [
        ROOT / "src/offline.sh",
        ROOT / "requirements.txt",
        ROOT / "config/manifest.schema.json",
    ]
    return sha("".join(sha(p.read_bytes()) for p in paths).encode())


def collection(fmt):
    if fmt == "xlsx":
        return "financial_models"
    if fmt in ("csv", "psv"):
        return "datasets"
    return "documents"


def extract_folder(entry):
    stem = (
        re.sub("[^A-Za-z0-9]+", "-", Path(entry["path"]).stem).strip("-")[:52] or "item"
    )
    return f"{collection(entry['format'])}/{stem}-{entry['id']}"
