from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import indexnow_notify


class IndexNowHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    @property
    def base_url(self) -> str:
        return self.server.base_url

    def send_html(self, canonical: str) -> None:
        body = (
            "<!doctype html><html><head>"
            f'<link rel="canonical" href="{canonical}">'
            "</head><body>IndexNow test</body></html>"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/active":
            self.send_html(self.base_url + "/active")
        elif path == "/wrong-canonical":
            self.send_html(self.base_url + "/other")
        elif path == "/target":
            self.send_html(self.base_url + "/target")
        elif path == "/gone-404":
            self.send_response(404)
            self.end_headers()
        elif path == "/gone-410":
            self.send_response(410)
            self.end_headers()
        elif path == "/redirect-301":
            self.send_response(301)
            self.send_header("Location", "/target")
            self.end_headers()
        elif path == "/redirect-302":
            self.send_response(302)
            self.send_header("Location", "/target")
            self.end_headers()
        elif path == "/redirect-bad-target":
            self.send_response(301)
            self.send_header("Location", "/wrong-canonical")
            self.end_headers()
        elif path == "/redirect-external":
            self.send_response(302)
            self.send_header("Location", "https://example.com/")
            self.end_headers()
        elif path == "/stale-deletion":
            self.send_html(self.base_url + "/stale-deletion")
        else:
            self.send_response(404)
            self.end_headers()


class IndexNowNotifyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            IndexNowHandler,
        )
        cls.base_url = (
            f"http://127.0.0.1:{cls.server.server_address[1]}"
        )
        cls.server.base_url = cls.base_url
        cls.thread = threading.Thread(
            target=cls.server.serve_forever,
            daemon=True,
        )
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def entry(self, path: str, status: str) -> indexnow_notify.ChangedUrl:
        return indexnow_notify.ChangedUrl(
            self.base_url + path,
            status,
        )

    def test_media_submits_only_public_changes_and_no_source_or_evidence(self):
        paths = ("", "en/", "ja/", "de/", "zh-cn/")
        changes = [(prefix + "media.html", "A") for prefix in paths]
        changes += [(prefix + "index.html", "M") for prefix in paths]
        changes += [
            (".github/media.json", "M"),
            ("assets/media.css", "M"),
            ("./.github/internal-review.html", "A"),
            ("seo-audit/snapshot.html", "A"),
            ("../private/media.html", "A"),
            ("zh-cn/media.html", "A"),
        ]
        with patch.object(indexnow_notify, "git_changed_paths", return_value=changes):
            entries = indexnow_notify.changed_urls("before", "after")
        expected = {f"https://lawnoah.com/{prefix}media": "A" for prefix in paths}
        expected.update({f"https://lawnoah.com/{prefix}": "M" for prefix in paths})
        self.assertEqual(len(entries), len(expected))
        self.assertEqual({entry.url: entry.status for entry in entries}, expected)

    def test_deleted_url_remains_in_submission_candidates(self):
        changes = [
            ("insights/deleted.html", "D"),
            ("insights/updated.html", "M"),
        ]
        with patch.object(
            indexnow_notify,
            "git_changed_paths",
            return_value=changes,
        ):
            entries = indexnow_notify.changed_urls("before", "after")
        self.assertEqual(
            {entry.url: entry.status for entry in entries},
            {
                "https://lawnoah.com/insights/deleted": "D",
                "https://lawnoah.com/insights/updated": "M",
            },
        )

    def test_active_page_requires_200_and_matching_canonical(self):
        self.assertEqual(
            indexnow_notify.validate_active_page(
                self.entry("/active", "M")
            ),
            200,
        )
        with self.assertRaisesRegex(
            RuntimeError,
            "canonical mismatch",
        ):
            indexnow_notify.validate_active_page(
                self.entry("/wrong-canonical", "M")
            )

    def test_deleted_page_accepts_404_and_410(self):
        self.assertEqual(
            indexnow_notify.validate_removed_page(
                self.entry("/gone-404", "D")
            ),
            404,
        )
        self.assertEqual(
            indexnow_notify.validate_removed_page(
                self.entry("/gone-410", "D")
            ),
            410,
        )

    def test_deleted_page_accepts_verified_301_and_302(self):
        self.assertEqual(
            indexnow_notify.validate_removed_page(
                self.entry("/redirect-301", "D")
            ),
            301,
        )
        self.assertEqual(
            indexnow_notify.validate_removed_page(
                self.entry("/redirect-302", "D")
            ),
            302,
        )

    def test_deleted_page_rejects_stale_200(self):
        with self.assertRaisesRegex(
            RuntimeError,
            "expected 404, 410, 301 or 302",
        ):
            indexnow_notify.validate_removed_page(
                self.entry("/stale-deletion", "D")
            )

    def test_modified_page_does_not_accept_redirect(self):
        with self.assertRaisesRegex(RuntimeError, "HTTP 301"):
            indexnow_notify.validate_active_page(
                self.entry("/redirect-301", "M")
            )

    def test_redirect_target_must_be_same_origin_and_canonical(self):
        with self.assertRaisesRegex(
            RuntimeError,
            "canonical mismatch",
        ):
            indexnow_notify.validate_removed_page(
                self.entry("/redirect-bad-target", "D")
            )
        with self.assertRaisesRegex(
            RuntimeError,
            "redirect target leaves origin",
        ):
            indexnow_notify.validate_removed_page(
                self.entry("/redirect-external", "D")
            )

    def test_wait_until_live_reports_verified_http_statuses(self):
        statuses = indexnow_notify.wait_until_live(
            [
                self.entry("/active", "A"),
                self.entry("/gone-404", "D"),
                self.entry("/redirect-302", "D"),
            ],
            attempts=1,
            delay=0,
        )
        self.assertEqual(
            statuses,
            {
                self.base_url + "/active": 200,
                self.base_url + "/gone-404": 404,
                self.base_url + "/redirect-302": 302,
            },
        )

    def test_git_delete_is_reported_as_deleted_change(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            subprocess.run(
                ["git", "init", "-q"],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "IndexNow Test"],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "config", "user.email", "test@example.com"],
                cwd=repo,
                check=True,
            )
            path = repo / "insights"
            path.mkdir()
            page = path / "deleted.html"
            page.write_text("<html></html>", encoding="utf-8")
            subprocess.run(
                ["git", "add", "."],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "commit", "-qm", "add page"],
                cwd=repo,
                check=True,
            )
            before = subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=repo,
                text=True,
            ).strip()
            page.unlink()
            subprocess.run(
                ["git", "add", "-A"],
                cwd=repo,
                check=True,
            )
            subprocess.run(
                ["git", "commit", "-qm", "delete page"],
                cwd=repo,
                check=True,
            )
            after = subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=repo,
                text=True,
            ).strip()
            previous = Path.cwd()
            try:
                os.chdir(repo)
                changes = indexnow_notify.git_changed_paths(
                    before,
                    after,
                )
            finally:
                os.chdir(previous)
        self.assertIn(("insights/deleted.html", "D"), changes)


if __name__ == "__main__":
    unittest.main()
