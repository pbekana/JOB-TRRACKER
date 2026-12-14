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
import zoneinfo
from pathlib import Path
from typing import Any

DEFAULT_BASE_URL = "http://localhost:8080"
DEFAULT_MAX_DOCUMENT_BYTES = 10 * 1024 * 1024  # 10 MB aligned with backend default
DEFAULT_MAX_IMAGE_BYTES = 5 * 1024 * 1024      # 5 MB aligned with backend default
REQUEST_TIMEOUT_SECONDS = 15
MAX_UPCOMING_SCAN_PAGES = 100

MAX_COMPANY_LEN = 150
MAX_JOB_TITLE_LEN = 150
MAX_CARD_TITLE_LEN = 200
MAX_DESCRIPTION_LEN = 50_000
MAX_NOTES_LEN = 20_000
MAX_APP_LINK_LEN = 1024
MAX_IMAGE_URL_LEN = 512
MAX_DATE_LEN = 32
MAX_TIME_LEN = 16
MAX_TIMEZONE_LEN = 64

ALLOWED_DOCUMENT_EXTENSIONS = {"pdf", "doc", "docx", "txt", "rtf"}
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

SUPPORTED_LANGUAGES = ("en", "es")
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
    "/api/auth/preferences",
    "/api/stats",
    "/api/dashboard",
    "/api/applications",
    "/api/uploads",
    "/api/jobs",
    "/api/images/upload",
    "/api/timeline",
    "/api/notifications",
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


def validate_max_length(value: str, max_len: int, field_name: str) -> str:
    """Validate that a string field does not exceed the backend maximum length."""
    if len(value) > max_len:
        raise CliValidationError(
            f"{field_name} must be at most {max_len} characters (got {len(value)})."
        )
    return value


def validate_optional_http_url(
    raw_url: str | None,
    field_name: str,
    max_len: int = MAX_APP_LINK_LEN,
) -> str:
    """Validate an optional HTTP/HTTPS URL field without fetching it."""
    if not raw_url:
        return ""
    value = raw_url.strip()
    if any(ch in value for ch in ("\r", "\n")):
        raise CliValidationError(f"{field_name} contains invalid control characters.")
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise CliValidationError(f"{field_name} must be a valid http:// or https:// URL.")
    if parsed.username is not None or parsed.password is not None:
        raise CliValidationError(f"{field_name} must not contain embedded credentials.")
    normalized = re.sub(
        r"^(https?)://",
        lambda m: m.group(1).lower() + "://",
        value,
        count=1,
        flags=re.IGNORECASE,
    )
    return validate_max_length(normalized, max_len, field_name)


def validate_image_url(raw_url: str | None) -> str:
    """Validate --image-url: allow safe relative /paths or http(s) URLs."""
    if not raw_url or not raw_url.strip():
        return "/images/default-company.png"
    value = raw_url.strip()
    if any(ch in value for ch in ("\r", "\n")):
        raise CliValidationError("--image-url contains invalid control characters.")
    if value.startswith("/"):
        if len(value) < 2 or value.startswith("//") or ".." in value:
            raise CliValidationError("--image-url must be a valid relative '/path' without '..' or '//'.")
        return validate_max_length(value, MAX_IMAGE_URL_LEN, "--image-url")
    return validate_optional_http_url(value, "--image-url", max_len=MAX_IMAGE_URL_LEN)


def validate_iso_date(raw_date: str | None, field_name: str) -> str:
    """Validate an optional YYYY-MM-DD date string."""
    if not raw_date:
        return ""
    value = validate_max_length(raw_date.strip(), MAX_DATE_LEN, field_name)
    try:
        datetime.date.fromisoformat(value)
    except ValueError as exc:
        raise CliValidationError(
            f"{field_name} must be in YYYY-MM-DD format (got '{value}')."
        ) from exc
    return value


def validate_iso_time(raw_time: str | None, field_name: str) -> str:
    """Validate an optional 24-hour HH:mm time string."""
    if not raw_time:
        return ""
    value = validate_max_length(raw_time.strip(), MAX_TIME_LEN, field_name)
    if value and not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", value):
        raise CliValidationError(f"{field_name} must be in HH:mm 24-hour format (got '{value}').")
    return value


def validate_language(raw_lang: str) -> str:
    """Validate a supported UI language code ('en' or 'es')."""
    normalized = (raw_lang or "").strip().lower()
    if normalized not in SUPPORTED_LANGUAGES:
        choices = ", ".join(SUPPORTED_LANGUAGES)
        raise CliValidationError(f"Invalid language '{raw_lang}'. Allowed values: {choices}.")
    return normalized


def validate_timezone(raw_tz: str) -> str:
    """Validate an IANA timezone identifier without network calls."""
    tz = validate_max_length((raw_tz or "").strip(), MAX_TIMEZONE_LEN, "--timezone")
    if not tz or any(ch.isspace() for ch in tz):
        raise CliValidationError("--timezone must be a valid non-empty IANA timezone identifier (e.g. 'UTC' or 'Europe/Madrid').")
    try:
        zoneinfo.ZoneInfo(tz)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError) as exc:
        raise CliValidationError(f"Invalid IANA timezone '{tz}'.") from exc
    return tz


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


def _execute_raw(req: urllib.request.Request, target_url: str) -> tuple[bytes, str]:
    """Execute a prepared urllib request and return raw response bytes + content-type."""
    try:
        with _HTTP_OPENER.open(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            content_type = str(resp.headers.get("Content-Type") or "")
            return resp.read(), content_type
    except urllib.error.HTTPError as exc:
        if 300 <= exc.code < 400:
            raise CliRequestError(
                f"Blocked HTTP redirect ({exc.code}) from {target_url}."
            ) from exc
        detail = _format_http_error_detail(exc)
        if exc.code == 401:
            hint = " Set JOB_TRACKER_TOKEN or run 'login' first."
            raise CliRequestError(
                f"Authentication failed (HTTP 401): {detail or 'Unauthorized.'}{hint}"
            ) from exc
        reason_part = f" {exc.reason.strip()}" if exc.reason and exc.reason.strip() else ""
        suffix = f" ({detail})" if detail else ""
        raise CliRequestError(
            f"Server returned HTTP {exc.code}{reason_part}{suffix}"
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


def _execute_request(req: urllib.request.Request, target_url: str) -> Any:
    """Execute a prepared urllib request and decode JSON/text output cleanly."""
    raw_bytes, _ = _execute_raw(req, target_url)
    raw = raw_bytes.decode("utf-8", errors="replace").strip()
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _request_bytes(base_url: str, api_path: str, accept: str = "application/pdf") -> tuple[bytes, str]:
    """Send an authenticated GET request expecting binary bytes (no redirects)."""
    _assert_allowed_path(api_path)
    target_url = f"{base_url}{api_path}"
    headers = {"Accept": accept}
    token = load_auth_token()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(target_url, headers=headers, method="GET")
    return _execute_raw(req, target_url)


def _format_http_error_detail(exc: urllib.error.HTTPError) -> str:
    """Extract readable message and fieldErrors from an HTTPError body safely."""
    try:
        raw_err = exc.read().decode("utf-8", errors="replace").strip()
    except Exception:
        return ""
    if not raw_err:
        return ""
    try:
        parsed_err = json.loads(raw_err)
    except json.JSONDecodeError:
        return raw_err
    if not isinstance(parsed_err, dict):
        return raw_err

    msg = str(parsed_err.get("message") or "").strip()
    field_errors = parsed_err.get("fieldErrors")
    if isinstance(field_errors, dict) and field_errors:
        formatted_fields = "; ".join(f"{k}: {v}" for k, v in field_errors.items())
        if msg:
            return f"{msg} [{formatted_fields}]"
        return formatted_fields
    return msg or raw_err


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


def _env_token_present() -> bool:
    return bool(os.environ.get("JOB_TRACKER_TOKEN", "").strip())


def cmd_register(args: argparse.Namespace, base_url: str) -> int:
    email = validate_max_length(args.email.strip(), 255, "--email")
    if not email or "@" not in email:
        raise CliValidationError("A valid --email is required.")
    password = _read_password_safely(args.password_stdin)
    if len(password) < 8 or len(password) > 128:
        raise CliValidationError("Password must be between 8 and 128 characters.")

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
    env_override = _env_token_present()
    if env_override:
        print(
            "Warning: JOB_TRACKER_TOKEN is set in the environment and takes precedence over the saved token file until unset.",
            file=sys.stderr,
        )

    out: dict[str, Any] = {"authenticated": True, "user": user, "tokenStoredAt": str(token_path)}
    if env_override:
        out["envTokenOverride"] = True
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        print(f"Registered and signed in as {user.get('email', email)}. Token saved securely (0600).")
    return 0


def cmd_login(args: argparse.Namespace, base_url: str) -> int:
    email = validate_max_length(args.email.strip(), 255, "--email")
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
    env_override = _env_token_present()
    if env_override:
        print(
            "Warning: JOB_TRACKER_TOKEN is set in the environment and takes precedence over the saved token file until unset.",
            file=sys.stderr,
        )

    out: dict[str, Any] = {"authenticated": True, "user": user, "tokenStoredAt": str(token_path)}
    if env_override:
        out["envTokenOverride"] = True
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
    env_still_set = _env_token_present()
    if env_still_set:
        print(
            "Warning: Cleared cached token file, but JOB_TRACKER_TOKEN is still set in the environment and will continue to be used until unset.",
            file=sys.stderr,
        )
    out: dict[str, Any] = {"loggedOut": True}
    if env_still_set:
        out["envTokenStillSet"] = True
    if args.json:
        print(json.dumps(out, indent=2))
    else:
        print("Logged out and cleared cached token.")
    return 0


def cmd_whoami(args: argparse.Namespace, base_url: str) -> int:
    raw = _request_json(base_url, "GET", "/api/auth/me")
    user = _ensure_dict_response(raw, "/api/auth/me")
    if args.json:
        print(json.dumps(user, indent=2))
    else:
        lang = user.get("preferredLanguage", "")
        tz = user.get("timezone", "")
        extra = f", lang={lang}, timezone={tz}" if (lang or tz) else ""
        print(f"Authenticated as {user.get('email', '')} (provider={user.get('authProvider', '')}{extra})")
    return 0


def cmd_get_preferences(args: argparse.Namespace, base_url: str) -> int:
    raw = _request_json(base_url, "GET", "/api/auth/me")
    user = _ensure_dict_response(raw, "/api/auth/me")
    prefs = {
        "email": user.get("email", ""),
        "preferredLanguage": user.get("preferredLanguage", "en"),
        "timezone": user.get("timezone", "UTC"),
    }
    if args.json:
        print(json.dumps(prefs, indent=2))
        return 0
    print(f"Language : {prefs['preferredLanguage']}")
    print(f"Timezone : {prefs['timezone']}")
    return 0


def cmd_set_preferences(args: argparse.Namespace, base_url: str) -> int:
    payload: dict[str, Any] = {}
    if args.language is not None:
        payload["preferredLanguage"] = validate_language(args.language)
    if args.timezone is not None:
        payload["timezone"] = validate_timezone(args.timezone)
    if not payload:
        raise CliValidationError("Provide --language and/or --timezone to update preferences.")

    updated = _ensure_dict_response(
        _request_json(base_url, "PUT", "/api/auth/preferences", payload),
        "/api/auth/preferences",
    )
    if args.json:
        print(json.dumps(updated, indent=2))
        return 0
    print(
        f"Updated preferences: language={updated.get('preferredLanguage', '')}, "
        f"timezone={updated.get('timezone', '')}."
    )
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
        weekly = data.get("weeklyActivity")
        if isinstance(weekly, dict):
            day_order = [("mon", "Mon"), ("tue", "Tue"), ("wed", "Wed"), ("thu", "Thu"), ("fri", "Fri"), ("sat", "Sat"), ("sun", "Sun")]
            summary = ", ".join(f"{label}={weekly.get(key, 0)}" for key, label in day_order)
            print(f"Weekly Activity    : {summary}")
    else:
        print(f"Total Applications : {data.get('total', 0)}")
        print(f"  Applied          : {data.get('applied', 0)}")
        print(f"  Interviewing     : {data.get('interviewing', 0)}")
        print(f"  Offer            : {data.get('offer', 0)}")
        print(f"  Rejected         : {data.get('rejected', 0)}")
    return 0


def _resolve_today(base_url: str) -> datetime.date:
    """Return today's date in the user's configured timezone, falling back to UTC."""
    try:
        raw = _request_json(base_url, "GET", "/api/auth/me")
        if isinstance(raw, dict):
            tz_str = str(raw.get("timezone") or "").strip()
            if tz_str:
                tz = zoneinfo.ZoneInfo(tz_str)
                return datetime.datetime.now(tz=tz).date()
    except Exception:
        pass
    return datetime.datetime.now(tz=datetime.timezone.utc).date()


def _filter_upcoming_interviews(apps: list[dict[str, Any]], today: datetime.date | None = None) -> list[dict[str, Any]]:
    ref_today = today if today is not None else datetime.datetime.now(tz=datetime.timezone.utc).date()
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


def _build_application_query_params(args: argparse.Namespace) -> dict[str, Any]:
    params: dict[str, Any] = {}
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
    return params


def _fetch_all_upcoming_interviews(
    base_url: str,
    base_params: dict[str, Any],
) -> tuple[list[dict[str, Any]], bool]:
    """Scan server pages sequentially to compute accurate upcoming-interview results."""
    today = _resolve_today(base_url)
    filtered_all: list[dict[str, Any]] = []
    truncated = False

    for scan_page in range(MAX_UPCOMING_SCAN_PAGES):
        page_params = dict(base_params)
        page_params["page"] = scan_page
        page_params["size"] = 100
        query = urllib.parse.urlencode(page_params)
        resp = _request_json(base_url, "GET", f"/api/applications?{query}")

        if isinstance(resp, list):
            filtered_all.extend(_filter_upcoming_interviews(resp, today=today))
            break
        if not isinstance(resp, dict) or not isinstance(resp.get("content"), list):
            raise CliRequestError("Unexpected response format from /api/applications.")

        batch = resp["content"]
        filtered_all.extend(_filter_upcoming_interviews(batch, today=today))

        raw_total_pages = resp.get("totalPages")
        total_pages = int(raw_total_pages) if raw_total_pages is not None else 1
        is_last = bool(resp["last"]) if "last" in resp else (scan_page + 1 >= total_pages)

        if not batch or is_last or (total_pages > 0 and scan_page + 1 >= total_pages):
            break
        if scan_page + 1 >= MAX_UPCOMING_SCAN_PAGES:
            truncated = True
            break

    return filtered_all, truncated


def cmd_list_apps(args: argparse.Namespace, base_url: str) -> int:
    req_page = max(0, args.page)
    req_size = min(max(1, args.size), 100)
    base_params = _build_application_query_params(args)

    if args.upcoming_interviews:
        filtered_all, truncated = _fetch_all_upcoming_interviews(base_url, base_params)
        total_elements = len(filtered_all)
        total_pages = (total_elements + req_size - 1) // req_size if total_elements > 0 else 0
        start = req_page * req_size
        apps = filtered_all[start : start + req_size]
        page_meta: dict[str, Any] = {
            "page": req_page,
            "size": req_size,
            "totalElements": total_elements,
            "totalPages": total_pages,
            "first": req_page == 0,
            "last": (req_page + 1 >= total_pages) if total_pages > 0 else True,
            "filteredByUpcomingInterviews": True,
        }
        if truncated:
            page_meta["truncated"] = True
            print(
                f"Note: Upcoming interview scan capped at {MAX_UPCOMING_SCAN_PAGES} pages "
                f"({MAX_UPCOMING_SCAN_PAGES * 100} records); results may be truncated.",
                file=sys.stderr,
            )

        if args.json:
            out = dict(page_meta)
            out["content"] = apps
            print(json.dumps(out, indent=2))
            return 0
    else:
        params = dict(base_params)
        params["page"] = req_page
        params["size"] = req_size
        query = urllib.parse.urlencode(params)
        resp = _request_json(base_url, "GET", f"/api/applications?{query}")

        if isinstance(resp, dict) and isinstance(resp.get("content"), list):
            apps = resp["content"]
            page_meta = {
                "page": resp.get("page", req_page),
                "size": resp.get("size", len(apps)),
                "totalElements": resp.get("totalElements", len(apps)),
                "totalPages": resp.get("totalPages", 1),
            }
        elif isinstance(resp, list):
            apps = resp
            page_meta = {"page": 0, "size": len(apps), "totalElements": len(apps), "totalPages": 1}
        else:
            raise CliRequestError("Unexpected response format from /api/applications.")

        if args.json:
            if isinstance(resp, dict):
                out = dict(resp)
                out["content"] = apps
                print(json.dumps(out, indent=2))
            else:
                print(json.dumps(apps, indent=2))
            return 0

    if not apps:
        if args.upcoming_interviews and page_meta["totalElements"] > 0:
            print(
                f"No upcoming interviews on page {req_page + 1} "
                f"({page_meta['totalElements']} total across {max(1, page_meta['totalPages'])} pages)."
            )
        else:
            print("No matching applications found.")
        return 0

    for app in apps:
        interview_date = app.get("interviewDate") or "-"
        interview_time = app.get("interviewTime") or ""
        interview = f"{interview_date} {interview_time}".strip() if (interview_date != "-" and interview_time) else interview_date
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
    label = "total upcoming interviews" if args.upcoming_interviews else "total"
    print(f"Page {page_meta['page'] + 1} of {max(1, page_meta['totalPages'])} ({page_meta['totalElements']} {label})")
    return 0


def cmd_get_app(args: argparse.Namespace, base_url: str) -> int:
    app_id = validate_positive_id(args.id, "--id")
    endpoint = f"/api/applications/{app_id}"
    app = _ensure_dict_response(_request_json(base_url, "GET", endpoint), endpoint)
    if args.json:
        print(json.dumps(app, indent=2))
        return 0
    interview_date = app.get("interviewDate") or "-"
    interview_time = app.get("interviewTime") or ""
    interview = f"{interview_date} {interview_time}".strip() if (interview_date != "-" and interview_time) else interview_date
    print(
        f"[{app.get('id', app_id)}] {app.get('company', '')} — {app.get('jobTitle', '')} "
        f"| status={app.get('status', '')} | interview={interview}"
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
    validate_max_length(company, MAX_COMPANY_LEN, "--company")
    validate_max_length(job_title, MAX_JOB_TITLE_LEN, "--job-title")
    description = validate_max_length((args.description or "").strip(), MAX_DESCRIPTION_LEN, "--description")
    notes = validate_max_length((args.notes or "").strip(), MAX_NOTES_LEN, "--notes")

    status = validate_enum(args.status, JOB_STATUSES, "JobStatus")
    interview_date = validate_iso_date(args.interview_date, "--interview-date")
    interview_time = validate_iso_time(args.interview_time, "--interview-time")
    app_link = validate_optional_http_url(args.app_link, "--app-link")
    resume_path, cover_path = _upload_optional_documents(base_url, args.resume, args.cover_letter)

    payload = {
        "company": company,
        "jobTitle": job_title,
        "description": description,
        "resume": resume_path,
        "coverLetter": cover_path,
        "appLink": app_link,
        "interviewDate": interview_date,
        "interviewTime": interview_time,
        "notes": notes,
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
    validate_max_length(company, MAX_COMPANY_LEN, "--company")
    validate_max_length(job_title, MAX_JOB_TITLE_LEN, "--job-title")
    description = validate_max_length((args.description or "").strip(), MAX_DESCRIPTION_LEN, "--description")
    notes = validate_max_length((args.notes or "").strip(), MAX_NOTES_LEN, "--notes")

    status = validate_enum(args.status, JOB_STATUSES, "JobStatus")
    interview_date = validate_iso_date(args.interview_date, "--interview-date")
    interview_time = validate_iso_time(args.interview_time, "--interview-time")
    app_link = validate_optional_http_url(args.app_link, "--app-link")
    resume_path, cover_path = _upload_optional_documents(base_url, args.resume, args.cover_letter)

    payload = {
        "company": company,
        "jobTitle": job_title,
        "description": description,
        "resume": resume_path,
        "coverLetter": cover_path,
        "appLink": app_link,
        "interviewDate": interview_date,
        "interviewTime": interview_time,
        "notes": notes,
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
        company_val = args.company.strip()
        if not company_val:
            raise CliValidationError("--company cannot be blank.")
        payload["company"] = validate_max_length(company_val, MAX_COMPANY_LEN, "--company")
    if args.job_title is not None:
        job_title_val = args.job_title.strip()
        if not job_title_val:
            raise CliValidationError("--job-title cannot be blank.")
        payload["jobTitle"] = validate_max_length(job_title_val, MAX_JOB_TITLE_LEN, "--job-title")
    if args.description is not None:
        payload["description"] = validate_max_length(args.description.strip(), MAX_DESCRIPTION_LEN, "--description")
    if args.app_link is not None:
        payload["appLink"] = validate_optional_http_url(args.app_link, "--app-link")
    if args.interview_date is not None:
        payload["interviewDate"] = validate_iso_date(args.interview_date, "--interview-date")
    if args.interview_time is not None:
        payload["interviewTime"] = validate_iso_time(args.interview_time, "--interview-time")
    if args.notes is not None:
        payload["notes"] = validate_max_length(args.notes.strip(), MAX_NOTES_LEN, "--notes")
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


def _upload_optional_card_image(base_url: str, image_path_arg: str) -> str:
    _, max_img_bytes, _, allowed_img_exts = _fetch_upload_limits(base_url)
    img_file = validate_upload_file(image_path_arg, max_img_bytes, allowed_img_exts, "image")
    img_resp = _request_multipart(base_url, "/api/images/upload", [("file", img_file)])
    if not isinstance(img_resp, dict) or not img_resp.get("path"):
        raise CliRequestError("Unexpected response format from /api/images/upload.")
    return validate_max_length(str(img_resp["path"]), MAX_IMAGE_URL_LEN, "uploaded image path")


def cmd_create_job(args: argparse.Namespace, base_url: str) -> int:
    title = validate_max_length((args.title or "").strip(), MAX_CARD_TITLE_LEN, "--title")
    application_id = validate_positive_id(args.application_id, "--application-id") if args.application_id is not None else None
    if not title and application_id is None:
        raise CliValidationError("Provide --title or --application-id.")

    status = validate_enum(args.status, KANBAN_STATUSES, "Kanban status") if args.status else None
    date_str = validate_iso_date(args.date, "--date") if args.date else datetime.date.today().isoformat()
    notes = validate_max_length((args.notes or "").strip(), MAX_NOTES_LEN, "--notes")
    image_url = validate_image_url(args.image_url)

    if args.image:
        image_url = _upload_optional_card_image(base_url, args.image)

    payload: dict[str, Any] = {
        "title": title,
        "date": date_str,
        "notes": notes,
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


def cmd_update_job(args: argparse.Namespace, base_url: str) -> int:
    job_id = validate_positive_id(args.id, "--id")
    title = (args.title or "").strip()
    if not title:
        raise CliValidationError("--title cannot be blank in update-job.")
    validate_max_length(title, MAX_CARD_TITLE_LEN, "--title")

    date_str = validate_iso_date(args.date, "--date") if args.date else datetime.date.today().isoformat()
    notes = validate_max_length((args.notes or "").strip(), MAX_NOTES_LEN, "--notes")
    image_url = validate_image_url(args.image_url)
    if args.image:
        image_url = _upload_optional_card_image(base_url, args.image)

    payload: dict[str, Any] = {
        "title": title,
        "date": date_str,
        "notes": notes,
        "imageUrl": image_url,
    }
    if args.status:
        payload["status"] = validate_enum(args.status, KANBAN_STATUSES, "Kanban status")

    endpoint = f"/api/jobs/{job_id}"
    updated = _ensure_dict_response(_request_json(base_url, "PUT", endpoint, payload), endpoint)
    if args.json:
        print(json.dumps(updated, indent=2))
        return 0
    print(f"Updated Kanban card #{updated.get('id', job_id)}: {updated.get('title', title)} [{updated.get('status', '')}]")
    return 0


def cmd_patch_job(args: argparse.Namespace, base_url: str) -> int:
    job_id = validate_positive_id(args.id, "--id")
    payload: dict[str, Any] = {}

    if args.title is not None:
        title_val = args.title.strip()
        if not title_val:
            raise CliValidationError("--title cannot be blank.")
        payload["title"] = validate_max_length(title_val, MAX_CARD_TITLE_LEN, "--title")
    if args.date is not None:
        payload["date"] = validate_iso_date(args.date, "--date")
    if args.notes is not None:
        payload["notes"] = validate_max_length(args.notes.strip(), MAX_NOTES_LEN, "--notes")
    if args.status is not None:
        payload["status"] = validate_enum(args.status, KANBAN_STATUSES, "Kanban status")

    if args.remove_image:
        payload["imageUrl"] = ""
    elif args.image:
        payload["imageUrl"] = _upload_optional_card_image(base_url, args.image)
    elif args.image_url is not None:
        raw_url = args.image_url.strip()
        payload["imageUrl"] = "" if raw_url == "" else validate_image_url(raw_url)

    if not payload:
        raise CliValidationError("Provide at least one field to update in patch-job.")

    endpoint = f"/api/jobs/{job_id}"
    updated = _ensure_dict_response(_request_json(base_url, "PATCH", endpoint, payload), endpoint)
    if args.json:
        print(json.dumps(updated, indent=2))
        return 0
    print(f"Patched Kanban card #{updated.get('id', job_id)} [{updated.get('status', '')}].")
    return 0


def cmd_timeline(args: argparse.Namespace, base_url: str) -> int:
    params: dict[str, Any] = {}
    q_val = (args.q or "").strip()
    if q_val:
        params["q"] = q_val
    if args.application_id is not None:
        params["applicationId"] = validate_positive_id(args.application_id, "--application-id")

    query = urllib.parse.urlencode(params)
    path = f"/api/timeline?{query}" if query else "/api/timeline"
    groups = _request_json(base_url, "GET", path)
    if not isinstance(groups, list):
        raise CliRequestError("Unexpected response format from /api/timeline.")

    req_page = max(0, args.page)
    req_size = min(max(1, args.size), 100)
    total_elements = len(groups)
    total_pages = (total_elements + req_size - 1) // req_size if total_elements > 0 else 0
    start = req_page * req_size
    sliced = groups[start : start + req_size]

    if args.json:
        out = {
            "page": req_page,
            "size": req_size,
            "totalElements": total_elements,
            "totalPages": total_pages,
            "serverPaginated": False,
            "content": sliced,
        }
        print(json.dumps(out, indent=2))
        return 0

    if not sliced:
        if total_elements > 0:
            print(f"No timeline applications on page {req_page + 1} ({total_elements} total across {total_pages} pages).")
        else:
            print("No application timeline activities found.")
        return 0

    for group in sliced:
        app_id = group.get("applicationId", "?")
        company = group.get("company", "")
        job_title = group.get("jobTitle", "")
        status = group.get("status", "")
        interview = group.get("interviewDate") or ""
        if interview and group.get("interviewTime"):
            interview = f"{interview} {group['interviewTime']}"
        extra = f" | interview={interview}" if interview else ""
        print(f"[{app_id}] {job_title} — {company} | status={status}{extra}")
        for ev in group.get("events") or []:
            ev_date = ev.get("eventDate") or str(ev.get("occurredAt") or "")[:10]
            if ev.get("eventTime"):
                ev_date = f"{ev_date} {ev['eventTime']}"
            desc = f" — {ev['description']}" if ev.get("description") else ""
            print(f"    * {ev.get('eventType', ev.get('title', ''))} ({ev_date}){desc}")
    print(f"Page {req_page + 1} of {max(1, total_pages)} ({total_elements} applications)")
    return 0


def cmd_export_timeline_pdf(args: argparse.Namespace, base_url: str) -> int:
    params: dict[str, Any] = {}
    q_val = (args.q or "").strip()
    if q_val:
        params["q"] = q_val
    if args.application_id is not None:
        params["applicationId"] = validate_positive_id(args.application_id, "--application-id")
    if args.lang:
        params["lang"] = validate_language(args.lang)

    out_path = Path(args.output or "job-tracker-timeline.pdf").expanduser()
    if out_path.exists() and out_path.is_dir():
        raise CliValidationError(f"--output points to a directory, expected file path: {out_path}")
    if not out_path.parent.exists():
        raise CliValidationError(f"Output directory does not exist: {out_path.parent}")

    query = urllib.parse.urlencode(params)
    path = f"/api/timeline/export/pdf?{query}" if query else "/api/timeline/export/pdf"
    pdf_bytes, content_type = _request_bytes(base_url, path, accept="application/pdf")
    if not pdf_bytes.startswith(b"%PDF-"):
        raise CliRequestError(
            f"Server did not return a valid PDF payload (Content-Type={content_type or 'unknown'})."
        )

    out_path.write_bytes(pdf_bytes)
    result = {
        "saved": True,
        "path": str(out_path.resolve()),
        "sizeBytes": len(pdf_bytes),
    }
    if args.json:
        print(json.dumps(result, indent=2))
        return 0
    print(f"Saved timeline PDF ({len(pdf_bytes)} bytes) to {out_path}")
    return 0


def cmd_list_notifications(args: argparse.Namespace, base_url: str) -> int:
    path = "/api/notifications?unreadOnly=true" if args.unread_only else "/api/notifications"
    raw = _request_json(base_url, "GET", path)
    data = _ensure_dict_response(raw, "/api/notifications")
    items = data.get("notifications")
    if not isinstance(items, list):
        raise CliRequestError("Unexpected response format from /api/notifications.")

    if args.json:
        print(json.dumps(data, indent=2))
        return 0

    unread_count = data.get("unreadCount", 0)
    print(f"Unread Notifications: {unread_count}")
    if not items:
        print("No notifications found.")
        return 0

    for n in items:
        read_flag = "READ" if n.get("read") else "UNREAD"
        when = n.get("scheduledDate") or str(n.get("createdAt") or "")[:10]
        if n.get("scheduledTime"):
            when = f"{when} {n['scheduledTime']}"
        link = f" -> {n['linkUrl']}" if n.get("linkUrl") else ""
        print(
            f"[{n.get('id', '?')}] [{read_flag}] {n.get('type', '')}: "
            f"{n.get('title', '')} at {n.get('company', '')} ({when}){link}"
        )
        if n.get("message"):
            print(f"    {n['message']}")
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

    # get-preferences
    p_get_prefs = subparsers.add_parser("get-preferences", help="Retrieve persisted language and timezone preferences.")
    p_get_prefs.add_argument("--json", action="store_true", help="Print JSON output.")
    p_get_prefs.set_defaults(func=cmd_get_preferences)

    # set-preferences
    p_set_prefs = subparsers.add_parser("set-preferences", help="Update persisted language and/or timezone preferences.")
    p_set_prefs.add_argument("--language", default=None, help="UI language: en or es.")
    p_set_prefs.add_argument("--timezone", default=None, help="IANA timezone identifier (e.g. UTC, Europe/Madrid).")
    p_set_prefs.add_argument("--json", action="store_true", help="Print JSON output.")
    p_set_prefs.set_defaults(func=cmd_set_preferences)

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
    p_create_app.add_argument("--interview-time", default="", help="Interview time (HH:mm).")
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
    p_update_app.add_argument("--interview-time", default="", help="Interview time (HH:mm).")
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
    p_patch_app.add_argument("--interview-time", default=None, help="Updated interview time (HH:mm).")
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
    p_create_job.add_argument("--date", default="", help="Card date in YYYY-MM-DD format (default: today).")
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

    # update-job (PUT)
    p_update_job = subparsers.add_parser("update-job", help="Replace a Kanban card via PUT /api/jobs/{id}.")
    p_update_job.add_argument("--id", type=int, required=True, help="Kanban card ID.")
    p_update_job.add_argument("--title", required=True, help="Updated card title (max 200 chars).")
    p_update_job.add_argument("--notes", default="", help="Card notes (clears if omitted).")
    p_update_job.add_argument("--date", default="", help="Card date in YYYY-MM-DD format (default: today).")
    p_update_job.add_argument("--status", default="", help=f"Optional Kanban status: {', '.join(KANBAN_STATUSES)}.")
    p_update_job.add_argument("--image", default="", help="Optional image file to upload and set.")
    p_update_job.add_argument("--image-url", default="/images/default-company.png", help="Image URL/path (default resets image).")
    p_update_job.add_argument("--json", action="store_true", help="Print JSON output.")
    p_update_job.set_defaults(func=cmd_update_job)

    # patch-job (PATCH)
    p_patch_job = subparsers.add_parser("patch-job", help="Partially update a Kanban card via PATCH /api/jobs/{id}.")
    p_patch_job.add_argument("--id", type=int, required=True, help="Kanban card ID.")
    p_patch_job.add_argument("--title", default=None, help="Updated card title (max 200 chars).")
    p_patch_job.add_argument("--notes", default=None, help="Updated notes.")
    p_patch_job.add_argument("--date", default=None, help="Updated date (YYYY-MM-DD).")
    p_patch_job.add_argument("--status", default=None, help=f"Updated Kanban status: {', '.join(KANBAN_STATUSES)}.")
    p_patch_job.add_argument("--image", default="", help="Optional image file to upload and replace card image.")
    p_patch_job.add_argument("--image-url", default=None, help="Updated image URL/path (empty resets to default).")
    p_patch_job.add_argument("--remove-image", action="store_true", help="Reset card image back to default.")
    p_patch_job.add_argument("--json", action="store_true", help="Print JSON output.")
    p_patch_job.set_defaults(func=cmd_patch_job)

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

    # timeline
    p_timeline = subparsers.add_parser("timeline", help="Retrieve grouped application timeline activities.")
    p_timeline.add_argument("--q", "--keyword", dest="q", default="", help="Search by company, title, or date.")
    p_timeline.add_argument("--application-id", type=int, default=None, help="Filter to a single owned application ID.")
    p_timeline.add_argument("--page", type=int, default=0, help="Zero-based page index for client slicing (default: 0).")
    p_timeline.add_argument("--size", type=int, default=20, help="Page size 1..100 for client slicing (default: 20).")
    p_timeline.add_argument("--json", action="store_true", help="Print JSON output.")
    p_timeline.set_defaults(func=cmd_timeline)

    # export-timeline-pdf
    p_pdf = subparsers.add_parser("export-timeline-pdf", help="Export application activity timeline as PDF.")
    p_pdf.add_argument("--output", default="job-tracker-timeline.pdf", help="Destination PDF file path.")
    p_pdf.add_argument("--q", "--keyword", dest="q", default="", help="Filter exported activities by query.")
    p_pdf.add_argument("--application-id", type=int, default=None, help="Export timeline for a single owned application ID.")
    p_pdf.add_argument("--lang", default=None, help="PDF language: en or es (defaults to user preference).")
    p_pdf.add_argument("--json", action="store_true", help="Print JSON output.")
    p_pdf.set_defaults(func=cmd_export_timeline_pdf)

    # list-notifications
    p_notifs = subparsers.add_parser("list-notifications", help="List persisted notifications (new jobs and reminders).")
    p_notifs.add_argument("--unread-only", action="store_true", help="Return only unread notifications.")
    p_notifs.add_argument("--json", action="store_true", help="Print JSON output.")
    p_notifs.set_defaults(func=cmd_list_notifications)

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
