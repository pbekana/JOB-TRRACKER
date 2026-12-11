# Security Posture, Limits & Packaging Notes

## 1. Authentication & Authorization Model

- All application, Kanban, upload, file-download, notification, and dashboard
  endpoints are protected by Spring Security with stateless HS256 JWT tokens
  (`Authorization: Bearer <token>` or `HttpOnly` cookie `jt_token`).
- Passwords are hashed with BCrypt and omitted (`@JsonIgnore`) from all entities
  and API DTOs.
- All records (`AppUser`, `CompUser`, `Image`) enforce owner checks on the
  server (`403 Forbidden` on cross-user ID access).
- CORS is restricted via `app.cors.allowed-origins` (no wildcard `*`).

## 2. CLI Endpoint Restrictions

- Legacy insecure paths (`/user/*`, `/signup`, `/login`, `/google-login`) and
  high-risk account endpoints (`/api/auth/password`, `/api/auth/account`,
  `/api/auth/google`) are blocked in [scripts/job_tracker_cli.py](../scripts/job_tracker_cli.py).
- Passwords are read only via `getpass` or `--password-stdin` (never via CLI flags)
  and are never logged or printed.
- Cached tokens from `login`/`register` are stored with `0600` file permissions
  at `~/.job-tracker/token` (or `JOB_TRACKER_TOKEN_FILE`) and never echoed by
  default.

## 3. Upload & Input Controls

- **URL validation:** `JOB_TRACKER_URL` and `--app-link` allow `http://` or
  `https://` only without embedded credentials; `--image-url` allows safe
  relative `/...` paths (excluding `//`) or `http://`/`https://` URLs.
- **No redirects:** HTTP `3xx` redirects are blocked.
- **Configurable file limits & validation:** Backend enforces configurable limits
  (defaults: `10 MB` documents, `5 MB` images) plus extension and magic-byte
  checks, returning `413 Payload Too Large` on oversized uploads. The CLI queries
  `/api/uploads/config` when authenticated to stay aligned.
- **Destructive operation guard:** Both `delete-app` and `delete-job` require
  `--yes` after explicit user confirmation.

## 4. Database Column Sizes

- `AppUser.description` uses `LONGTEXT`, `AppUser.notes` and `CompUser.notes`
  use `TEXT`, `appLink` allows 1024 chars, `resume`/`coverLetter`/`imageUrl`
  allow 512 chars, and `company`/`jobTitle` allow 150 chars.

## 5. Marketplace Packaging Compatibility Note

- This staging folder is named `job-tracker-skill/`, while `SKILL.md` declares
  `name: job-tracker`. When publishing to Agensi.io or installing under
  `.agents/skills/`, package/rename the installed folder to `job-tracker/` if
  the target platform requires folder name to match `SKILL.md` `name`.
