"""Only public HTTPS GETs. No Git, checkout, credential machinery, redirects or proxies."""

import gzip
import hashlib
import json
import os
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from .policy import CONFIG, SOURCE, commit_ok, encode, identity, path_ok, require, sha

API = "https://api.github.com/repos/" + SOURCE
ARCHIVE = "https://codeload.github.com/" + SOURCE + "/tar.gz/"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def get(url):
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    req = urllib.request.Request(
        url, method="GET", headers={"User-Agent": "research-inventory/1"}
    )
    for attempt in range(3):
        try:
            r = client.open(req, timeout=90)
            break
        except urllib.error.HTTPError as error:
            if error.code not in (500, 502, 503, 504) or attempt == 2:
                raise
            error.close()
            time.sleep(3 * (2**attempt))
        except (TimeoutError, ConnectionResetError):
            if attempt == 2:
                raise
            time.sleep(3 * (2**attempt))
    require(
        r.status == 200 and r.url == url and "X-OAuth-Client-Id" not in r.headers,
        "Unexpected authenticated or redirected response",
    )
    return r


def metadata(path):
    with get(API + path) as r:
        data = json.loads(r.read(16 * 1024 * 1024))
        require(
            "permissions" not in data
            and int(r.headers.get("X-RateLimit-Limit", "60")) <= 60,
            "Source must be anonymous",
        )
        return data


def resolve():
    identity(metadata(""), True)
    head = metadata("/branches/main")
    require(head["name"] == "main", "Incorrect source branch")
    commit = commit_ok(head["commit"]["sha"])
    tree_id = commit_ok(head["commit"]["commit"]["tree"]["sha"])
    tree = metadata("/git/trees/" + tree_id + "?recursive=1")
    require(
        tree["truncated"] is False
        and tree["sha"] == head["commit"]["commit"]["tree"]["sha"],
        "Incomplete or incorrect Git tree",
    )
    blobs = {}
    for entry in tree["tree"]:
        path = path_ok(entry["path"])
        if entry["type"] == "tree":
            continue
        require(
            entry["type"] == "blob"
            and entry["mode"] in ("100644", "100755")
            and path not in blobs,
            "Symlink, submodule or duplicate",
        )
        blobs[path] = (entry["size"], commit_ok(entry["sha"]))
    require(
        0 < len(blobs) <= CONFIG["max_files"]
        and sum(v[0] for v in blobs.values()) <= CONFIG["max_total"],
        "Empty or excessive inventory",
    )
    return commit, blobs


def unpack(archive, root, commit, expected):
    """Never use extractall. Validate before writing any file, in a fresh staging directory."""
    commit_ok(commit)
    root.mkdir(mode=0o700)
    prefix = SOURCE.split("/")[1] + "-" + commit
    total = 0
    observed = {}
    inventory = {}
    with tarfile.open(archive, mode="r:") as tar:
        require(tar.pax_headers.get("comment") == commit, "Source tar commit mismatch")
        for n, m in enumerate(tar):
            require(n < CONFIG["max_files"] * 3, "Too many archive entries")
            name = path_ok(m.name)
            require(
                name.split("/")[0] == prefix
                and (m.isdir() or (m.type in (b"0", b"\0") and not m.sparse)),
                "Unsafe archive entry",
            )
            if m.isdir():
                continue
            p = path_ok(name.removeprefix(prefix + "/"))
            total += m.size
            require(
                name != prefix
                and p not in observed
                and 0 <= m.size <= CONFIG["max_file"]
                and total <= CONFIG["max_total"],
                "Archive size or duplicate",
            )
            data = tar.extractfile(m).read()
            observed[p] = (
                len(data),
                hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(),
            )
            inventory[p] = sha(data)
            target = root / p
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as f:
                f.write(data)
            target.chmod(0o444)
    require(
        observed and observed == expected,
        "Source archive differs from tracked Git blobs",
    )
    return inventory


def copy_limited(reader, file, limit):
    while chunk := reader.read(1024 * 1024):
        limit -= len(chunk)
        require(limit >= 0, "Archive exceeds limit")
        file.write(chunk)


def acquire(base):
    base.mkdir(mode=0o700)
    commit, blobs = resolve()
    with tempfile.TemporaryDirectory() as work:
        gz = Path(work) / "source.gz"
        tar = Path(work) / "source.tar"
        with get(ARCHIVE + commit) as response, gz.open("xb") as dest:
            copy_limited(response, dest, CONFIG["max_total"])
        with gzip.open(gz) as stream, tar.open("xb") as dest:
            copy_limited(stream, dest, CONFIG["max_total"] + 4096 * CONFIG["max_files"])
        inventory = unpack(tar, base / "source", commit, blobs)
    (base / "snapshot.json").write_text(encode({"commit": commit, "files": inventory}))
    print(f"Anonymous source {commit}, {len(inventory)} Git blobs verified")


if __name__ == "__main__":
    os.environ.clear()
    try:
        acquire(Path(sys.argv[1]))
    except urllib.error.HTTPError as exc:
        quota = exc.code == 429 or exc.headers.get("X-RateLimit-Remaining") == "0"
        reason = (
            "Anonymous API quota exhausted. Wait for reset and start a fresh run."
            if quota
            else f"Public source returned HTTP {exc.code}. Verify visibility and GitHub availability."
        )
        raise SystemExit(
            "::error::" + reason + " Never supply a source credential."
        ) from exc
    except Exception as exc:
        raise SystemExit(
            f"Anonymous acquisition failed ({type(exc).__name__}). Check public main, identity, API quota, archive integrity and limits. Never add credentials."
        ) from exc
