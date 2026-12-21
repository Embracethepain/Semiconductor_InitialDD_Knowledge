"""Trusted host side only. Never check out, import or execute the artifact."""

import base64
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from .acquire import NoRedirect
from .catalog import read_report, render
from .policy import DEST, DEST_ID, REMOTE, commit_ok, identity, require
from .verify import bundle_digest, summary, validate_folder


def git(*args, data=None, extra=None):
    env = {
        "PATH": "/usr/bin:/bin",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_AUTHOR_NAME": "github-actions[bot]",
        "GIT_AUTHOR_EMAIL": "41898282+github-actions[bot]@users.noreply.github.com",
    }
    env["GIT_COMMITTER_NAME"] = env["GIT_AUTHOR_NAME"]
    env["GIT_COMMITTER_EMAIL"] = env["GIT_AUTHOR_EMAIL"]
    return subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "credential.helper=",
            "-c",
            "http.followRedirects=false",
            *args,
        ],
        input=data,
        text=True,
        capture_output=True,
        check=True,
        env=env | (extra or {}),
    ).stdout.strip()


def guard():
    require(
        os.environ["GITHUB_REPOSITORY"] == DEST
        and os.environ["GITHUB_REPOSITORY_ID"] == str(DEST_ID)
        and os.environ["GITHUB_REF"] == "refs/heads/main"
        and os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch",
        "Untrusted workflow context",
    )
    for args in (["--all"], ["--push", "--all"]):
        require(
            git("remote", "get-url", *args, "origin") in (REMOTE, REMOTE + ".git"),
            "Wrong destination remote",
        )
    base = commit_ok(os.environ["GITHUB_SHA"])
    require(
        git("rev-parse", "HEAD") == base
        and not git("status", "--porcelain", "--untracked-files=all"),
        "Unexpected destination changes",
    )
    token = os.environ["GH_TOKEN"]
    req = urllib.request.Request(
        "https://api.github.com/repos/" + DEST,
        headers={"Authorization": "Bearer " + token},
    )
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=30) as r:
        identity(json.load(r), False)
    return base


def candidate(base, folder, index, source):
    """Build only a Git tree and commit object in an isolated index. HEAD remains untouched."""
    current = Path("knowledge")
    previous = (
        validate_folder(current) if current.exists() or current.is_symlink() else set()
    )
    new = validate_folder(folder)
    env = {"GIT_INDEX_FILE": str(index)}

    def stage(*args, data=None):
        return git(*args, data=data, extra=env)

    stage("read-tree", base)
    require(
        set(stage("ls-files", "--", "knowledge").splitlines())
        == {"knowledge/" + p for p in previous},
        "Untracked managed file",
    )
    names = sorted(new)
    hashes = stage(
        "hash-object",
        "-w",
        "--no-filters",
        "--stdin-paths",
        data="".join(str(folder / p) + "\n" for p in names),
    ).splitlines()
    update = "".join(
        "0 " + "0" * 40 + "\tknowledge/" + p + "\n" for p in sorted(previous - new)
    )
    update += "".join(
        "100644 " + commit_ok(h) + "\tknowledge/" + p + "\n"
        for p, h in zip(names, hashes, strict=True)
    )
    stage("update-index", "--index-info", data=update)
    changed = stage(
        "diff", "--cached", "--no-renames", "--name-only", base
    ).splitlines()
    require(
        set(changed) <= {"knowledge/" + p for p in previous | new},
        "Unexpected staged file",
    )
    if not changed:
        return None
    tree = stage("write-tree")
    return commit_ok(
        stage(
            "commit-tree",
            tree,
            "-p",
            base,
            "-m",
            "Rebuild research knowledge at " + commit_ok(source),
        )
    )


def prepare(file, digest):
    base = commit_ok(os.environ["GITHUB_SHA"])
    require(git("rev-parse", "HEAD") == base, "Incorrect base")
    require(bundle_digest(file) == digest, "Artifact digest mismatch")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "knowledge"
        manifest = read_report(file)
        render(manifest, folder)
        head = candidate(base, folder, Path(tmp) / "index", manifest["commit"])
    return head or base


def publish(head):
    base = guard()
    commit_ok(head)
    if head != base:
        require(
            git("show", "-s", "--format=%P", head) == base,
            "Publication parent mismatch",
        )
        diff = git("diff", "--name-only", "--no-renames", base, head).splitlines()
        require(
            diff and all(p.startswith("knowledge/") for p in diff),
            "Unexpected commit paths",
        )
    auth = base64.b64encode(
        ("x-access-token:" + os.environ["GH_TOKEN"]).encode()
    ).decode()
    env = {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
        "GIT_CONFIG_VALUE_0": "AUTHORIZATION: basic " + auth,
    }
    require(
        git("ls-remote", REMOTE + ".git", "refs/heads/main", extra=env).split()[0]
        == base,
        "Remote advanced",
    )
    if head != base:
        git(
            "push", "--porcelain", REMOTE + ".git", head + ":refs/heads/main", extra=env
        )
        summary(
            f"Published [{head}]({REMOTE}/commit/{head}). Review knowledge/EXTRACTION_REPORT.md."
        )
    else:
        summary("Validated snapshot unchanged. No commit created.")


if __name__ == "__main__":
    try:
        if sys.argv[1] == "guard":
            guard()
        elif sys.argv[1] == "prepare":
            head = prepare(Path(sys.argv[2]), os.environ["EXPECTED_SHA256"])
            with open(os.environ["GITHUB_OUTPUT"], "a") as out:
                print("head=" + head, file=out)
        elif sys.argv[1] == "publish":
            publish(os.environ["PREPARED_HEAD"])
        else:
            sys.exit(1)
    except Exception as exc:
        raise SystemExit(
            f"Destination check or publication failed ({type(exc).__name__}). Check public main, permissions, managed files and branch rules. Check main before retrying. Never force-push."
        ) from exc
