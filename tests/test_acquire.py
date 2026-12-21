import hashlib
import io
import os
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src import acquire
from src.policy import (
    DEST,
    DEST_ID,
    SOURCE,
    SOURCE_ID,
    Unsafe,
    commit_ok,
    identity,
    path_ok,
    permalink,
)

SHA = "a" * 40
PUBLIC = {
    "id": SOURCE_ID,
    "full_name": SOURCE,
    "default_branch": "main",
    "private": False,
    "visibility": "public",
}
DESTINATION = {
    "id": DEST_ID,
    "full_name": DEST,
    "default_branch": "main",
    "private": False,
    "visibility": "public",
}


class Source(unittest.TestCase):
    def test_identity(self):
        for info, source in ((PUBLIC, True), (DESTINATION, False)):
            identity(info, source)
            for key, val in {
                "id": 1,
                "full_name": "someone/else",
                "default_branch": "other",
                "private": True,
                "visibility": "internal",
            }.items():
                with self.assertRaises(Unsafe):
                    identity(info | {key: val}, source)
        for v in ["main", "0" * 40, "z" * 40]:
            with self.assertRaises(Unsafe):
                commit_ok(v)

    def test_no_inheritance(self):
        with (
            patch.dict(
                os.environ,
                {
                    "GH_TOKEN": "canary",
                    "HTTPS_PROXY": "http://canary",
                    "GIT_CONFIG_GLOBAL": "canary",
                },
            ),
            patch("urllib.request.build_opener") as op,
        ):
            opener = op.return_value
            opener.open.return_value = Mock(status=200, url=acquire.API, headers={})
            acquire.get(acquire.API)
            self.assertEqual(op.call_args.args[0].proxies, {})
            req = opener.open.call_args.args[0]
            self.assertEqual(req.full_url, "https://api.github.com/repos/" + SOURCE)
            self.assertEqual(req.method, "GET")
            self.assertEqual(list(req.headers), ["User-agent"])
            opener.open.return_value.headers = {"X-OAuth-Client-Id": "canary"}
            with self.assertRaises(Unsafe):
                acquire.get(acquire.API)
            self.assertIsNone(acquire.NoRedirect().redirect_request(None))
            opener.open.side_effect = OSError()
            with self.assertRaises(OSError):
                acquire.resolve()
            self.assertEqual(opener.open.call_count, 3)

    def test_pinned_tree(self):
        head = {
            "name": "main",
            "commit": {"sha": SHA, "commit": {"tree": {"sha": "b" * 40}}},
        }
        tree = {
            "truncated": False,
            "sha": "b" * 40,
            "tree": [
                {
                    "type": "blob",
                    "mode": "100644",
                    "path": "x",
                    "size": 1,
                    "sha": "c" * 40,
                }
            ],
        }
        with patch.object(acquire, "metadata", side_effect=[PUBLIC, head, tree]) as get:
            self.assertEqual(acquire.resolve(), (SHA, {"x": (1, "c" * 40)}))
            self.assertEqual(
                get.call_args.args[0], "/git/trees/" + "b" * 40 + "?recursive=1"
            )
        tree["tree"][0]["mode"] = "120000"
        with (
            patch.object(acquire, "metadata", side_effect=[PUBLIC, head, tree]),
            self.assertRaises(Unsafe),
        ):
            acquire.resolve()

    def test_immutable_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "file.tar"
            blob = hashlib.sha1(b"blob 1\0x").hexdigest()
            for i, (name, kind, digest) in enumerate(
                [
                    ("x", tarfile.REGTYPE, blob),
                    ("../x", tarfile.REGTYPE, blob),
                    ("x", tarfile.SYMTYPE, blob),
                    ("x", tarfile.REGTYPE, SHA),
                ]
            ):
                with tarfile.open(archive, "w", pax_headers={"comment": SHA}) as t:
                    m = tarfile.TarInfo(SOURCE.split("/")[1] + "-" + SHA + "/" + name)
                    m.type = kind
                    m.size = 1
                    t.addfile(m, io.BytesIO(b"x"))
                args = (archive, Path(tmp) / str(i), SHA, {"x": (1, digest)})
                if i:
                    with self.assertRaises(Unsafe):
                        acquire.unpack(*args)
                else:
                    acquire.unpack(*args)
                    self.assertEqual((args[1] / "x").stat().st_mode & 0o777, 0o444)

    def test_paths(self):
        for p in [
            "../x",
            "x/../y",
            "/etc",
            "a//b",
            "a\\x",
            "C:/tmp",
            "a/.git/x",
            "a\nb",
        ]:
            with self.assertRaises(Unsafe):
                path_ok(p)
        self.assertTrue(
            permalink(SHA, "a b/汉#%.md").endswith("/a%20b/%E6%B1%89%23%25.md")
        )

    def test_only_transient_server_errors_retry(self):
        from urllib.error import HTTPError

        with (
            patch("urllib.request.build_opener") as client,
            patch("src.acquire.time.sleep") as delay,
        ):
            call = client.return_value.open
            call.side_effect = [
                HTTPError(acquire.API, 503, "unavailable", {}, None),
                Mock(status=200, url=acquire.API, headers={}),
            ]
            acquire.get(acquire.API)
            self.assertEqual(call.call_count, 2)
            self.assertEqual(call.call_args_list[0], call.call_args_list[1])
            delay.assert_called_once()
            call.side_effect = HTTPError(acquire.API, 403, "forbidden", {}, None)
            with self.assertRaises(HTTPError):
                acquire.get(acquire.API)
            self.assertEqual(call.call_count, 3)
