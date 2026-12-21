import io
import os
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.policy import DEST, DEST_ID, MARKER, REMOTE, ROOT, Unsafe, encode, sha
from src.publish import candidate, git, guard, prepare, publish
from src.verify import bundle_digest, unpack, validate_folder


def managed(folder, files):
    folder.mkdir()
    contents = files | {"MANAGED": MARKER}
    for path, s in contents.items():
        p = folder / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(s)
    (folder / "FILES.json").write_text(
        encode({p: sha(s.encode()) for p, s in contents.items()})
    )


class Publication(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tmp = Path(work.name)
        repo = self.tmp / "dest"
        repo.mkdir()
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(repo)
        git("init", "-b", "main")
        git("remote", "add", "origin", REMOTE + ".git")
        Path("README.md").write_text("preserve")
        self.original = {"indexes/old.md": "old"}
        managed(Path("knowledge"), self.original)
        git("add", ".")
        git("commit", "-m", "initial")
        self.base = git("rev-parse", "HEAD")

    def test_isolated_commit_and_unchanged(self):
        folder = self.tmp / "next"
        managed(folder, self.original)
        self.assertIsNone(candidate(self.base, folder, self.tmp / "idx", "1" * 40))
        next_folder = self.tmp / "replacement"
        managed(next_folder, {"indexes/new.md": "new"})
        head = candidate(self.base, next_folder, self.tmp / "newidx", "1" * 40)
        self.assertEqual(git("rev-parse", "HEAD"), self.base)
        self.assertEqual(git("show", head + ":README.md"), "preserve")
        self.assertEqual(git("show", head + ":knowledge/indexes/new.md"), "new")
        self.assertNotIn("old.md", git("ls-tree", "-r", head))
        self.assertEqual(git("status", "--porcelain"), "")

    def test_unrelated_or_unmarked(self):
        root = Path("knowledge")
        (root / "unexpected.py").write_text("x")
        with self.assertRaises(Unsafe):
            validate_folder(root)
        (root / "unexpected.py").unlink()
        (root / "MANAGED").write_text("unmanaged")
        with self.assertRaises(Unsafe):
            validate_folder(root)

    def test_unexpected_artifact(self):
        for i, name in enumerate(
            [
                "../x",
                ".github/workflows/test.yml",
                "documents/a/file.py",
                "indexes/safe.md",
            ]
        ):
            p = self.tmp / f"{i}.tar"
            with tarfile.open(p, "w") as t:
                m = tarfile.TarInfo(name)
                m.size = 1
                if i == 3:
                    m.type = tarfile.SYMTYPE
                t.addfile(m, io.BytesIO(b"x"))
            with self.assertRaises(Unsafe):
                unpack(p, self.tmp / str(i))

    def test_digest_rejection(self):
        path = self.tmp / "artifact"
        path.write_bytes(b"changed")
        with (
            patch.dict(os.environ, {"GITHUB_SHA": self.base}),
            self.assertRaises(Unsafe),
        ):
            prepare(path, "a" * 64)
        self.assertNotEqual(bundle_digest(path), "a" * 64)

    def test_context_and_remote(self):
        with patch.dict(
            os.environ,
            {
                "GITHUB_REPOSITORY": DEST,
                "GITHUB_REPOSITORY_ID": str(DEST_ID),
                "GITHUB_REF": "refs/heads/main",
                "GITHUB_EVENT_NAME": "workflow_dispatch",
                "GITHUB_SHA": self.base,
            },
        ):
            git(
                "remote",
                "set-url",
                "--push",
                "origin",
                "https://example.invalid/another",
            )
            with self.assertRaises(Unsafe):
                guard()
            os.environ["GITHUB_REF"] = "refs/heads/other"
            with self.assertRaises(Unsafe):
                guard()

    def test_remote_advanced(self):
        with (
            patch("src.publish.guard", return_value=self.base),
            patch(
                "src.publish.git", return_value="a" * 40 + " refs/heads/main"
            ) as mock,
            patch.dict(os.environ, {"GH_TOKEN": "canary"}),
            self.assertRaises(Unsafe),
        ):
            publish(self.base)
        self.assertEqual(mock.call_count, 1)
        self.assertEqual(mock.call_args.args[0], "ls-remote")

    def test_permission_boundary(self):
        yaml = (ROOT / ".github/workflows/build.yml").read_text()
        read, write = yaml.split("\n  publish:")
        self.assertIn("contents: read", read)
        self.assertNotIn("contents: write", read)
        self.assertNotIn("src.acquire", write)
        self.assertNotIn("src.build", write)
        self.assertIn("contents: write", write)
        self.assertEqual(yaml.count("persist-credentials: false"), 2)
        self.assertIn("on:\n  workflow_dispatch:", read)

    def test_publication_artifact_is_approved_bundle_only(self):
        yaml = (ROOT / ".github/workflows/build.yml").read_text()
        self.assertNotIn("private == true", yaml)
        self.assertEqual(yaml.count("private == false"), 2)
        upload = yaml.split("uses: actions/upload-artifact", 1)[1]
        self.assertIn("path: ${{ runner.temp }}/out/knowledge.tar", upload)
        self.assertNotIn("catalog.json", upload)
        self.assertIn("transfer/knowledge.tar", upload)
        self.assertNotIn("snapshot/", upload)
        self.assertIn("retention-days: 1", upload)
