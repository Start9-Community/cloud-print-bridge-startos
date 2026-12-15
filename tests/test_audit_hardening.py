"""Safety audit regressions: no real printers or Nextcloud files are used."""
import contextlib
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch, call, Mock

from app import worker
import queue_fixtures as rt
import test_printer_connection_resilience as ippt


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.temp = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.config = rt.CONFIG.copy()
        self.stack.enter_context(patch.dict(os.environ, rt.ENV))
        self.stack.enter_context(patch.object(worker, "log"))
        self.stack.enter_context(patch.object(worker, "_last_config_error", None))

    def test_lost_claim_response_does_not_download(self):
        with patch.object(worker, "move_dav_file", return_value=None), patch.object(worker, "download_source") as download:
            worker.process_job(self.config, rt.href(folder="Inbox"))
            download.assert_not_called()

    def test_claim_collision_does_not_download_or_retry(self):
        with patch.object(worker, "move_dav_file", return_value=412) as move, \
             patch.object(worker, "download_source") as download:
            worker.process_job(self.config, rt.href(folder="Inbox"))
        move.assert_called_once()
        download.assert_not_called()

    def test_repeated_name_archives_with_timestamp_without_reprinting(self):
        replies = [rt.reply(201), rt.reply(200, rt.DATA), rt.error(412), rt.reply(201)]
        with (
            patch.object(worker, "dav_request", side_effect=replies) as dav,
            patch.object(worker, "pdf_extract_selected_pages", return_value=rt.DATA),
            patch.object(worker, "pdf_to_pwg_raster", return_value=128),
            patch.object(worker, "submit_pwg_job", return_value="success") as submit,
            patch.object(worker.time, "strftime", return_value="2033-05-18 123456"),
        ):
            worker.process_job(self.config, rt.href(folder="Inbox"))
        submit.assert_called_once()
        self.assertEqual([c.args[1] for c in dav.call_args_list], ["MOVE", "GET", "MOVE", "MOVE"])
        moves = [c.kwargs["headers"] for c in dav.call_args_list if c.args[1] == "MOVE"]
        expected = [rt.href(folder="Processing"), rt.href(),
                    rt.href("Report [pages=1,3] (2033-05-18 123456).pdf")]
        for headers, target in zip(moves, expected, strict=True):
            self.assertEqual(headers["Overwrite"], "F")
            self.assertEqual(headers["Destination"], worker.absolute_dav_url(self.config, target))

    def test_uncertain_job_goes_only_to_failed_even_with_old_settings(self):
        config = dict(self.config, printedRetentionDays=1)
        with (
            patch.object(worker, "dav_request", side_effect=[
                rt.reply(201), rt.reply(200, rt.DATA), rt.reply(201),
            ]) as dav,
            patch.object(worker, "pdf_to_pwg_raster", return_value=128),
            patch.object(worker, "submit_pwg_job", return_value="ambiguous") as submit,
        ):
            worker.process_job(config, rt.href("one.pdf", "Inbox"))
        submit.assert_called_once()
        self.assertEqual([c.args[1] for c in dav.call_args_list], ["MOVE", "GET", "MOVE"])
        self.assertEqual(dav.call_args.kwargs["headers"], {
            "Destination": worker.absolute_dav_url(config, rt.href("one.pdf", "Failed")),
            "Overwrite": "F",
        })

    def test_truncated_source_is_not_printable(self):
        with patch.object(worker, "dav_request", return_value=rt.reply(200, rt.DATA, **{"Content-Length": str(len(rt.DATA) + 10)})):
            with self.assertRaises(worker.PermanentJobError):
                worker.download_source(self.config, rt.href(folder="Processing"))

    def test_partial_http_206_is_not_printable(self):
        with patch.object(worker, "dav_request", return_value=rt.reply(206, rt.DATA, **{"Content-Length": str(len(rt.DATA))})):
            with self.assertRaises(worker.PermanentJobError):
                worker.download_source(self.config, rt.href(folder="Processing"))

    def test_source_valid_without_content_length(self):
        with patch.object(worker, "dav_request", return_value=rt.reply(200, rt.DATA)):
            self.assertEqual(worker.download_source(self.config, rt.href(folder="Processing")), rt.DATA)

    def listing(self, folder, entries):
        root = ET.Element("{DAV:}multistatus")
        for path, is_folder in [(rt.href(name="", folder=folder), True), *entries]:
            resp = ET.fromstring(rt.properties(path, folder=is_folder))[0]
            root.append(resp)
        return ET.tostring(root, encoding="utf-8")

    def test_inbox_ignores_foreign_paths_subfolders_and_collection(self):
        valid = rt.href("Résumé [pages=1,3].pdf", folder="Inbox")
        entries = [(rt.href("other.pdf", folder="Inbox", account="other"), False),
                   (rt.href("nested", folder="Inbox") + "/file.pdf", False),
                   (rt.href("folder.pdf", folder="Inbox"), True),
                   (rt.href("encoded", folder="Inbox") + "%2Ffile.pdf", False),
                   (rt.href("wrong.txt", folder="Printed"), False), (valid, False)]
        with patch.object(worker, "dav_request", return_value=rt.reply(207, self.listing("Inbox", entries))):
            self.assertEqual(worker.find_supported_job(self.config), valid)

    def test_processing_listing_ignores_foreign_paths(self):
        valid = rt.href("unrecognized.bin", folder="Processing")
        with patch.object(worker, "dav_request", return_value=rt.reply(207, self.listing("Processing", [(rt.href("other.pdf", folder="Processing", account="other"), False), (valid, False)]))):
            self.assertEqual(worker.find_processing_jobs(self.config), [valid])

    def test_empty_queue_is_different_from_failed_or_missing_collection(self):
        with patch.object(worker, "dav_request", return_value=rt.reply(207, self.listing("Inbox", []))):
            self.assertIsNone(worker.find_supported_job(self.config))
        for response in (rt.reply(207, b"<broken"), rt.reply(207, rt.properties(rt.href(name="", folder="Inbox"), folder=False)), rt.reply(200, b"")):
            with patch.object(worker, "dav_request", return_value=response):
                with self.assertRaises(worker.QueueUnavailable):
                    worker.find_supported_job(self.config)

    def test_queue_listing_size_limit(self):
        with patch.object(worker, "MAX_DAV_LIST_BYTES", 16), patch.object(worker, "dav_request", return_value=rt.reply(207, b"x" * 17)):
            with self.assertRaises(worker.QueueUnavailable):
                worker.find_supported_job(self.config)

    def test_readiness_clears_after_nextcloud_disconnect(self):
        with patch.object(worker, "load_config", return_value=self.config.copy()), \
             patch.object(worker, "ensure_queue_folders", return_value=True), \
             patch.object(worker, "cleanup_orphaned_processing_jobs", return_value=True), \
             patch.object(worker, "find_supported_job", side_effect=[None, worker.QueueUnavailable("offline")]), \
             patch.object(worker, "set_ready") as ready, \
             patch.object(worker.time, "sleep", side_effect=[None, KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):
                worker.run()
            self.assertEqual(ready.call_args_list, [call(False), call(True), call(False)])

    def test_non_object_configuration_does_not_crash(self):
        path = self.temp / "config.json"
        with patch.object(worker, "CONFIG_FILE", str(path)):
            for value in (None, [], "bad"):
                path.write_text(json.dumps(value))
                self.assertEqual(worker.load_config(), {})
        self.assertFalse(worker.configured({"nextcloudUsername": None, "nextcloudAppPassword": 123, "printerUrl": "ipp://localhost"}))

    def test_invalid_manual_printer_configuration_does_not_claim_jobs(self):
        for value in (None, {}, "ipp://", "ipp://host:0/ipp", "http://host/ipp"):
            self.assertFalse(worker.configured({**self.config, "printerUrl": value}))
        self.assertTrue(worker.configured(self.config))

    def test_malformed_media_and_sides_use_safe_defaults(self):
        self.assertEqual(worker.configured_media({"media": []}), worker.DEFAULT_MEDIA)
        self.assertIn("one-sided", worker.print_settings_summary({"media": [], "sides": {}}))

    def test_authenticated_dav_redirect_is_not_followed(self):
        paths = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass
            def do_GET(self):
                paths.append(self.path)
                self.send_response(302 if self.path == "/original" else 200)
                if self.path == "/original":
                    self.send_header("Location", "/unexpected")
                self.end_headers()
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
            thread.start()
            try:
                with self.assertRaises(urllib.error.HTTPError) as exc:
                    worker.dav_request(self.config, "GET", f"http://127.0.0.1:{server.server_port}/original")
                self.assertEqual(exc.exception.code, 302)
                exc.exception.close()
            finally:
                server.shutdown()
                thread.join()
        self.assertEqual(paths, ["/original"])

    def test_ipp_reply_must_be_complete_and_match_request(self):
        request = worker.build_create_job_request(ippt.URI, worker.DEFAULT_MEDIA, "color", "one-sided")
        data = ippt.ipp_response(request)
        self.assertEqual(worker.parse_ipp_typed_attributes(data, request[4:8])[0], 0)
        for bad in (data[:-1], data[:12], b"\x00\x00" + data[2:], data + b"junk"):
            self.assertEqual(worker.parse_ipp_typed_attributes(bad, request[4:8]), (None, {}))
        self.assertEqual(worker.parse_ipp_typed_attributes(data, b"\xff"*4), (None, {}))

    def test_wrong_job_id_cannot_confirm_recovery(self):
        with patch.object(worker, "send_ipp_request", side_effect=lambda uri, body, timeout: ippt.ipp_response(body, job_id=43, state=9)):
            self.assertIsNone(worker.get_ipp_job_status(ippt.URI, 42))

    def test_malformed_success_response_cannot_archive(self):
        with patch.object(worker, "stream_ipp_send_document", side_effect=lambda uri, prefix, *_: ippt.ipp_response(prefix)[:-1]), patch.object(worker, "get_ipp_job_status", return_value=None), patch.object(worker.time, "sleep"):
            self.assertEqual(worker.send_pwg_document(ippt.URI, 42, "unused", 128), "ambiguous")

    def test_cancelled_success_status_is_unconfirmed(self):
        with patch.object(worker, "stream_ipp_send_document", side_effect=lambda uri, prefix, *_: ippt.ipp_response(prefix, state=worker.IPP_JOB_CANCELED)):
            self.assertEqual(worker.send_pwg_document(ippt.URI, 42, "unused", 128), "ambiguous")

    def test_cancelled_recovery_is_unconfirmed(self):
        with patch.object(worker, "get_ipp_job_status", return_value={"state": worker.IPP_JOB_ABORTED, "reasons": [], "impressions": 2}):
            self.assertEqual(worker.recover_ipp_job_after_send_problem(ippt.URI, 42), "ambiguous")

    def test_partial_upload_cannot_be_confirmed_even_if_job_completed(self):
        with patch.object(worker, "stream_ipp_send_document", side_effect=worker.DocumentSendError(BrokenPipeError(), False)), patch.object(worker, "get_ipp_job_status", return_value={"state": 9, "reasons": ["job-completed-successfully"], "impressions": 1}):
            self.assertEqual(worker.send_pwg_document(ippt.URI, 42, "unused", 128), "ambiguous")

    def test_active_job_without_send_confirmation_is_not_archived(self):
        with patch.object(worker, "get_ipp_job_status", return_value={"state": 5, "reasons": [], "impressions": 1}) as status, patch.object(worker.time, "sleep"):
            self.assertEqual(worker.recover_ipp_job_after_send_problem(ippt.URI, 42), "ambiguous")
            self.assertEqual(status.call_count, 6)

    def test_active_then_clean_completed_recovers(self):
        with patch.object(worker, "get_ipp_job_status", side_effect=[{"state": 5, "reasons": [], "impressions": 1}, {"state": 9, "reasons": ["none"], "impressions": 2}]), patch.object(worker.time, "sleep"):
            self.assertEqual(worker.recover_ipp_job_after_send_problem(ippt.URI, 42), "success")

    def test_completed_with_errors_is_unconfirmed(self):
        with patch.object(worker, "get_ipp_job_status", return_value={"state": 9, "reasons": ["job-completed-with-errors"], "impressions": 1}):
            self.assertEqual(worker.recover_ipp_job_after_send_problem(ippt.URI, 42), "ambiguous")

    def test_stream_error_records_incomplete_upload(self):
        path = self.temp / "document.pwg"
        path.write_bytes(b"x" * 128)
        conn = Mock()
        conn.send.side_effect = [None, BrokenPipeError()]
        with patch.object(worker.http.client, "HTTPConnection", return_value=conn):
            with self.assertRaises(worker.DocumentSendError) as exc:
                worker.stream_ipp_send_document(ippt.URI, b"prefix", str(path), 128)
            self.assertFalse(exc.exception.upload_complete)

    def test_stream_error_records_complete_upload(self):
        path = self.temp / "document.pwg"
        path.write_bytes(b"x" * 128)
        conn = Mock()
        conn.getresponse.side_effect = TimeoutError()
        with patch.object(worker.http.client, "HTTPConnection", return_value=conn):
            with self.assertRaises(worker.DocumentSendError) as exc:
                worker.stream_ipp_send_document(ippt.URI, b"prefix", str(path), 128)
            self.assertTrue(exc.exception.upload_complete)

    def test_ipp_response_byte_limit(self):
        with patch.object(worker, "MAX_IPP_RESPONSE_BYTES", 8):
            with self.assertRaises(ValueError):
                worker.read_ipp_response(io.BytesIO(b"x" * 9))

    def test_ipv6_and_invalid_printer_urls(self):
        self.assertEqual(worker.printer_http_url("ipp://[2001:db8::1]:631/ipp/print"), "http://[2001:db8::1]:631/ipp/print")
        for url in ("ipp://host:0/ipp", "ipp://user:password@host/ipp", "ipp://host/ipp#fragment"):
            with self.assertRaises(ValueError):
                worker.printer_http_url(url)

    def test_raster_size_limit_is_enforced_by_child(self):
        output = self.temp / "limited"
        with patch.object(worker, "MAX_PWG_BYTES", 4096):
            result = subprocess.run(worker.raster_size_limited_command([sys.executable, "-c", 'import sys; open(sys.argv[1],"wb").write(b"x"*16384)', str(output)]), capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertLessEqual(output.stat().st_size, 4096)

    @unittest.skipUnless(shutil.which("gs"), "Ghostscript required; run in package image")
    def test_real_ghostscript_raster_and_size_limit(self):
        from reportlab.pdfgen import canvas
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=(612, 792))
        c.drawString(72, 720, "Audit test: no physical printing")
        c.save()
        pdf = buf.getvalue()
        path = self.temp / "normal.pwg"
        size = worker.pdf_to_pwg_raster(pdf, {"colorMode": "monochrome"}, str(path))
        self.assertIsNotNone(size)
        self.assertEqual(path.stat().st_size, size)
        limited = self.temp / "limited.pwg"
        with patch.object(worker, "MAX_PWG_BYTES", 4096):
            self.assertIsNone(worker.pdf_to_pwg_raster(pdf, {"colorMode": "monochrome"}, str(limited)))
        if limited.exists():
            self.assertLessEqual(limited.stat().st_size, 4096)

    def test_text_page_limit_is_enforced_during_rendering(self):
        with patch.object(worker, "MAX_PDF_PAGES", 1):
            self.assertIsNone(worker.text_to_pdf(b"first page\fsecond page", {}))


if __name__ == "__main__":
    unittest.main()
