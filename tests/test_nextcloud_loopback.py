"""Exercise the actual poll loop and urllib without external traffic."""

import contextlib
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from email.utils import formatdate
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

from app import worker
import queue_fixtures as rt


class Recovered(BaseException):
    """Stop the daemon after the expected successful polls."""


class Clock:
    """Advance the worker clock without affecting the HTTP server."""

    def __init__(self):
        self.elapsed = 0
        self.sleeps = 0

    def time(self):
        return rt.NOW + self.elapsed

    def monotonic(self):
        return 1000 + self.elapsed

    def sleep(self, seconds):
        self.sleeps += 1
        self.before_sleep()
        self.elapsed += seconds


class NextcloudLoopbackTests(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        tmp = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.ready = tmp / "ready"
        self.clock = Clock()
        self.config = dict(rt.CONFIG, pollSeconds=5)
        stack.enter_context(patch.multiple(
            worker, READY_FILE=str(self.ready), time=self.clock,
            CONFIG_FILE=str(tmp / "config.json"),
        ))
        stack.enter_context(patch.dict(os.environ, rt.ENV))
        stack.enter_context(patch.object(worker, "log"))
        # Bound the test even if a regression makes the daemon spin without sleeping.
        self.config_path = Path(worker.CONFIG_FILE)
        self.config_path.write_text(json.dumps(self.config))
        read_config = worker.load_config
        stack.enter_context(patch.object(worker, "load_config", side_effect=(
            read_config() for _ in range(500)
        )))

    def exercise(self, throttle_method, status=429, retry_after="120", *, host_header=None):
        clock, requests = self.clock, []
        hosts = set()
        throttled_at = None
        inbox = rt.href("", "Inbox")
        processing = rt.href("", "Processing")

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def respond(self):
                nonlocal throttled_at
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                requests.append((clock.elapsed, self.command, self.path, self.headers.get("If-Match")))
                hosts.add(self.headers.get("Host"))
                data = b""
                if self.command == throttle_method and throttled_at is None:
                    throttled_at = len(requests) - 1
                    self.send_response(status)
                    self.send_header("Retry-After", retry_after)
                elif self.command == "MKCOL":
                    self.send_response(405)  # Existing folders are normal.
                elif self.command == "PROPFIND" and self.path in (processing, inbox, rt.href()):
                    data = rt.properties(self.path, folder=self.path != rt.href())
                    self.send_response(207)
                else:
                    self.send_response(400)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if data:
                    self.wfile.write(data)

            do_MKCOL = do_PROPFIND = do_DELETE = do_MOVE = do_GET = respond

        def before_sleep():
            if throttle_method is None:
                self.assertTrue(self.ready.exists())
                if clock.sleeps == 2:
                    raise Recovered
                clock.elapsed += 2 * rt.DAY
            elif throttled_at is not None:
                if len(requests) == throttled_at + 1:
                    self.assertFalse(self.ready.exists(), "queue still ready while throttled")
                elif self.ready.exists() and requests[-1][1:3] == ("PROPFIND", inbox):
                    raise Recovered
            self.assertLess(clock.sleeps, 500, "queue did not recover")

        clock.before_sleep = before_sleep

        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever,
                                      kwargs={"poll_interval": 0.01}, daemon=True)
            thread.start()
            address = f"127.0.0.1:{server.server_port}"
            env = dict(rt.ENV, NEXTCLOUD_BRIDGE_ADDRESS=address)
            if host_header is not None:
                env["NEXTCLOUD_HOST_HEADER"] = host_header
            try:
                with patch.dict(os.environ, env, clear=True), self.assertRaises(Recovered):
                    worker.run()
            finally:
                server.shutdown()
                thread.join()

        self.assertEqual(hosts, {host_header or address})
        if throttle_method is None:
            return requests
        self.assertIsNotNone(throttled_at)
        self.assertGreaterEqual(requests[throttled_at + 1][0] - requests[throttled_at][0], 120)
        self.assertFalse(any(method in ("GET", "MOVE") for _, method, *_ in requests))
        return requests

    def test_standalone_worker_can_send_a_different_trusted_host(self):
        self.exercise(None, host_header="nextcloud.example")

    def test_folder_throttle_pauses_all_dav_until_retry_after_and_recovers(self):
        requests = self.exercise("MKCOL")
        root = rt.href("", "Inbox").removesuffix("Inbox/")
        self.assertEqual([(method, path) for _, method, path, _ in requests], [
            ("MKCOL", root), ("MKCOL", root),
            *(("MKCOL", root + folder + "/") for folder in worker.QUEUE_FOLDERS),
            ("PROPFIND", rt.href("", "Processing")), ("PROPFIND", rt.href("", "Inbox")),
        ])

    def test_service_unavailable_honors_http_date_on_processing_listing(self):
        requests = self.exercise("PROPFIND", 503, formatdate(rt.NOW + 181, usegmt=True))
        checks = [when for when, method, path, _ in requests
                  if method == "PROPFIND" and path == rt.href("", "Processing")]
        self.assertEqual(checks, [0, 181])
        self.assertEqual({when for when, *_ in requests}, {0, 181})

    def test_old_enabled_settings_and_expired_archive_cannot_trigger_cleanup(self):
        # Simulate an upgrade/restore with matching old metadata. The server
        # can return the exact old file properties if the worker asks for them.
        self.config_path.write_text(json.dumps(dict(self.config, printedRetentionDays=1,
                                                     printedRetentionEpoch="old")))
        db_path = self.config_path.parent / "retention" / "printed.sqlite3"
        db_path.parent.mkdir()
        with contextlib.closing(sqlite3.connect(db_path)) as db, db:
            db.execute("CREATE TABLE retention_state (id INTEGER PRIMARY KEY, epoch TEXT)")
            db.execute("INSERT INTO retention_state VALUES (1, 'old')")
            db.execute("CREATE TABLE printed (account TEXT, filename TEXT, file_id TEXT, "
                       "etag TEXT, size INTEGER, completed_at INTEGER, PRIMARY KEY(account, filename))")
            db.execute("INSERT INTO printed VALUES (?, ?, ?, ?, ?, ?)",
                       (self.config["nextcloudUsername"], rt.NAME, rt.ID, rt.ETAG,
                        len(rt.DATA), rt.NOW - 31 * rt.DAY))
        before = db_path.read_bytes()
        with patch.object(worker, "RETENTION_DB", str(db_path), create=True):
            requests = self.exercise(None)
        self.assertNotIn("DELETE", [method for _, method, _, _ in requests])
        self.assertEqual(db_path.read_bytes(), before)
        self.assertEqual([m for _, m, _, _ in requests if m != "MKCOL"], ["PROPFIND"] * 3)
        self.assertEqual([p for _, m, p, _ in requests if m == "PROPFIND"],
                         [rt.href("", "Processing"), rt.href("", "Inbox"), rt.href("", "Inbox")])
        self.assertGreater(requests[-1][0], rt.DAY)

    def test_delete_is_rejected_before_an_http_request(self):
        with patch.object(worker._direct_opener, "open") as send:
            for method in ("DELETE", "delete", "PUT"):
                with self.subTest(method=method), self.assertRaises(ValueError):
                    worker.dav_request(self.config, method, "http://127.0.0.1/" + rt.NAME)
        send.assert_not_called()
