#!/usr/bin/env python3
"""Automated unit and mock-HTTP tests for job_tracker_cli.py.

Uses Python standard library modules only and an in-process mock HTTP server on
127.0.0.1:0. Never contacts live or production backends.
"""

from __future__ import annotations

import contextlib
import http.server
import io
import json
import os
import socket
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import job_tracker_cli as cli  # noqa: E402


class _MockBackendState:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.requests: list[tuple[str, str, str, dict[str, str]]] = []
        self.mode: str = "normal"
        self.delay_seconds: float = 0.0
        self.pages: list[dict[str, Any]] = []
        self.preferred_language: str = "en"
        self.timezone: str = "UTC"
        self.job_card: dict[str, Any] = {
            "id": 7,
            "title": "Backend - Acme",
            "status": "APPLIED",
            "date": "2026-12-13",
            "notes": "",
            "imageUrl": "/images/default-company.png",
            "applicationId": 1,
        }


class _MockServerHandler(http.server.BaseHTTPRequestHandler):
    server_version = "MockSpringBoot/1.0"
    sys_version = ""

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    @property
    def state(self) -> _MockBackendState:
        return self.server.state  # type: ignore[attr-defined]

    def _send_json(
        self,
        status: int,
        payload: Any = None,
        extra_headers: dict[str, str] | None = None,
        reason: str | None = None,
    ) -> None:
        try:
            self.send_response(status, reason)
            self.send_header("Content-Type", "application/json")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            if payload is not None:
                self.wfile.write(json.dumps(payload).encode("utf-8"))
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_bytes(self, status: int, content_type: str, data: bytes) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _read_body(self) -> str:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return ""
        return self.rfile.read(length).decode("utf-8", errors="replace")

    def _record(self, method: str, body: str = "") -> None:
        headers = {k.lower(): v for k, v in self.headers.items()}
        self.state.requests.append((method, self.path, body, headers))

    def _maybe_error_mode(self) -> bool:
        if self.state.delay_seconds > 0:
            time.sleep(self.state.delay_seconds)
        mode = self.state.mode
        if mode == "redirect":
            self._send_json(302, {"message": "Redirecting"}, {"Location": "http://evil.example.com/"})
            return True
        if mode == "400_plain_empty_reason":
            self._send_json(400, {"message": "Bad input payload."}, reason="")
            return True
        if mode == "400_field_errors":
            self._send_json(
                400,
                {
                    "message": "Validation failed.",
                    "fieldErrors": {
                        "company": "Company must be at most 150 characters",
                        "appLink": "Application link must be an http:// or https:// URL",
                    },
                },
                reason="",
            )
            return True
        if mode == "401":
            self._send_json(401, {"message": "Authentication token has expired."})
            return True
        if mode == "403":
            self._send_json(403, {"message": "You do not have permission to access this application."})
            return True
        if mode == "404":
            self._send_json(404, {"message": "Application not found with id: 999"})
            return True
        if mode == "409":
            self._send_json(409, {"message": "This application already has a linked Kanban card."})
            return True
        if mode == "500":
            self._send_json(500, {"message": "Unexpected internal server error."})
            return True
        return False

    def do_GET(self) -> None:
        self._read_body()
        self._record("GET")
        if self._maybe_error_mode():
            return

        if self.path == "/api/auth/me":
            self._send_json(
                200,
                {
                    "id": 1,
                    "email": "alice@example.com",
                    "authProvider": "LOCAL",
                    "role": "USER",
                    "preferredLanguage": self.state.preferred_language,
                    "timezone": self.state.timezone,
                },
            )
        elif self.path == "/api/stats":
            self._send_json(200, {"total": 4, "applied": 2, "interviewing": 1, "offer": 1, "rejected": 0})
        elif self.path == "/api/dashboard":
            self._send_json(
                200,
                {
                    "totalApplications": 4,
                    "stages": {"applied": 2, "interviewing": 1, "offer": 1, "rejected": 0},
                    "weeklyActivity": {"mon": 1, "tue": 0, "wed": 2, "thu": 0, "fri": 1, "sat": 0, "sun": 0},
                },
            )
        elif self.path == "/api/uploads/config":
            self._send_json(
                200,
                {
                    "maxDocumentBytes": 102400,
                    "maxImageBytes": 51200,
                    "allowedDocumentExtensions": ["pdf", "txt", "doc", "docx", "rtf"],
                    "allowedImageExtensions": ["png", "jpg", "jpeg", "gif", "webp"],
                },
            )
        elif self.path.startswith("/api/applications?"):
            query = self.path.split("?", 1)[1]
            params = dict(urllib_parse_qs_single(query))
            page_idx = int(params.get("page", "0"))
            if self.state.pages:
                if page_idx < len(self.state.pages):
                    self._send_json(200, self.state.pages[page_idx])
                else:
                    self._send_json(
                        200,
                        {"content": [], "page": page_idx, "size": 100, "totalElements": 0, "totalPages": len(self.state.pages), "last": True},
                    )
            else:
                self._send_json(
                    200,
                    {
                        "content": [
                            {"id": 1, "company": "Acme", "jobTitle": "Backend", "status": "INTERVIEWING", "interviewDate": "2099-12-20"},
                            {"id": 2, "company": "Beta", "jobTitle": "Frontend", "status": "APPLIED", "interviewDate": "2020-01-01"},
                        ],
                        "page": page_idx,
                        "size": int(params.get("size", "20")),
                        "totalElements": 2,
                        "totalPages": 1,
                        "first": page_idx == 0,
                        "last": True,
                    },
                )
        elif self.path == "/api/applications/1":
            self._send_json(
                200,
                {
                    "id": 1,
                    "company": "Acme",
                    "jobTitle": "Backend",
                    "status": "INTERVIEWING",
                    "interviewDate": "2099-12-20",
                    "interviewTime": "14:30",
                },
            )
        elif self.path.startswith("/api/timeline/export/pdf"):
            if self.state.mode == "bad_pdf":
                self._send_bytes(200, "text/plain", b"not-a-pdf-payload")
            else:
                self._send_bytes(200, "application/pdf", b"%PDF-1.4\n%MockPDF\n%%EOF\n")
        elif self.path.startswith("/api/timeline"):
            all_groups = [
                {
                    "applicationId": 1,
                    "company": "Acme",
                    "jobTitle": "Backend Engineer",
                    "status": "INTERVIEWING",
                    "interviewDate": "2099-12-20",
                    "interviewTime": "14:30",
                    "events": [
                        {
                            "id": 101,
                            "eventType": "APPLICATION_SUBMITTED",
                            "title": "Application Submitted",
                            "description": "Submitted to Acme",
                            "eventDate": "2026-12-01",
                            "occurredAt": "2026-12-01T10:00:00Z",
                        },
                        {
                            "id": 102,
                            "eventType": "INTERVIEW_SCHEDULED",
                            "title": "Interview Scheduled",
                            "description": "Technical screen",
                            "eventDate": "2099-12-20",
                            "eventTime": "14:30",
                            "occurredAt": "2026-12-05T09:00:00Z",
                        },
                    ],
                },
                {
                    "applicationId": 2,
                    "company": "BetaCorp",
                    "jobTitle": "Platform Engineer",
                    "status": "APPLIED",
                    "events": [
                        {
                            "id": 201,
                            "eventType": "APPLICATION_SUBMITTED",
                            "title": "Application Submitted",
                            "description": "Submitted to BetaCorp",
                            "eventDate": "2026-12-02",
                            "occurredAt": "2026-12-02T11:00:00Z",
                        }
                    ],
                },
            ]
            query = self.path.split("?", 1)[1] if "?" in self.path else ""
            params = dict(urllib_parse_qs_single(query))
            filtered = all_groups
            if "applicationId" in params:
                target_id = int(params["applicationId"])
                filtered = [g for g in filtered if g["applicationId"] == target_id]
            if "q" in params and params["q"]:
                needle = params["q"].lower()
                filtered = [
                    g for g in filtered
                    if needle in g["company"].lower() or needle in g["jobTitle"].lower()
                ]
            self._send_json(200, filtered)
        elif self.path.startswith("/api/notifications"):
            all_notifs = [
                {
                    "id": 11,
                    "type": "NEW_JOB",
                    "title": "Backend Engineer",
                    "company": "Acme",
                    "message": "New job added: Backend Engineer at Acme",
                    "linkUrl": "/applications/1",
                    "read": False,
                    "createdAt": "2026-12-13T10:00:00Z",
                },
                {
                    "id": 12,
                    "type": "INTERVIEW_REMINDER_24H",
                    "title": "Platform Interview",
                    "company": "BetaCorp",
                    "scheduledDate": "2099-12-20",
                    "scheduledTime": "14:30",
                    "message": "Interview tomorrow",
                    "read": True,
                    "createdAt": "2026-12-12T08:00:00Z",
                },
            ]
            unread_only = "unreadOnly=true" in self.path
            items = [n for n in all_notifs if not n["read"]] if unread_only else all_notifs
            self._send_json(200, {"unreadCount": 1, "notifications": items})
        elif self.path.startswith("/api/jobs"):
            self._send_json(200, [dict(self.state.job_card)])
        else:
            self._send_json(404, {"message": "Not found"})

    def do_POST(self) -> None:
        body = self._read_body()
        self._record("POST", body)
        if self._maybe_error_mode():
            return

        if self.path == "/api/auth/register":
            self._send_json(201, {"token": "jwt.reg.secret.token", "user": {"id": 1, "email": "alice@example.com"}})
        elif self.path == "/api/auth/login":
            self._send_json(200, {"token": "jwt.login.secret.token", "user": {"id": 1, "email": "alice@example.com"}})
        elif self.path == "/api/auth/logout":
            self._send_json(200, {"message": "Logged out successfully"})
        elif self.path == "/api/uploads":
            self._send_json(200, {"resumePath": "/uploads/abc.pdf", "coverLetterPath": ""})
        elif self.path == "/api/images/upload":
            self._send_json(200, {"id": 9, "path": "/uploads/logo.png"})
        elif self.path == "/api/applications":
            self._send_json(201, {"id": 10, "company": "Acme", "jobTitle": "Backend", "status": "APPLIED", "kanbanCardId": 7})
        elif self.path == "/api/jobs":
            self._send_json(201, {"id": 7, "title": "Backend - Acme", "status": "APPLIED"})
        else:
            self._send_json(404, {"message": "Not found"})

    def do_PUT(self) -> None:
        body = self._read_body()
        self._record("PUT", body)
        if self._maybe_error_mode():
            return
        payload = json.loads(body) if body else {}
        if self.path == "/api/auth/preferences":
            if "preferredLanguage" in payload:
                self.state.preferred_language = payload["preferredLanguage"]
            if "timezone" in payload:
                self.state.timezone = payload["timezone"]
            self._send_json(
                200,
                {
                    "id": 1,
                    "email": "alice@example.com",
                    "authProvider": "LOCAL",
                    "role": "USER",
                    "preferredLanguage": self.state.preferred_language,
                    "timezone": self.state.timezone,
                },
            )
        elif self.path == "/api/jobs/7":
            card = dict(self.state.job_card)
            card.update(payload)
            if not card.get("imageUrl"):
                card["imageUrl"] = "/images/default-company.png"
            self.state.job_card = card
            self._send_json(200, card)
        else:
            self._send_json(200, {"id": 1, "status": "OFFER"})

    def do_PATCH(self) -> None:
        body = self._read_body()
        self._record("PATCH", body)
        if self._maybe_error_mode():
            return
        payload = json.loads(body) if body else {}
        if self.path == "/api/jobs/7/status":
            self._send_json(200, {"id": 7, "status": "PHONE_SCREEN"})
        elif self.path == "/api/jobs/7":
            card = dict(self.state.job_card)
            card.update(payload)
            if payload.get("imageUrl") == "":
                card["imageUrl"] = "/images/default-company.png"
            self.state.job_card = card
            self._send_json(200, card)
        else:
            self._send_json(200, {"id": 1, "status": "OFFER"})

    def do_DELETE(self) -> None:
        self._read_body()
        self._record("DELETE")
        if self._maybe_error_mode():
            return
        self.send_response(204)
        self.end_headers()


def urllib_parse_qs_single(query: str) -> list[tuple[str, str]]:
    import urllib.parse

    parsed = urllib.parse.parse_qs(query, keep_blank_values=True)
    return [(k, vals[0]) for k, vals in parsed.items() if vals]


class JobTrackerCliTests(unittest.TestCase):
    server: http.server.ThreadingHTTPServer
    thread: threading.Thread
    base_url: str

    @classmethod
    def setUpClass(cls) -> None:
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockServerHandler)
        cls.server.state = _MockBackendState()  # type: ignore[attr-defined]
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self) -> None:
        self.server.state.reset()  # type: ignore[attr-defined]
        self.tmpdir = tempfile.TemporaryDirectory()
        self.token_file = Path(self.tmpdir.name) / "token"
        self.base_env = {
            "JOB_TRACKER_URL": self.base_url,
            "JOB_TRACKER_TOKEN_FILE": str(self.token_file),
        }

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def run_cli(
        self,
        argv: list[str],
        env_extra: dict[str, str | None] | None = None,
        stdin_text: str | None = None,
    ) -> tuple[int, str, str]:
        out = io.StringIO()
        err = io.StringIO()
        saved_env = os.environ.copy()
        saved_stdin = sys.stdin
        try:
            os.environ.pop("JOB_TRACKER_TOKEN", None)
            os.environ.pop("JOB_TRACKER_URL", None)
            os.environ.pop("JOB_TRACKER_TOKEN_FILE", None)
            os.environ.update(self.base_env)
            if env_extra:
                for k, v in env_extra.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
            if stdin_text is not None:
                sys.stdin = io.StringIO(stdin_text)
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                try:
                    rc = cli.main(argv)
                except SystemExit as exc:
                    rc = int(exc.code) if exc.code is not None else 0
            return rc, out.getvalue(), err.getvalue()
        finally:
            sys.stdin = saved_stdin
            os.environ.clear()
            os.environ.update(saved_env)

    @property
    def requests(self) -> list[tuple[str, str, str, dict[str, str]]]:
        return self.server.state.requests  # type: ignore[attr-defined]

    # 1. Argument parsing & exit code 2
    def test_argument_parsing_errors_return_exit_code_2(self) -> None:
        rc, _, _ = self.run_cli(["nonexistent-cmd"])
        self.assertEqual(rc, 2)

        rc, _, _ = self.run_cli(["create-app", "--company", "Acme"])
        self.assertEqual(rc, 2)

        rc, _, _ = self.run_cli(["move-job", "--id", "1"])
        self.assertEqual(rc, 2)

    # 2. Successful API requests across required operations
    def test_successful_operations_and_json_output(self) -> None:
        self.token_file.write_text("file.jwt.token\n", encoding="utf-8")

        rc, out, _ = self.run_cli(["stats", "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["total"], 4)

        rc, out, _ = self.run_cli(["stats", "--source", "dashboard", "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["totalApplications"], 4)

        rc, out, _ = self.run_cli(["list-apps", "--company", "Acme", "--status", "INTERVIEWING", "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["totalElements"], 2)

        rc, out, _ = self.run_cli(["get-app", "--id", "1", "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["id"], 1)

        pdf = Path(self.tmpdir.name) / "resume.pdf"
        pdf.write_bytes(b"%PDF-1.4\n")
        rc, out, _ = self.run_cli(
            [
                "create-app",
                "--company",
                "Acme",
                "--job-title",
                "Backend",
                "--resume",
                str(pdf),
                "--app-link",
                "https://example.com/jobs/1",
                "--create-kanban-card",
                "--json",
            ]
        )
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["kanbanCardId"], 7)

        rc, out, _ = self.run_cli(["list-jobs", "--status", "APPLIED", "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(len(json.loads(out)), 1)

        img = Path(self.tmpdir.name) / "logo.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n")
        rc, out, _ = self.run_cli(["create-job", "--title", "Backend - Acme", "--image", str(img), "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["id"], 7)

        rc, out, _ = self.run_cli(["move-job", "--id", "7", "--status", "PHONE_SCREEN", "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["status"], "PHONE_SCREEN")

        rc, _, err = self.run_cli(["delete-job", "--id", "7"])
        self.assertEqual(rc, 2)
        self.assertIn("--yes", err)

        rc, out, _ = self.run_cli(["delete-job", "--id", "7", "--yes", "--json"])
        self.assertEqual(rc, 0)
        self.assertTrue(json.loads(out)["deleted"])

        rc, _, err = self.run_cli(["delete-app", "--id", "1"])
        self.assertEqual(rc, 2)
        self.assertIn("--yes", err)

        rc, out, _ = self.run_cli(["delete-app", "--id", "1", "--yes", "--json"])
        self.assertEqual(rc, 0)
        self.assertTrue(json.loads(out)["deleted"])

    # 3. Auth validation, token storage, and secret non-leakage
    def test_auth_validation_and_token_storage(self) -> None:
        rc, _, err = self.run_cli(["register", "--email", "invalid-email", "--password-stdin"], stdin_text="Secret123!\n")
        self.assertEqual(rc, 2)
        self.assertIn("--email", err)

        rc, _, err = self.run_cli(["register", "--email", "a@example.com", "--password-stdin"], stdin_text="short\n")
        self.assertEqual(rc, 2)
        self.assertIn("8 and 128", err)

        rc, out, err = self.run_cli(["login", "--email", "alice@example.com", "--password-stdin"], stdin_text="MySecretPass123!\n")
        self.assertEqual(rc, 0)
        self.assertNotIn("MySecretPass123!", out + err)
        self.assertNotIn("jwt.login.secret.token", out + err)
        self.assertEqual(stat.S_IMODE(os.stat(self.token_file).st_mode), 0o600)

        rc, out, _ = self.run_cli(["whoami", "--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out)["email"], "alice@example.com")

    # 4 & 5. HTTP 400 validation errors, empty reason whitespace, and fieldErrors
    def test_http_400_field_errors_and_empty_reason_formatting(self) -> None:
        self.server.state.mode = "400_plain_empty_reason"  # type: ignore[attr-defined]
        rc, _, err = self.run_cli(["create-app", "--company", "Acme", "--job-title", "Eng"])
        self.assertEqual(rc, 1)
        self.assertIn("Server returned HTTP 400 (Bad input payload.)", err)
        self.assertNotIn("HTTP 400  (", err)

        self.server.state.mode = "400_field_errors"  # type: ignore[attr-defined]
        rc, _, err = self.run_cli(["create-app", "--company", "Acme", "--job-title", "Eng"])
        self.assertEqual(rc, 1)
        self.assertIn("Validation failed.", err)
        self.assertIn("company: Company must be at most 150 characters", err)
        self.assertIn("appLink: Application link must be an http:// or https:// URL", err)

    # 6, 7, 8. HTTP 401, 403, 404, 409, 500
    def test_http_error_status_codes(self) -> None:
        for mode, expected_text in [
            ("401", "Authentication failed (HTTP 401)"),
            ("403", "HTTP 403"),
            ("404", "HTTP 404"),
            ("409", "HTTP 409"),
            ("500", "HTTP 500"),
        ]:
            self.server.state.mode = mode  # type: ignore[attr-defined]
            rc, _, err = self.run_cli(["stats"])
            self.assertEqual(rc, 1)
            self.assertIn(expected_text, err)

    # 9. Connection failures
    def test_connection_refused_returns_exit_code_1(self) -> None:
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        dead_port = sock.getsockname()[1]
        sock.close()

        rc, _, err = self.run_cli(["--base-url", f"http://127.0.0.1:{dead_port}", "stats"])
        self.assertEqual(rc, 1)
        self.assertIn("Unable to reach", err)

    # 10. Request timeouts
    def test_request_timeout_returns_exit_code_1(self) -> None:
        self.server.state.delay_seconds = 0.5  # type: ignore[attr-defined]
        with mock.patch.object(cli, "REQUEST_TIMEOUT_SECONDS", 0.1):
            rc, _, err = self.run_cli(["stats"])
        self.assertEqual(rc, 1)
        self.assertIn("timed out", err)

    # 11. Redirect blocking
    def test_http_redirect_is_blocked(self) -> None:
        self.server.state.mode = "redirect"  # type: ignore[attr-defined]
        rc, _, err = self.run_cli(["stats"])
        self.assertEqual(rc, 1)
        self.assertIn("Blocked HTTP redirect (302)", err)

    # 12. URL validation and security allowlist/blocklist
    def test_url_validation_scheme_normalization_and_endpoint_restrictions(self) -> None:
        for bad_base in (
            "",
            "ftp://localhost:8080",
            "http://user:pass@localhost:8080",
            "http://localhost:8080?x=1",
            "http://localhost:8080#frag",
        ):
            rc, _, _ = self.run_cli(["--base-url", bad_base, "stats"])
            self.assertEqual(rc, 2, msg=f"Expected exit 2 for base URL {bad_base!r}")

        for bad_link in ("javascript:alert(1)", "file:///etc/passwd", "http://u:p@example.com", "https://bad\n.com"):
            rc, _, _ = self.run_cli(["create-app", "--company", "A", "--job-title", "B", "--app-link", bad_link])
            self.assertEqual(rc, 2, msg=f"Expected exit 2 for app-link {bad_link!r}")

        # Uppercase HTTP/HTTPS scheme normalized to lowercase to satisfy backend @Pattern
        rc, _, _ = self.run_cli(["create-app", "--company", "A", "--job-title", "B", "--app-link", "HTTPS://Example.com/Job"])
        self.assertEqual(rc, 0)
        post_body = json.loads(self.requests[-1][2])
        self.assertEqual(post_body["appLink"], "https://Example.com/Job")

        for bad_img in ("/", "//evil.com/x.png", "ftp://evil.com/x.png"):
            rc, _, _ = self.run_cli(["create-job", "--title", "Card", "--image-url", bad_img])
            self.assertEqual(rc, 2, msg=f"Expected exit 2 for image-url {bad_img!r}")

        for blocked_path in (
            "/user/alice",
            "/signup",
            "/login",
            "/google-login",
            "/api/auth/password",
            "/api/auth/account",
            "/api/auth/google",
            "/api/companies",
        ):
            with self.assertRaises(cli.CliValidationError):
                cli._assert_allowed_path(blocked_path)

    # 13. Token loading and env-var precedence warnings
    def test_token_env_precedence_and_warnings(self) -> None:
        self.token_file.write_text("file.token\n", encoding="utf-8")

        rc, _, _ = self.run_cli(["whoami"], env_extra={"JOB_TRACKER_TOKEN": "env.token"})
        self.assertEqual(rc, 0)
        self.assertEqual(self.requests[-1][3]["authorization"], "Bearer env.token")

        rc, out, err = self.run_cli(
            ["login", "--email", "alice@example.com", "--password-stdin", "--json"],
            env_extra={"JOB_TRACKER_TOKEN": "stale.env.token"},
            stdin_text="Pass12345!\n",
        )
        self.assertEqual(rc, 0)
        self.assertIn("JOB_TRACKER_TOKEN is set in the environment", err)
        self.assertTrue(json.loads(out).get("envTokenOverride"))
        self.assertEqual(self.token_file.read_text(encoding="utf-8").strip(), "jwt.login.secret.token")

        rc, out, err = self.run_cli(["logout", "--json"], env_extra={"JOB_TRACKER_TOKEN": "stale.env.token"})
        self.assertEqual(rc, 0)
        self.assertFalse(self.token_file.exists())
        self.assertIn("JOB_TRACKER_TOKEN is still set", err)
        self.assertTrue(json.loads(out).get("envTokenStillSet"))

    # 14. PUT vs PATCH payloads
    def test_put_vs_patch_payloads(self) -> None:
        rc, _, _ = self.run_cli(
            ["update-app", "--id", "1", "--company", "Acme", "--job-title", "Staff", "--status", "OFFER"]
        )
        self.assertEqual(rc, 0)
        method, path, body, _ = self.requests[-1]
        self.assertEqual((method, path), ("PUT", "/api/applications/1"))
        put_payload = json.loads(body)
        self.assertEqual(put_payload["resume"], "")
        self.assertEqual(put_payload["coverLetter"], "")
        self.assertEqual(put_payload["notes"], "")

        rc, _, _ = self.run_cli(["patch-app", "--id", "1", "--notes", "Updated note"])
        self.assertEqual(rc, 0)
        method, path, body, _ = self.requests[-1]
        self.assertEqual((method, path), ("PATCH", "/api/applications/1"))
        self.assertEqual(json.loads(body), {"notes": "Updated note"})

        rc, _, err = self.run_cli(["patch-app", "--id", "1"])
        self.assertEqual(rc, 2)
        self.assertIn("at least one field", err)

    # 15. Upcoming-interviews pagination across multiple server pages
    def test_upcoming_interviews_scans_all_pages_and_computes_accurate_totals(self) -> None:
        self.server.state.pages = [  # type: ignore[attr-defined]
            {
                "content": [
                    {"id": 1, "company": "PastCo", "jobTitle": "Eng", "status": "APPLIED", "interviewDate": "2020-01-01"},
                    {"id": 2, "company": "FutureA", "jobTitle": "Eng", "status": "INTERVIEWING", "interviewDate": "2099-01-10"},
                ],
                "page": 0,
                "size": 100,
                "totalElements": 4,
                "totalPages": 2,
                "last": False,
            },
            {
                "content": [
                    {"id": 3, "company": "NoDate", "jobTitle": "Eng", "status": "APPLIED", "interviewDate": ""},
                    {"id": 4, "company": "FutureB", "jobTitle": "SRE", "status": "INTERVIEWING", "interviewDate": "2099-02-15"},
                ],
                "page": 1,
                "size": 100,
                "totalElements": 4,
                "totalPages": 2,
                "last": True,
            },
        ]

        rc, out, _ = self.run_cli(["list-apps", "--upcoming-interviews", "--page", "1", "--size", "1", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertEqual(data["totalElements"], 2)
        self.assertEqual(data["totalPages"], 2)
        self.assertEqual(data["page"], 1)
        self.assertEqual(len(data["content"]), 1)
        self.assertEqual(data["content"][0]["id"], 4)
        self.assertTrue(data["filteredByUpcomingInterviews"])

    def test_upcoming_interviews_caps_scan_without_infinite_loop(self) -> None:
        self.server.state.pages = [  # type: ignore[attr-defined]
            {
                "content": [{"id": 10, "company": "Future", "jobTitle": "Eng", "status": "APPLIED", "interviewDate": "2099-05-01"}],
                "page": 0,
                "size": 100,
                "totalElements": 999,
                "totalPages": 10,
                "last": False,
            }
            for _ in range(10)
        ]
        with mock.patch.object(cli, "MAX_UPCOMING_SCAN_PAGES", 3):
            rc, out, err = self.run_cli(["list-apps", "--upcoming-interviews", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertTrue(data.get("truncated"))
        self.assertEqual(data["totalElements"], 3)
        self.assertIn("capped at 3 pages", err)

    # 16. Field length and create-job validation
    def test_create_job_and_field_length_validations(self) -> None:
        # Missing both --title and --application-id
        rc, _, _ = self.run_cli(["create-job"])
        self.assertEqual(rc, 2)

        # Bad --date format and excessive length
        rc, _, err = self.run_cli(["create-job", "--title", "Card", "--date", "12/20/2026"])
        self.assertEqual(rc, 2)
        self.assertIn("YYYY-MM-DD", err)

        rc, _, _ = self.run_cli(["create-job", "--title", "Card", "--date", "2026-12-20-" + ("0" * 30)])
        self.assertEqual(rc, 2)

        # Title > 200 chars
        rc, _, err = self.run_cli(["create-job", "--title", "T" * 201])
        self.assertEqual(rc, 2)
        self.assertIn("200", err)

        # Non-positive --application-id
        rc, _, _ = self.run_cli(["create-job", "--application-id", "0"])
        self.assertEqual(rc, 2)

        # Company & jobTitle > 150 chars
        rc, _, err = self.run_cli(["create-app", "--company", "C" * 151, "--job-title", "Eng"])
        self.assertEqual(rc, 2)
        self.assertIn("150", err)

        rc, _, err = self.run_cli(["patch-app", "--id", "1", "--job-title", "J" * 151])
        self.assertEqual(rc, 2)
        self.assertIn("150", err)

    # 17. Upload file validation (missing, empty, bad extension, oversized, and HTTP 413)
    def test_upload_validation_and_413_error(self) -> None:
        rc, _, err = self.run_cli(["create-app", "--company", "Acme", "--job-title", "Eng", "--resume", "/no/such/file.pdf"])
        self.assertEqual(rc, 2)
        self.assertIn("File not found", err)

        empty_pdf = Path(self.tmpdir.name) / "empty.pdf"
        empty_pdf.write_bytes(b"")
        rc, _, err = self.run_cli(["create-app", "--company", "Acme", "--job-title", "Eng", "--resume", str(empty_pdf)])
        self.assertEqual(rc, 2)
        self.assertIn("empty", err)

        exe_file = Path(self.tmpdir.name) / "bad.exe"
        exe_file.write_bytes(b"MZ")
        rc, _, err = self.run_cli(["create-app", "--company", "Acme", "--job-title", "Eng", "--resume", str(exe_file)])
        self.assertEqual(rc, 2)
        self.assertIn("extension", err)

        big_pdf = Path(self.tmpdir.name) / "big.pdf"
        big_pdf.write_bytes(b"%PDF-1.4\n" + (b"0" * 200_000))
        rc, _, err = self.run_cli(["create-app", "--company", "Acme", "--job-title", "Eng", "--resume", str(big_pdf)])
        self.assertEqual(rc, 2)
        self.assertIn("exceeding", err)

        valid_pdf = Path(self.tmpdir.name) / "ok.pdf"
        valid_pdf.write_bytes(b"%PDF-1.4\n")
        orig_post = _MockServerHandler.do_POST

        def post_413(handler: _MockServerHandler) -> None:
            if handler.path == "/api/uploads":
                handler._read_body()
                handler._send_json(413, {"message": "File size exceeds maximum limit."}, reason="")
                return
            orig_post(handler)

        with mock.patch.object(cli, "_fetch_upload_limits", return_value=(1024, 1024, {"pdf"}, {"png"})):
            with mock.patch.object(_MockServerHandler, "do_POST", post_413):
                rc, _, err = self.run_cli(["create-app", "--company", "Acme", "--job-title", "Eng", "--resume", str(valid_pdf)])
        self.assertEqual(rc, 1)
        self.assertIn("HTTP 413", err)

    # 18. Dashboard weeklyActivity in human-readable and JSON output
    def test_stats_dashboard_weekly_activity_human_and_json(self) -> None:
        self.token_file.write_text("file.jwt.token\n", encoding="utf-8")

        rc, out, _ = self.run_cli(["stats", "--source", "dashboard"])
        self.assertEqual(rc, 0)
        self.assertIn("Total Applications : 4", out)
        self.assertIn("Weekly Activity    : Mon=1, Tue=0, Wed=2, Thu=0, Fri=1, Sat=0, Sun=0", out)

        rc, out, _ = self.run_cli(["stats", "--source", "dashboard", "--json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(out)
        self.assertEqual(parsed["weeklyActivity"]["wed"], 2)

    # 19. Kanban card update-job and patch-job (including upload, image removal, validations)
    def test_update_job_and_patch_job_including_image_handling(self) -> None:
        self.token_file.write_text("file.jwt.token\n", encoding="utf-8")

        rc, out, _ = self.run_cli(
            [
                "update-job",
                "--id",
                "7",
                "--title",
                "Staff - Acme",
                "--date",
                "2026-12-14",
                "--notes",
                "Loop next week",
                "--status",
                "INTERVIEWING",
                "--json",
            ]
        )
        self.assertEqual(rc, 0)
        method, path, body, _ = self.requests[-1]
        self.assertEqual((method, path), ("PUT", "/api/jobs/7"))
        put_payload = json.loads(body)
        self.assertEqual(put_payload["title"], "Staff - Acme")
        self.assertEqual(put_payload["imageUrl"], "/images/default-company.png")
        self.assertEqual(put_payload["status"], "INTERVIEWING")
        self.assertEqual(json.loads(out)["title"], "Staff - Acme")

        img = Path(self.tmpdir.name) / "card.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n")
        rc, out, _ = self.run_cli(["patch-job", "--id", "7", "--image", str(img), "--notes", "Uploaded logo", "--json"])
        self.assertEqual(rc, 0)
        method, path, body, _ = self.requests[-1]
        self.assertEqual((method, path), ("PATCH", "/api/jobs/7"))
        self.assertEqual(json.loads(body)["imageUrl"], "/uploads/logo.png")
        self.assertEqual(json.loads(out)["imageUrl"], "/uploads/logo.png")

        rc, out, _ = self.run_cli(["patch-job", "--id", "7", "--remove-image", "--json"])
        self.assertEqual(rc, 0)
        method, path, body, _ = self.requests[-1]
        self.assertEqual((method, path), ("PATCH", "/api/jobs/7"))
        self.assertEqual(json.loads(body), {"imageUrl": ""})
        self.assertEqual(json.loads(out)["imageUrl"], "/images/default-company.png")

        # Validations return exit code 2
        for bad_args in (
            ["update-job", "--id", "7", "--title", "   "],
            ["patch-job", "--id", "7"],
            ["patch-job", "--id", "7", "--title", ""],
            ["patch-job", "--id", "7", "--image-url", "/images/../secret.png"],
        ):
            rc, _, _ = self.run_cli(bad_args)
            self.assertEqual(rc, 2, msg=f"Expected exit 2 for {bad_args!r}")

    # 20. Timeline retrieval with filters and client-side pagination
    def test_timeline_retrieval_filters_and_client_pagination(self) -> None:
        self.token_file.write_text("file.jwt.token\n", encoding="utf-8")

        rc, out, _ = self.run_cli(["timeline", "--page", "0", "--size", "1", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertFalse(data["serverPaginated"])
        self.assertEqual(data["totalElements"], 2)
        self.assertEqual(data["totalPages"], 2)
        self.assertEqual(len(data["content"]), 1)
        self.assertEqual(data["content"][0]["company"], "Acme")

        rc, out, _ = self.run_cli(["timeline", "--q", "Acme", "--application-id", "1"])
        self.assertEqual(rc, 0)
        self.assertIn("Backend Engineer — Acme", out)
        self.assertIn("INTERVIEW_SCHEDULED", out)
        self.assertEqual(self.requests[-1][1], "/api/timeline?q=Acme&applicationId=1")

        rc, out, _ = self.run_cli(["timeline", "--page", "5", "--size", "1"])
        self.assertEqual(rc, 0)
        self.assertIn("No timeline applications on page 6", out)

    # 21. Timeline PDF export validation, binary output, and errors
    def test_export_timeline_pdf_validation_and_output(self) -> None:
        self.token_file.write_text("file.jwt.token\n", encoding="utf-8")
        out_pdf = Path(self.tmpdir.name) / "timeline-out.pdf"

        rc, out, _ = self.run_cli(
            ["export-timeline-pdf", "--output", str(out_pdf), "--q", "Acme", "--lang", "es", "--json"]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(out_pdf.exists())
        self.assertTrue(out_pdf.read_bytes().startswith(b"%PDF-"))
        meta = json.loads(out)
        self.assertTrue(meta["saved"])
        self.assertGreater(meta["sizeBytes"], 5)
        self.assertIn("/api/timeline/export/pdf?q=Acme&lang=es", self.requests[-1][1])

        # Invalid output targets and language return exit code 2
        rc, _, err = self.run_cli(["export-timeline-pdf", "--output", self.tmpdir.name])
        self.assertEqual(rc, 2)
        self.assertIn("directory", err)

        rc, _, _ = self.run_cli(["export-timeline-pdf", "--output", str(Path(self.tmpdir.name) / "missing_dir" / "a.pdf")])
        self.assertEqual(rc, 2)

        rc, _, _ = self.run_cli(["export-timeline-pdf", "--output", str(out_pdf), "--lang", "fr"])
        self.assertEqual(rc, 2)

        # Corrupted non-PDF payload returns exit code 1
        self.server.state.mode = "bad_pdf"  # type: ignore[attr-defined]
        rc, _, err = self.run_cli(["export-timeline-pdf", "--output", str(out_pdf)])
        self.assertEqual(rc, 1)
        self.assertIn("valid PDF payload", err)

        self.server.state.mode = "403"  # type: ignore[attr-defined]
        rc, _, err = self.run_cli(["export-timeline-pdf", "--output", str(out_pdf)])
        self.assertEqual(rc, 1)
        self.assertIn("HTTP 403", err)

    # 22. Notification listing (read-only) and unread filtering
    def test_list_notifications_and_unread_only(self) -> None:
        self.token_file.write_text("file.jwt.token\n", encoding="utf-8")

        rc, out, _ = self.run_cli(["list-notifications", "--json"])
        self.assertEqual(rc, 0)
        parsed = json.loads(out)
        self.assertEqual(parsed["unreadCount"], 1)
        self.assertEqual(len(parsed["notifications"]), 2)
        self.assertEqual(self.requests[-1][1], "/api/notifications")

        rc, out, _ = self.run_cli(["list-notifications", "--unread-only"])
        self.assertEqual(rc, 0)
        self.assertIn("Unread Notifications: 1", out)
        self.assertIn("[UNREAD] NEW_JOB", out)
        self.assertNotIn("BetaCorp", out)
        self.assertEqual(self.requests[-1][1], "/api/notifications?unreadOnly=true")

        self.server.state.mode = "401"  # type: ignore[attr-defined]
        rc, _, err = self.run_cli(["list-notifications"])
        self.assertEqual(rc, 1)
        self.assertIn("HTTP 401", err)

    # 23. User preferences (get-preferences, set-preferences, whoami display)
    def test_preferences_get_set_and_whoami(self) -> None:
        self.token_file.write_text("file.jwt.token\n", encoding="utf-8")

        rc, out, _ = self.run_cli(["whoami"])
        self.assertEqual(rc, 0)
        self.assertIn("lang=en, timezone=UTC", out)

        rc, out, _ = self.run_cli(["set-preferences", "--language", "es", "--timezone", "Europe/Madrid", "--json"])
        self.assertEqual(rc, 0)
        method, path, body, _ = self.requests[-1]
        self.assertEqual((method, path), ("PUT", "/api/auth/preferences"))
        self.assertEqual(json.loads(body), {"preferredLanguage": "es", "timezone": "Europe/Madrid"})
        self.assertEqual(json.loads(out)["preferredLanguage"], "es")

        rc, out, _ = self.run_cli(["get-preferences", "--json"])
        self.assertEqual(rc, 0)
        prefs = json.loads(out)
        self.assertEqual(prefs["preferredLanguage"], "es")
        self.assertEqual(prefs["timezone"], "Europe/Madrid")

        # Validation checks return exit code 2
        for bad_args in (
            ["set-preferences"],
            ["set-preferences", "--language", "fr"],
            ["set-preferences", "--timezone", "Mars/Olympus"],
            ["set-preferences", "--timezone", "UTC +1"],
        ):
            rc, _, _ = self.run_cli(bad_args)
            self.assertEqual(rc, 2, msg=f"Expected exit 2 for {bad_args!r}")

    # 24. Interview time validation and omission on patch-app
    def test_interview_time_validation_and_patch_omission(self) -> None:
        self.token_file.write_text("file.jwt.token\n", encoding="utf-8")

        rc, out, _ = self.run_cli(
            [
                "create-app",
                "--company",
                "Acme",
                "--job-title",
                "Backend",
                "--interview-date",
                "2099-12-20",
                "--interview-time",
                "14:30",
                "--json",
            ]
        )
        self.assertEqual(rc, 0)
        post_payload = json.loads(self.requests[-1][2])
        self.assertEqual(post_payload["interviewTime"], "14:30")

        rc, _, _ = self.run_cli(["patch-app", "--id", "1", "--interview-time", "09:15"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(self.requests[-1][2]), {"interviewTime": "09:15"})

        rc, _, _ = self.run_cli(["patch-app", "--id", "1", "--status", "OFFER"])
        self.assertEqual(rc, 0)
        self.assertNotIn("interviewTime", json.loads(self.requests[-1][2]))

        for bad_time in ("25:00", "2:30pm", "12:60", "not-time"):
            rc, _, _ = self.run_cli(
                ["create-app", "--company", "Acme", "--job-title", "Eng", "--interview-time", bad_time]
            )
            self.assertEqual(rc, 2, msg=f"Expected exit 2 for time {bad_time!r}")

    # 25. Timezone-aware upcoming interview filtering
    def test_upcoming_interview_timezone_handling(self) -> None:
        import datetime as real_datetime

        self.token_file.write_text("file.jwt.token\n", encoding="utf-8")

        # ------------------------------------------------------------------ #
        # 25a. EAT (UTC+3): UTC 2026-12-14T22:00Z → EAT 2026-12-15T01:00+03
        # App with interviewDate=2026-12-14 should be EXCLUDED (yesterday in EAT)
        # App with interviewDate=2026-12-15 should be INCLUDED (today in EAT)
        # ------------------------------------------------------------------ #
        eat_today = real_datetime.date(2026, 12, 15)
        self.server.state.timezone = "Africa/Nairobi"  # type: ignore[attr-defined]
        self.server.state.pages = [  # type: ignore[attr-defined]
            {
                "content": [
                    {"id": 4, "company": "EAT-Yesterday", "jobTitle": "Dev", "status": "INTERVIEWING", "interviewDate": "2026-12-14"},
                    {"id": 5, "company": "EAT-Today", "jobTitle": "Dev", "status": "INTERVIEWING", "interviewDate": "2026-12-15"},
                ],
                "page": 0, "size": 100, "totalElements": 2, "totalPages": 1, "last": True,
            }
        ]
        with mock.patch.object(cli, "_resolve_today", return_value=eat_today):
            rc, out, _ = self.run_cli(["list-apps", "--upcoming-interviews", "--json"])
        self.assertEqual(rc, 0)
        result = json.loads(out)
        ids = [a["id"] for a in result["content"]]
        self.assertNotIn(4, ids, "interviewDate=2026-12-14 should be excluded when today is 2026-12-15 (EAT)")
        self.assertIn(5, ids, "interviewDate=2026-12-15 should be included when today is 2026-12-15 (EAT)")

        # ------------------------------------------------------------------ #
        # 25b. UTC user: UTC 2026-12-14T22:00Z → UTC date is 2026-12-14
        # App with interviewDate=2026-12-14 should be INCLUDED (bug fix verification)
        # ------------------------------------------------------------------ #
        utc_today = real_datetime.date(2026, 12, 14)
        self.server.state.timezone = "UTC"  # type: ignore[attr-defined]
        self.server.state.pages = [  # type: ignore[attr-defined]
            {
                "content": [
                    {"id": 4, "company": "UTC-Today", "jobTitle": "Dev", "status": "INTERVIEWING", "interviewDate": "2026-12-14"},
                    {"id": 5, "company": "UTC-Tomorrow", "jobTitle": "Dev", "status": "INTERVIEWING", "interviewDate": "2026-12-15"},
                ],
                "page": 0, "size": 100, "totalElements": 2, "totalPages": 1, "last": True,
            }
        ]
        with mock.patch.object(cli, "_resolve_today", return_value=utc_today):
            rc, out, _ = self.run_cli(["list-apps", "--upcoming-interviews", "--json"])
        self.assertEqual(rc, 0)
        result = json.loads(out)
        ids = [a["id"] for a in result["content"]]
        self.assertIn(4, ids, "interviewDate=2026-12-14 should be INCLUDED for UTC user when UTC date is 2026-12-14")
        self.assertIn(5, ids, "interviewDate=2026-12-15 should be included as future date")

        # ------------------------------------------------------------------ #
        # 25c. _resolve_today integration: exercises the live API-read path
        #      against the mock server with a deterministic UTC instant.
        #
        # Frozen UTC instant: 2026-12-14T22:00:00Z
        #   • UTC timezone        → today = 2026-12-14
        #   • Africa/Nairobi (+3) → today = 2026-12-15  (22:00 UTC = 01:00+03 next day)
        # ------------------------------------------------------------------ #
        frozen_utc = real_datetime.datetime(2026, 12, 14, 22, 0, 0, tzinfo=real_datetime.timezone.utc)

        def _make_now_side_effect(frozen: real_datetime.datetime):
            """Return a side_effect for datetime.now that converts `frozen` into the requested tz.

            When the CLI calls ``datetime.datetime.now(tz=tz)``, this side_effect
            returns the frozen UTC instant shifted into ``tz``, so the resulting
            ``.date()`` call reflects the correct local date for that timezone.
            """

            def _now(tz=None):
                if tz is None:
                    return frozen
                # Convert the frozen UTC instant into the requested timezone.
                return frozen.astimezone(tz)

            return _now

        saved_env = os.environ.copy()
        try:
            os.environ.update(self.base_env)
            self.token_file.write_text("file.jwt.token\n", encoding="utf-8")

            # 25c-i: UTC timezone → returned date must be 2026-12-14
            self.server.state.timezone = "UTC"  # type: ignore[attr-defined]
            with mock.patch("job_tracker_cli.datetime") as dt_mock:
                dt_mock.date = real_datetime.date
                dt_mock.timezone = real_datetime.timezone
                dt_mock.datetime.now.side_effect = _make_now_side_effect(frozen_utc)
                result_date_utc = cli._resolve_today(self.base_url)
            self.assertEqual(
                result_date_utc,
                real_datetime.date(2026, 12, 14),
                "_resolve_today with UTC timezone and frozen UTC 22:00 must return 2026-12-14",
            )

            # 25c-ii: Africa/Nairobi (UTC+3) → 22:00 UTC = 01:00+03 next day → 2026-12-15
            self.server.state.timezone = "Africa/Nairobi"  # type: ignore[attr-defined]
            with mock.patch("job_tracker_cli.datetime") as dt_mock:
                dt_mock.date = real_datetime.date
                dt_mock.timezone = real_datetime.timezone
                dt_mock.datetime.now.side_effect = _make_now_side_effect(frozen_utc)
                result_date_eat = cli._resolve_today(self.base_url)
            self.assertEqual(
                result_date_eat,
                real_datetime.date(2026, 12, 15),
                "_resolve_today with Africa/Nairobi and frozen UTC 22:00 must return 2026-12-15",
            )

            # 25c-iii: Invalid timezone → ZoneInfoNotFoundError caught → falls back to UTC
            self.server.state.timezone = "Invalid/Zone"  # type: ignore[attr-defined]
            with mock.patch("job_tracker_cli.datetime") as dt_mock:
                dt_mock.date = real_datetime.date
                dt_mock.timezone = real_datetime.timezone
                dt_mock.datetime.now.side_effect = _make_now_side_effect(frozen_utc)
                result_date_invalid = cli._resolve_today(self.base_url)
            self.assertEqual(
                result_date_invalid,
                real_datetime.date(2026, 12, 14),
                "_resolve_today with invalid timezone must fall back to UTC and return 2026-12-14",
            )

        finally:
            os.environ.clear()
            os.environ.update(saved_env)

        # Also confirm the full list-apps command succeeds when the timezone is invalid.
        self.server.state.timezone = "Invalid/Zone"  # type: ignore[attr-defined]
        self.server.state.pages = [  # type: ignore[attr-defined]
            {
                "content": [
                    {
                        "id": 10,
                        "company": "FallbackTest",
                        "jobTitle": "Dev",
                        "status": "INTERVIEWING",
                        "interviewDate": "2099-01-01",
                    },
                ],
                "page": 0,
                "size": 100,
                "totalElements": 1,
                "totalPages": 1,
                "last": True,
            }
        ]
        rc, out, _ = self.run_cli(["list-apps", "--upcoming-interviews", "--json"])
        self.assertEqual(rc, 0)

        # ------------------------------------------------------------------ #
        # 25d. Preferences endpoint returns HTTP 500: fallback to UTC, no crash
        # ------------------------------------------------------------------ #
        self.server.state.mode = "500"  # type: ignore[attr-defined]
        # With mode=500, /api/auth/me returns 500. _resolve_today must not raise.
        saved_env = os.environ.copy()
        try:
            os.environ.update(self.base_env)
            self.token_file.write_text("file.jwt.token\n", encoding="utf-8")
            result_date = cli._resolve_today(self.base_url)
        finally:
            os.environ.clear()
            os.environ.update(saved_env)
        self.assertIsInstance(
            result_date,
            real_datetime.date,
            "_resolve_today must return a date when the preferences fetch fails (HTTP 500)",
        )
        self.server.state.mode = "normal"  # type: ignore[attr-defined]

        # ------------------------------------------------------------------ #
        # 25e. Yesterday / today / tomorrow boundary at UTC 2026-12-15T12:00Z
        # ------------------------------------------------------------------ #
        boundary_today = real_datetime.date(2026, 12, 15)
        self.server.state.timezone = "UTC"  # type: ignore[attr-defined]
        self.server.state.pages = [  # type: ignore[attr-defined]
            {
                "content": [
                    {"id": 14, "company": "Yesterday", "jobTitle": "Dev", "status": "INTERVIEWING", "interviewDate": "2026-12-14"},
                    {"id": 15, "company": "Today",     "jobTitle": "Dev", "status": "INTERVIEWING", "interviewDate": "2026-12-15"},
                    {"id": 16, "company": "Tomorrow",  "jobTitle": "Dev", "status": "INTERVIEWING", "interviewDate": "2026-12-16"},
                ],
                "page": 0, "size": 100, "totalElements": 3, "totalPages": 1, "last": True,
            }
        ]
        with mock.patch.object(cli, "_resolve_today", return_value=boundary_today):
            rc, out, _ = self.run_cli(["list-apps", "--upcoming-interviews", "--json"])
        self.assertEqual(rc, 0)
        result = json.loads(out)
        self.assertEqual(result["totalElements"], 2, "Only today and tomorrow should be included")
        ids = [a["id"] for a in result["content"]]
        self.assertNotIn(14, ids, "Yesterday (2026-12-14) must be excluded")
        self.assertIn(15, ids, "Today (2026-12-15) must be included")
        self.assertIn(16, ids, "Tomorrow (2026-12-16) must be included")


if __name__ == "__main__":
    unittest.main()
