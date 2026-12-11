#!/usr/bin/env python3
"""Zero-dependency CLI client for the authenticated JOB-TRRACKER Spring Boot API.

Uses Python standard library modules only. Reads the server base URL from
JOB_TRACKER_URL (default: http://localhost:8080) and bearer token from
JOB_TRACKER_TOKEN or the 0600 token file (~/.job-tracker/token or
JOB_TRACKER_TOKEN_FILE).
"""

from __future__ import annotations

import argparse
import datetime
import getpass
import http.client
import json
import mimetypes
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "http://localhost:8080"
DEFAULT_MAX_DOCUMENT_BYTES = 10 * 1024 * 1024  # 10 MB aligned with backend default
DEFAULT_MAX_IMAGE_BYTES = 5 * 1024 * 1024      # 5 MB aligned with backend default
REQUEST_TIMEOUT_SECONDS = 15

ALLOWED_DOCUMENT_EXTENSIONS = {"pdf", "doc", "docx", "txt", "rtf"}
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

JOB_STATUSES = ("APPLIED", "INTERVIEWING", "OFFER", "REJECTED")
KANBAN_STATUSES = (
    "APPLIED",
    "PHONE_SCREEN",
    "INTERVIEWING",
    "OFFER",
    "REJECTED",
    "HIRED",
)
ALLOWED_SORT_FIELDS = {
    "id",
    "company",
    "jobTitle",
    "status",
    "interviewDate",
    "createdAt",
    "updatedAt",
}

FORBIDDEN_PREFIXES = (
    "/user",
    "/signup",
    "/login",
    "/google-login",
    "/api/auth/password",
    "/api/auth/account",
    "/api/auth/google",
)
ALLOWED_EXACT_OR_PREFIXES = (
    "/api/auth/register",
    "/api/auth/login",
    "/api/auth/logout",
    "/api/auth/me",
    "/api/stats",
    "/api/dashboard",
    "/api/applications",
    "/api/uploads",
    "/api/jobs",
    "/api/images/upload",
)


class CliValidationError(ValueError):
    """Raised when CLI input or configuration fails validation."""


class CliRequestError(RuntimeError):
    """Raised when an HTTP request fails or the server is unreachable."""


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Block automatic HTTP redirects so arbitrary URLs are never followed."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


_HTTP_OPENER = urllib.request.build_opener(_NoRedirectHandler())


def get_token_file_path() -> Path:
    custom = os.environ.get("JOB_TRACKER_TOKEN_FILE", "").strip()
    if custom:
        return Path(custom).expanduser()
    return Path.home() / ".job-tracker" / "token"


def load_auth_token() -> str:
    env_token = os.environ.get("JOB_TRACKER_TOKEN", "").strip()
    if env_token:
        return env_token
    token_path = get_token_file_path()
    if token_path.is_file():
        return token_path.read_text(encoding="utf-8").strip()
    return ""


def save_auth_token(token: str) -> Path:
    token_path = get_token_file_path()
    token_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(token_path.parent, 0o700)
    except OSError:
        pass
    token_path.write_text(token.strip() + "\n", encoding="utf-8")
    try:
        os.chmod(token_path, 0o600)
    except OSError:
        pass
    return token_path


def clear_auth_token() -> None:
    token_path = get_token_file_path()
    if token_path.exists():
        token_path.unlink()


def validate_base_url(raw_url: str) -> str:
    """Validate and normalize the JOB-TRRACKER base URL."""
    url = raw_url.strip()
    if not url:
        raise CliValidationError("Server URL cannot be empty.")

    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise CliValidationError("Server URL must use http:// or https://.")
    if not parsed.netloc or not parsed.hostname:
        raise CliValidationError("Server URL must include a valid hostname.")
    if parsed.username is not None or parsed.password is not None:
        raise CliValidationError("Server URL must not contain embedded credentials.")
    if parsed.query or parsed.fragment:
        raise CliValidationError("Server URL must not contain query parameters or fragments.")

    base_path = parsed.path.rstrip("/")
    return f"{parsed.scheme}://{parsed.netloc}{base_path}"


def validate_optional_http_url(raw_url: str | None, field_name: str) -> str:
    """Validate an optional HTTP/HTTPS URL field without fetching it."""
    if not raw_url:
        return ""
    value = raw_url.strip()
    if any(ch in value for ch in ("\r", "\n")):
        raise CliValidationError(f"{field_name} contains invalid control characters.")
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise CliValidationError(f"{field_name} must be a valid http:// or https:// URL.")
    if parsed.username is not None or parsed.password is not None:
        raise CliValidationError(f"{field_name} must not contain embedded credentials.")
    return value


def validate_image_url(raw_url: str | None) -> str:
    """Validate --image-url: allow safe relative /paths or http(s) URLs."""
    if not raw_url or not raw_url.strip():
        return "/images/default-company.png"
    value = raw_url.strip()
    if any(ch in value for ch in ("\r", "\n")):
        raise CliValidationError("--image-url contains invalid control characters.")
    if value.startswith("/"):
        if value.startswith("//"):
            raise CliValidationError("--image-url cannot be a protocol-relative '//' URL.")
        return value
    return validate_optional_http_url(value, "--image-url")


def validate_iso_date(raw_date: str | None, field_name: str) -> str:
    """Validate an optional YYYY-MM-DD date string."""
    if not raw_date:
        return ""
    value = raw_date.strip()
    try:
        datetime.date.fromisoformat(value)
    except ValueError as exc:
        raise CliValidationError(
            f"{field_name} must be in YYYY-MM-DD format (got '{value}')."
        ) from exc
    return value


def validate_enum(value: str, allowed: tuple[str, ...], label: str) -> str:
    """Validate and normalize an uppercase status value."""
    normalized = value.strip().upper()
    if normalized not in allowed:
        choices = ", ".join(allowed)
        raise CliValidationError(f"Invalid {label} '{value}'. Allowed values: {choices}.")
    return normalized


def validate_positive_id(raw_id: int, label: str = "id") -> int:
    """Ensure entity IDs are positive integers."""
    if raw_id <= 0:
        raise CliValidationError(f"{label} must be a positive integer.")
    return raw_id


def validate_sort_param(raw_sort: str | None) -> str | None:
    """Validate Spring Data sort parameter (field,asc|desc)."""
    if not raw_sort or not raw_sort.strip():
        return None
    parts = [p.strip() for p in raw_sort.split(",")]
    field = parts[0]
    if field not in ALLOWED_SORT_FIELDS:
        raise CliValidationError(
            f"Unsupported sort field '{field}'. Allowed: {', '.join(sorted(ALLOWED_SORT_FIELDS))}."
        )
    if len(parts) == 2 and parts[1].lower() not in ("asc", "desc"):
        raise CliValidationError("Sort direction must be 'asc' or 'desc'.")
    if len(parts) > 2:
        raise CliValidationError("Sort parameter must be '<field>' or '<field>,<asc|desc>'.")
    return ",".join(parts)


def validate_upload_file(
    raw_path: str,
    max_bytes: int,
    allowed_extensions: set[str],
    category_label: str,
) -> Path:
    """Verify file exists, is regular non-empty file, extension allowed, and size <= max_bytes."""
    path = Path(raw_path).expanduser()
    if not path.exists():
        raise CliValidationError(f"File not found: {raw_path}")
    if not path.is_file():
        raise CliValidationError(f"Path is not a regular file: {raw_path}")

    ext = path.suffix.lstrip(".").lower()
    if ext not in allowed_extensions:
        raise CliValidationError(
            f"Unsupported {category_label} extension '.{ext}'. "
            f"Allowed: {', '.join(sorted(allowed_extensions))}."
        )

    size = path.stat().st_size
    if size <= 0:
        raise CliValidationError(f"File is empty: {raw_path}")
    if size > max_bytes:
        mb = size / (1024 * 1024)
        limit_mb = max_bytes / (1024 * 1024)
        raise CliValidationError(
            f"File '{path.name}' is {mb:.2f} MB, exceeding the {limit_mb:.2f} MB {category_label} limit."
        )
    return path


def _sanitize_filename(name: str) -> str:
    """Strip path separators, quotes, and control characters from filenames."""
    base = Path(name).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned or "upload.bin"


def _assert_allowed_path(api_path: str) -> None:
    """Enforce endpoint allowlist and explicitly block forbidden paths."""
    path_only = api_path.split("?", 1)[0]
    lower = path_only.lower()
    for forbidden in FORBIDDEN_PREFIXES:
        if lower == forbidden or lower.startswith(forbidden + "/"):
            raise CliValidationError(
                f"Access to forbidden endpoint '{path_only}' is blocked."
            )
    if not any(
        path_only == prefix or path_only.startswith(prefix + "/")
        for prefix in ALLOWED_EXACT_OR_PREFIXES
    ):
        raise CliValidationError(
            f"Endpoint '{path_only}' is not in the verified API allowlist."
        )


def _request_json(
    base_url: str,
    method: str,
    api_path: str,
    payload: dict[str, Any] | None = None,
    require_auth: bool = True,
) -> Any:
    """Send a JSON HTTP request without following redirects."""
    _assert_allowed_path(api_path)
    target_url = f"{base_url}{api_path}"

    data: bytes | None = None
    headers = {"Accept": "application/json"}
    if require_auth:
        token = load_auth_token()
        if token:
            headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"

    req = urllib.request.Request(target_url, data=data, headers=headers, method=method)
    return _execute_request(req, target_url)


def _request_multipart(
    base_url: str,
    api_path: str,
    files: list[tuple[str, Path]],
) -> Any:
    """Send a multipart/form-data file upload request without redirects."""
    _assert_allowed_path(api_path)
    target_url = f"{base_url}{api_path}"
    boundary = f"----JobTrackerBoundary{uuid.uuid4().hex}"
    body_parts: list[bytes] = []

    for field_name, file_path in files:
        safe_name = _sanitize_filename(file_path.name)
        mime_type, _ = mimetypes.guess_type(safe_name)
        content_type = mime_type or "application/octet-stream"
        file_bytes = file_path.read_bytes()

        header = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="{field_name}"; filename="{safe_name}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode("utf-8")
        body_parts.append(header)
        body_parts.append(file_bytes)
        body_parts.append(b"\r\n")

    body_parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(body_parts)

    headers = {
        "Content-Type": f"multipart/form-data; boundary={boundary}",
        "Accept": "application/json",
    }
    token = load_auth_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(target_url, data=body, headers=headers, method="POST")
    return _execute_request(req, target_url)


def _execute_request(req: urllib.request.Request, target_url: str) -> Any:
    """Execute a prepared urllib request and handle errors cleanly."""
    try:
        with _HTTP_OPENER.open(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            raw = resp.read().decode("utf-8", errors="replace").strip()
            if not raw:
                return None
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                return raw
    except urllib.error.HTTPError as exc:
        if 300 <= exc.code < 400:
            raise CliRequestError(
                f"Blocked HTTP redirect ({exc.code}) from {target_url}."
            ) from exc
        detail = ""
        try:
            raw_err = exc.read().decode("utf-8", errors="replace").strip()
            if raw_err:
                try:
                    parsed_err = json.loads(raw_err)
                    detail = parsed_err.get("message") or raw_err
                except json.JSONDecodeError:
                    detail = raw_err
        except Exception:
            detail = ""
        if exc.code == 401:
            hint = " Set JOB_TRACKER_TOKEN or run 'login' first."
            raise CliRequestError(
                f"Authentication failed (HTTP 401): {detail or 'Unauthorized.'}{hint}"
            ) from exc
        suffix = f" ({detail})" if detail else ""
        raise CliRequestError(
            f"Server returned HTTP {exc.code} {exc.reason}{suffix}"
        ) from exc
    except urllib.error.URLError as exc:
        raise CliRequestError(
            f"Unable to reach JOB-TRRACKER at {target_url}: {exc.reason}. "
            "Ensure the Spring Boot server is running and JOB_TRACKER_URL is set correctly."
        ) from exc
    except TimeoutError as exc:
        raise CliRequestError(
            f"Request timed out after {REQUEST_TIMEOUT_SECONDS}s for {target_url}."
        ) from exc
    except http.client.HTTPException as exc:
        raise CliRequestError(
            f"HTTP protocol error communicating with {target_url}: {exc}"
        ) from exc
    except OSError as exc:
        raise CliRequestError(
            f"Network/OS error communicating with {target_url}: {exc}"
        ) from exc


def _ensure_dict_response(data: Any, endpoint: str) -> dict[str, Any]:
    """Ensure an endpoint returned a JSON object (dict) rather than text/HTML/array."""
    if not isinstance(data, dict):
        raise CliRequestError(
            f"Unexpected response format from {endpoint}: expected JSON object."
        )
    return data


def _fetch_upload_limits(base_url: str) -> tuple[int, int, set[str], set[str]]:
    """Fetch configurable server upload limits with safe defaults if unavailable."""
    try:
        cfg = _request_json(base_url, "GET", "/api/uploads/config")
        if isinstance(cfg, dict):
            doc_bytes = int(cfg.get("maxDocumentBytes") or DEFAULT_MAX_DOCUMENT_BYTES)
            img_bytes = int(cfg.get("maxImageBytes") or DEFAULT_MAX_IMAGE_BYTES)
            doc_exts = set(cfg.get("allowedDocumentExtensions") or ALLOWED_DOCUMENT_EXTENSIONS)
            img_exts = set(cfg.get("allowedImageExtensions") or ALLOWED_IMAGE_EXTENSIONS)
            return doc_bytes, img_bytes, doc_exts, img_exts
    except Exception:
        pass
    return (
        DEFAULT_MAX_DOCUMENT_BYTES,
        DEFAULT_MAX_IMAGE_BYTES,
        ALLOWED_DOCUMENT_EXTENSIONS,
        ALLOWED_IMAGE_EXTENSIONS,
    )


def resolve_base_url(cli_base_url: str | None) -> str:
    """Resolve server base URL from --base-url or JOB_TRACKER_URL env var."""
    raw = cli_base_url if cli_base_url is not None else os.environ.get("JOB_TRACKER_URL", DEFAULT_BASE_URL)
    return validate_base_url(raw)


def _read_password_safely(password_stdin: bool) -> str:
    if password_stdin:
        pw = sys.stdin.readline().rstrip("\r\n")
    else:
        pw = getpass.getpass("Password: ")
    if not pw:
        raise CliValidationError("Password must not be empty.")
    return pw


def cmd_register(args: argparse.Namespace, base_url: str) -> int:
    email = args.email.strip()
    if not email or "@" not in email:
        raise CliValidationError("A valid --email is required.")
    password = _read_password_safely(args.password_stdin)
    if len(password) < 8:
        raise CliValidationError("Password must be at least 8 characters.")

    raw = _request_json(
        base_url,
        "POST",
        "/api/auth/register",
        {"email": email, "password": password},
        require_auth=False,
    )
    auth = _ensure_dict_response(raw, "/api/auth/register")
    token = str(auth.get("token") or "")
    if not token:
        raise CliRequestError("Server did not return an authentication token.")
    token_path = save_auth_token(token)
    user = auth.get("user") if isinstance(auth.get("user"), dict) else {}

    out = {"authenticated": True, "user": user, "tokenStoredAt": str(token_path)}
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"Registered and signed in as {user.get('email', email)}. Token saved securely (0600).")
    return 0


def cmd_login(args: argparse.Namespace, base_url: str) -> int:
    email = args.email.strip()
    if not email or "@" not in email:
        raise CliValidationError("A valid --email is required.")
    password = _read_password_safely(args.password_stdin)

    raw = _request_json(
        base_url,
        "POST",
        "/api/auth/login",
        {"email": email, "password": password},
        require_auth=False,
    )
    auth = _ensure_dict_response(raw, "/api/auth/login")
    token = str(auth.get("token") or "")
    if not token:
        raise CliRequestError("Server did not return an authentication token.")
    token_path = save_auth_token(token)
    user = auth.get("user") if isinstance(auth.get("user"), dict) else {}

    out = {"authenticated": True, "user": user, "tokenStoredAt": str(token_path)}
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"Signed in as {user.get('email', email)}. Token saved securely (0600).")
    return 0


def cmd_logout(args: argparse.Namespace, base_url: str) -> int:
    try:
        _request_json(base_url, "POST", "/api/auth/logout", require_auth=True)
    except CliRequestError:
        pass
    clear_auth_token()
    if args.json:
        print(json.dumps({"loggedOut": True}, indent=2))
    else:
        print("Logged out and cleared cached token.")
    return 0


def cmd_whoami(args: argparse.Namespace, base_url: str) -> int:
    raw = _request_json(base_url, "GET", "/api/auth/me")
    user = _ensure_dict_response(raw, "/api/auth/me")
    if args.json:
        print(json.dumps(user, indent=2))
    else:
        print(f"Authenticated as {user.get('email', '')} (provider={user.get('authProvider', '')})")
    return 0


def cmd_stats(args: argparse.Namespace, base_url: str) -> int:
    endpoint = "/api/dashboard" if args.source == "dashboard" else "/api/stats"
    raw_data = _request_json(base_url, "GET", endpoint)
    data = _ensure_dict_response(raw_data, endpoint)
    if args.source == "dashboard":
        stages = data.get("stages")
        if not isinstance(stages, dict):
            raise CliRequestError(
                f"Unexpected response format from {endpoint}: expected 'stages' object."
            )
    if args.json:
        print(json.dumps(data, indent=2))
        return 0

    if args.source == "dashboard":
        total = data.get("totalApplications", 0)
        stages = data["stages"]
        print(f"Total Applications : {total}")
        print(f"  Applied          : {stages.get('applied', 0)}")
        print(f"  Interviewing     : {stages.get('interviewing', 0)}")
        print(f"  Offer            : {stages.get('offer', 0)}")
        print(f"  Rejected         : {stages.get('rejected', 0)}")
    else:
        print(f"Total Applications : {data.get('total', 0)}")
        print(f"  Applied          : {data.get('applied', 0)}")
        print(f"  Interviewing     : {data.get('interviewing', 0)}")
        print(f"  Offer            : {data.get('offer', 0)}")
        print(f"  Rejected         : {data.get('rejected', 0)}")
    return 0


def _filter_upcoming_interviews(apps: list[dict[str, Any]], today: datetime.date | None = None) -> list[dict[str, Any]]:
    ref_today = today or datetime.date.today()
    out: list[dict[str, Any]] = []
    for app in apps:
        raw_date = str(app.get("interviewDate") or "").strip()
        if not raw_date:
            continue
        try:
            parsed = datetime.date.fromisoformat(raw_date)
        except ValueError:
            continue
        if parsed >= ref_today:
            out.append(app)
    return out


def cmd_list_apps(args: argparse.Namespace, base_url: str) -> int:
    params: dict[str, Any] = {
        "page": max(0, args.page),
        "size": min(max(1, args.size), 100),
    }
    if args.company:
        params["company"] = args.company.strip()
    if args.job_title:
        params["jobTitle"] = args.job_title.strip()
    if args.status:
        params["status"] = validate_enum(args.status, JOB_STATUSES, "JobStatus")
    if args.interview_date:
        params["interviewDate"] = validate_iso_date(args.interview_date, "--interview-date")
    if args.keyword:
        params["keyword"] = args.keyword.strip()
    sort_param = validate_sort_param(args.sort)
    if sort_param:
        params["sort"] = sort_param

    query = urllib.parse.urlencode(params)
    resp = _request_json(base_url, "GET", f"/api/applications?{query}")

    if isinstance(resp, dict) and isinstance(resp.get("content"), list):
        apps = resp["content"]
        page_meta = {
            "page": resp.get("page", 0),
            "size": resp.get("size", len(apps)),
            "totalElements": resp.get("totalElements", len(apps)),
            "totalPages": resp.get("totalPages", 1),
        }
    elif isinstance(resp, list):
        apps = resp
        page_meta = {"page": 0, "size": len(apps), "totalElements": len(apps), "totalPages": 1}
    else:
        raise CliRequestError("Unexpected response format from /api/applications.")

    if args.upcoming_interviews:
        apps = _filter_upcoming_interviews(apps)

    if args.json:
        if isinstance(resp, dict):
            out = dict(resp)
            out["content"] = apps
            print(json.dumps(out, indent=2))
        else:
            print(json.dumps(apps, indent=2))
        return 0

    if not apps:
        print("No matching applications found.")
        return 0

    for app in apps:
        interview = app.get("interviewDate") or "-"
        kanban_info = f" | kanban=#{app['kanbanCardId']} ({app.get('kanbanStatus', '')})" if app.get("kanbanCardId") else ""
        print(
            f"[{app.get('id', '?')}] {app.get('company', '')} — "
            f"{app.get('jobTitle', '')} | status={app.get('status', '')} | "
            f"interview={interview}{kanban_info}"
        )
        if app.get("appLink"):
            print(f"    link: {app['appLink']}")
        if app.get("notes"):
            print(f"    notes: {app['notes']}")
    print(f"Page {page_meta['page'] + 1} of {max(1, page_meta['totalPages'])} ({page_meta['totalElements']} total)")
    return 0


def cmd_get_app(args: argparse.Namespace, base_url: str) -> int:
    app_id = validate_positive_id(args.id, "--id")
    endpoint = f"/api/applications/{app_id}"
    app = _ensure_dict_response(_request_json(base_url, "GET", endpoint), endpoint)
    if args.json:
        print(json.dumps(app, indent=2))
        return 0
    print(
        f"[{app.get('id', app_id)}] {app.get('company', '')} — {app.get('jobTitle', '')} "
        f"| status={app.get('status', '')} | interview={app.get('interviewDate') or '-'}"
    )
    if app.get("kanbanCardId"):
        print(f"  kanbanCardId: {app['kanbanCardId']} ({app.get('kanbanStatus', '')})")
    if app.get("appLink"):
        print(f"  link: {app['appLink']}")
    if app.get("notes"):
        print(f"  notes: {app['notes']}")
    return 0


def _upload_optional_documents(base_url: str, resume_arg: str, cover_arg: str) -> tuple[str, str]:
    if not resume_arg and not cover_arg:
        return "", ""
    max_doc_bytes, _, allowed_doc_exts, _ = _fetch_upload_limits(base_url)
    upload_files: list[tuple[str, Path]] = []
    if resume_arg:
        upload_files.append(("resume", validate_upload_file(resume_arg, max_doc_bytes, allowed_doc_exts, "document")))
    if cover_arg:
        upload_files.append(("coverLetter", validate_upload_file(cover_arg, max_doc_bytes, allowed_doc_exts, "document")))

    upload_resp = _request_multipart(base_url, "/api/uploads", upload_files)
    if not isinstance(upload_resp, dict) or (
        "resumePath" not in upload_resp and "coverLetterPath" not in upload_resp
    ):
        raise CliRequestError("Unexpected response format from /api/uploads.")
    return str(upload_resp.get("resumePath") or ""), str(upload_resp.get("coverLetterPath") or "")


def cmd_create_app(args: argparse.Namespace, base_url: str) -> int:
    company = args.company.strip()
    job_title = args.job_title.strip()
    if not company or not job_title:
        raise CliValidationError("--company and --job-title must be non-empty.")

    status = validate_enum(args.status, JOB_STATUSES, "JobStatus")
    interview_date = validate_iso_date(args.interview_date, "--interview-date")
    app_link = validate_optional_http_url(args.app_link, "--app-link")
    resume_path, cover_path = _upload_optional_documents(base_url, args.resume, args.cover_letter)

    payload = {
        "company": company,
        "jobTitle": job_title,
        "description": (args.description or "").strip(),
        "resume": resume_path,
        "coverLetter": cover_path,
        "appLink": app_link,
        "interviewDate": interview_date,
        "notes": (args.notes or "").strip(),
        "status": status,
        "createKanbanCard": bool(args.create_kanban_card),
    }
    raw_created = _request_json(base_url, "POST", "/api/applications", payload)
    created = _ensure_dict_response(raw_created, "/api/applications")
    if args.json:
        print(json.dumps(created, indent=2))
        return 0

    extra = f" [kanban=#{created['kanbanCardId']}]" if created.get("kanbanCardId") else ""
    print(
        f"Created application #{created.get('id', '?')}: "
        f"{created.get('jobTitle', job_title)} at {created.get('company', company)} "
        f"({created.get('status', status)}){extra}"
    )
    return 0


def cmd_update_app(args: argparse.Namespace, base_url: str) -> int:
    app_id = validate_positive_id(args.id, "--id")
    company = args.company.strip()
    job_title = args.job_title.strip()
    if not company or not job_title:
        raise CliValidationError("--company and --job-title must be non-empty.")

    status = validate_enum(args.status, JOB_STATUSES, "JobStatus")
    interview_date = validate_iso_date(args.interview_date, "--interview-date")
    app_link = validate_optional_http_url(args.app_link, "--app-link")
    resume_path, cover_path = _upload_optional_documents(base_url, args.resume, args.cover_letter)

    payload = {
        "company": company,
        "jobTitle": job_title,
        "description": (args.description or "").strip(),
        "resume": resume_path,
        "coverLetter": cover_path,
        "appLink": app_link,
        "interviewDate": interview_date,
        "notes": (args.notes or "").strip(),
        "status": status,
    }
    endpoint = f"/api/applications/{app_id}"
    updated = _ensure_dict_response(_request_json(base_url, "PUT", endpoint, payload), endpoint)
    if args.json:
        print(json.dumps(updated, indent=2))
        return 0
    print(f"Updated application #{updated.get('id', app_id)} ({updated.get('status', status)}).")
    return 0


def cmd_patch_app(args: argparse.Namespace, base_url: str) -> int:
    app_id = validate_positive_id(args.id, "--id")
    payload: dict[str, Any] = {}

    if args.company is not None:
        if not args.company.strip():
            raise CliValidationError("--company cannot be blank.")
        payload["company"] = args.company.strip()
    if args.job_title is not None:
        if not args.job_title.strip():
            raise CliValidationError("--job-title cannot be blank.")
        payload["jobTitle"] = args.job_title.strip()
    if args.description is not None:
        payload["description"] = args.description.strip()
    if args.app_link is not None:
        payload["appLink"] = validate_optional_http_url(args.app_link, "--app-link")
    if args.interview_date is not None:
        payload["interviewDate"] = validate_iso_date(args.interview_date, "--interview-date")
    if args.notes is not None:
        payload["notes"] = args.notes.strip()
    if args.status is not None:
        payload["status"] = validate_enum(args.status, JOB_STATUSES, "JobStatus")

    if args.resume or args.cover_letter:
        resume_path, cover_path = _upload_optional_documents(base_url, args.resume or "", args.cover_letter or "")
        if resume_path:
            payload["resume"] = resume_path
        if cover_path:
            payload["coverLetter"] = cover_path

    if not payload:
        raise CliValidationError("Provide at least one field to update in patch-app.")

    endpoint = f"/api/applications/{app_id}"
    updated = _ensure_dict_response(_request_json(base_url, "PATCH", endpoint, payload), endpoint)
    if args.json:
        print(json.dumps(updated, indent=2))
        return 0
    print(f"Patched application #{updated.get('id', app_id)} ({updated.get('status', '')}).")
    return 0


def cmd_delete_app(args: argparse.Namespace, base_url: str) -> int:
    app_id = validate_positive_id(args.id, "--id")
    if not args.yes:
        print(
            f"Refusing to delete application #{app_id} (and any linked Kanban card) without explicit confirmation. "
            "Confirm with the user first, then re-run with --yes.",
            file=sys.stderr,
        )
        return 2

    _request_json(base_url, "DELETE", f"/api/applications/{app_id}")
    if args.json:
        print(json.dumps({"deleted": True, "id": app_id}, indent=2))
    else:
        print(f"Deleted application #{app_id}.")
    return 0


def cmd_list_jobs(args: argparse.Namespace, base_url: str) -> int:
    path = "/api/jobs"
    if args.status:
        status_q = validate_enum(args.status, KANBAN_STATUSES, "Kanban status")
        path = f"/api/jobs?status={urllib.parse.quote(status_q)}"
    jobs = _request_json(base_url, "GET", path)
    if not isinstance(jobs, list):
        raise CliRequestError("Unexpected response format from /api/jobs.")

    if args.json:
        print(json.dumps(jobs, indent=2))
        return 0

    if not jobs:
        print("No Kanban job cards found.")
        return 0

    for job in jobs:
        link_str = f" | app=#{job['applicationId']}" if job.get("applicationId") else ""
        print(
            f"[{job.get('id', '?')}] {job.get('title', '')} | "
            f"status={job.get('status', '')} | date={job.get('date', '')}{link_str}"
        )
        if job.get("notes"):
            print(f"    notes: {job['notes']}")
    return 0


def cmd_create_job(args: argparse.Namespace, base_url: str) -> int:
    title = (args.title or "").strip()
    application_id = validate_positive_id(args.application_id, "--application-id") if args.application_id is not None else None
    if not title and application_id is None:
        raise CliValidationError("Provide --title or --application-id.")

    status = validate_enum(args.status, KANBAN_STATUSES, "Kanban status") if args.status else None
    date_str = args.date.strip() if args.date else datetime.date.today().isoformat()
    image_url = validate_image_url(args.image_url)

    if args.image:
        _, max_img_bytes, _, allowed_img_exts = _fetch_upload_limits(base_url)
        img_file = validate_upload_file(args.image, max_img_bytes, allowed_img_exts, "image")
        img_resp = _request_multipart(base_url, "/api/images/upload", [("file", img_file)])
        if not isinstance(img_resp, dict) or not img_resp.get("path"):
            raise CliRequestError("Unexpected response format from /api/images/upload.")
        image_url = str(img_resp["path"])

    payload: dict[str, Any] = {
        "title": title,
        "date": date_str,
        "notes": (args.notes or "").strip(),
        "imageUrl": image_url,
    }
    if status is not None:
        payload["status"] = status
    if application_id is not None:
        payload["applicationId"] = application_id

    raw_created = _request_json(base_url, "POST", "/api/jobs", payload)
    created = _ensure_dict_response(raw_created, "/api/jobs")
    if args.json:
        print(json.dumps(created, indent=2))
        return 0

    print(
        f"Created Kanban card #{created.get('id', '?')}: "
        f"{created.get('title', title)} [{created.get('status', status or '')}]"
    )
    return 0


def cmd_move_job(args: argparse.Namespace, base_url: str) -> int:
    job_id = validate_positive_id(args.id, "--id")
    status = validate_enum(args.status, KANBAN_STATUSES, "Kanban status")
    endpoint = f"/api/jobs/{job_id}/status"
    raw_updated = _request_json(base_url, "PATCH", endpoint, {"status": status})
    updated = _ensure_dict_response(raw_updated, endpoint)
    if args.json:
        print(json.dumps(updated, indent=2))
        return 0

    print(
        f"Updated Kanban card #{updated.get('id', job_id)} "
        f"to status {updated.get('status', status)}."
    )
    return 0


def cmd_delete_job(args: argparse.Namespace, base_url: str) -> int:
    job_id = validate_positive_id(args.id, "--id")
    if not args.yes:
        print(
            f"Refusing to delete Kanban card #{job_id} without explicit confirmation. "
            "Confirm with the user first, then re-run with --yes.",
            file=sys.stderr,
        )
        return 2

    _request_json(base_url, "DELETE", f"/api/jobs/{job_id}")
    if args.json:
        print(json.dumps({"deleted": True, "id": job_id}, indent=2))
    else:
        print(f"Deleted Kanban card #{job_id}.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="job_tracker_cli.py",
        description="CLI client for the authenticated JOB-TRRACKER Spring Boot REST API.",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="Override JOB_TRACKER_URL (default: http://localhost:8080).",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # register
    p_reg = subparsers.add_parser("register", help="Register a new user account and store JWT safely.")
    p_reg.add_argument("--email", required=True, help="Account email.")
    p_reg.add_argument("--password-stdin", action="store_true", help="Read password from stdin instead of prompt.")
    p_reg.add_argument("--json", action="store_true", help="Print JSON output.")
    p_reg.set_defaults(func=cmd_register)

    # login
    p_login = subparsers.add_parser("login", help="Log in and store JWT safely.")
    p_login.add_argument("--email", required=True, help="Account email.")
    p_login.add_argument("--password-stdin", action="store_true", help="Read password from stdin instead of prompt.")
    p_login.add_argument("--json", action="store_true", help="Print JSON output.")
    p_login.set_defaults(func=cmd_login)

    # logout
    p_logout = subparsers.add_parser("logout", help="Log out and clear cached JWT.")
    p_logout.add_argument("--json", action="store_true", help="Print JSON output.")
    p_logout.set_defaults(func=cmd_logout)

    # whoami
    p_whoami = subparsers.add_parser("whoami", help="Verify active authentication via /api/auth/me.")
    p_whoami.add_argument("--json", action="store_true", help="Print JSON output.")
    p_whoami.set_defaults(func=cmd_whoami)

    # stats
    p_stats = subparsers.add_parser("stats", help="Retrieve authenticated user dashboard statistics.")
    p_stats.add_argument(
        "--source",
        choices=("stats", "dashboard"),
        default="stats",
        help="Choose /api/stats (default) or /api/dashboard.",
    )
    p_stats.add_argument("--json", action="store_true", help="Print JSON output.")
    p_stats.set_defaults(func=cmd_stats)

    # list-apps
    p_list_apps = subparsers.add_parser("list-apps", help="List, search, filter, and paginate applications.")
    p_list_apps.add_argument("--company", help="Filter by company substring (server-side).")
    p_list_apps.add_argument("--job-title", help="Filter by job title substring (server-side).")
    p_list_apps.add_argument("--status", help=f"Filter by JobStatus: {', '.join(JOB_STATUSES)}.")
    p_list_apps.add_argument("--interview-date", help="Filter by exact interview date (YYYY-MM-DD).")
    p_list_apps.add_argument("--keyword", help="Search keyword across application fields (server-side).")
    p_list_apps.add_argument("--page", type=int, default=0, help="Zero-based page index (default: 0).")
    p_list_apps.add_argument("--size", type=int, default=20, help="Page size 1..100 (default: 20).")
    p_list_apps.add_argument("--sort", default="id,desc", help="Sort field[,asc|desc] (default: id,desc).")
    p_list_apps.add_argument(
        "--upcoming-interviews",
        action="store_true",
        help="Filter returned results to interviewDate >= today.",
    )
    p_list_apps.add_argument("--json", action="store_true", help="Print JSON output.")
    p_list_apps.set_defaults(func=cmd_list_apps)

    # get-app
    p_get_app = subparsers.add_parser("get-app", help="Fetch a single application by ID.")
    p_get_app.add_argument("--id", type=int, required=True, help="Application ID.")
    p_get_app.add_argument("--json", action="store_true", help="Print JSON output.")
    p_get_app.set_defaults(func=cmd_get_app)

    # create-app
    p_create_app = subparsers.add_parser("create-app", help="Create a new job application.")
    p_create_app.add_argument("--company", required=True, help="Company name.")
    p_create_app.add_argument("--job-title", required=True, help="Job title.")
    p_create_app.add_argument("--description", default="", help="Job description.")
    p_create_app.add_argument("--app-link", default="", help="Application URL (http/https).")
    p_create_app.add_argument(
        "--status",
        default="APPLIED",
        help=f"JobStatus (default: APPLIED). Allowed: {', '.join(JOB_STATUSES)}.",
    )
    p_create_app.add_argument("--interview-date", default="", help="Interview date (YYYY-MM-DD).")
    p_create_app.add_argument("--notes", default="", help="Application notes.")
    p_create_app.add_argument("--resume", default="", help="Path to resume file.")
    p_create_app.add_argument("--cover-letter", default="", help="Path to cover letter file.")
    p_create_app.add_argument("--create-kanban-card", action="store_true", help="Also create linked Kanban card.")
    p_create_app.add_argument("--json", action="store_true", help="Print JSON output.")
    p_create_app.set_defaults(func=cmd_create_app)

    # update-app (PUT)
    p_update_app = subparsers.add_parser("update-app", help="Replace an application via PUT.")
    p_update_app.add_argument("--id", type=int, required=True, help="Application ID.")
    p_update_app.add_argument("--company", required=True, help="Company name.")
    p_update_app.add_argument("--job-title", required=True, help="Job title.")
    p_update_app.add_argument("--description", default="", help="Job description.")
    p_update_app.add_argument("--app-link", default="", help="Application URL (http/https).")
    p_update_app.add_argument(
        "--status",
        default="APPLIED",
        help=f"JobStatus (default: APPLIED). Allowed: {', '.join(JOB_STATUSES)}.",
    )
    p_update_app.add_argument("--interview-date", default="", help="Interview date (YYYY-MM-DD).")
    p_update_app.add_argument("--notes", default="", help="Application notes.")
    p_update_app.add_argument("--resume", default="", help="Path to new resume file.")
    p_update_app.add_argument("--cover-letter", default="", help="Path to new cover letter file.")
    p_update_app.add_argument("--json", action="store_true", help="Print JSON output.")
    p_update_app.set_defaults(func=cmd_update_app)

    # patch-app (PATCH)
    p_patch_app = subparsers.add_parser("patch-app", help="Partially update an application via PATCH.")
    p_patch_app.add_argument("--id", type=int, required=True, help="Application ID.")
    p_patch_app.add_argument("--company", default=None, help="Updated company name.")
    p_patch_app.add_argument("--job-title", default=None, help="Updated job title.")
    p_patch_app.add_argument("--description", default=None, help="Updated description.")
    p_patch_app.add_argument("--app-link", default=None, help="Updated application URL.")
    p_patch_app.add_argument("--status", default=None, help=f"Updated JobStatus: {', '.join(JOB_STATUSES)}.")
    p_patch_app.add_argument("--interview-date", default=None, help="Updated interview date (YYYY-MM-DD).")
    p_patch_app.add_argument("--notes", default=None, help="Updated notes.")
    p_patch_app.add_argument("--resume", default=None, help="Path to new resume file.")
    p_patch_app.add_argument("--cover-letter", default=None, help="Path to new cover letter file.")
    p_patch_app.add_argument("--json", action="store_true", help="Print JSON output.")
    p_patch_app.set_defaults(func=cmd_patch_app)

    # delete-app
    p_delete_app = subparsers.add_parser(
        "delete-app",
        help="Delete an application (requires --yes after explicit user confirmation).",
    )
    p_delete_app.add_argument("--id", type=int, required=True, help="Application ID.")
    p_delete_app.add_argument("--yes", action="store_true", help="Confirm deletion after explicit user approval.")
    p_delete_app.add_argument("--json", action="store_true", help="Print JSON output.")
    p_delete_app.set_defaults(func=cmd_delete_app)

    # list-jobs
    p_list_jobs = subparsers.add_parser("list-jobs", help="Retrieve Kanban job cards.")
    p_list_jobs.add_argument("--status", help=f"Filter by Kanban status: {', '.join(KANBAN_STATUSES)}.")
    p_list_jobs.add_argument("--json", action="store_true", help="Print JSON output.")
    p_list_jobs.set_defaults(func=cmd_list_jobs)

    # create-job
    p_create_job = subparsers.add_parser("create-job", help="Create a Kanban card.")
    p_create_job.add_argument("--title", default="", help="Card title (optional if --application-id is provided).")
    p_create_job.add_argument("--notes", default="", help="Optional notes.")
    p_create_job.add_argument("--date", default="", help="Card date string (default: today).")
    p_create_job.add_argument(
        "--status",
        default="",
        help=f"Kanban status. Allowed: {', '.join(KANBAN_STATUSES)}.",
    )
    p_create_job.add_argument("--application-id", type=int, default=None, help="Link to existing AppUser ID.")
    p_create_job.add_argument("--image", default="", help="Optional company image file.")
    p_create_job.add_argument(
        "--image-url",
        default="/images/default-company.png",
        help="Fallback image URL when --image is omitted.",
    )
    p_create_job.add_argument("--json", action="store_true", help="Print JSON output.")
    p_create_job.set_defaults(func=cmd_create_job)

    # move-job
    p_move_job = subparsers.add_parser("move-job", help="Update a Kanban card's status.")
    p_move_job.add_argument("--id", type=int, required=True, help="Kanban card ID.")
    p_move_job.add_argument("--status", required=True, help=f"New Kanban status: {', '.join(KANBAN_STATUSES)}.")
    p_move_job.add_argument("--json", action="store_true", help="Print JSON output.")
    p_move_job.set_defaults(func=cmd_move_job)

    # delete-job
    p_delete_job = subparsers.add_parser(
        "delete-job",
        help="Delete a Kanban card (requires --yes after user confirmation).",
    )
    p_delete_job.add_argument("--id", type=int, required=True, help="Kanban card ID.")
    p_delete_job.add_argument("--yes", action="store_true", help="Confirm deletion after explicit user approval.")
    p_delete_job.add_argument("--json", action="store_true", help="Print JSON output.")
    p_delete_job.set_defaults(func=cmd_delete_job)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        base_url = resolve_base_url(args.base_url)
        return int(args.func(args, base_url))
    except CliValidationError as exc:
        print(f"Validation error: {exc}", file=sys.stderr)
        return 2
    except CliRequestError as exc:
        print(f"Request error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
