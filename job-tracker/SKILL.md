---
name: job-tracker
description: >-
  Manage authenticated job applications, resume/cover-letter uploads, linked
  Kanban pipeline cards and images, application activity timelines and PDF
  exports, persisted notifications, language/timezone preferences, search, and
  dashboard funnel/weekly metrics against a running JOB-TRRACKER Spring Boot
  server. Use when the user asks to log, edit, search, filter, or delete job
  applications, manage Kanban stages/cards, inspect timelines/PDF reports, view
  notifications, or update language/timezone settings.
---

# JOB-TRRACKER Agent Skill

Interact securely with a running **JOB-TRRACKER** Spring Boot server using the
zero-dependency Python CLI at [scripts/job_tracker_cli.py](./scripts/job_tracker_cli.py).

> [!IMPORTANT]
> All application, Kanban, upload, and dashboard endpoints require JWT Bearer
> authentication and are strictly isolated per user account.

## Installation & Requirements

- **Python:** Python **3.10+** recommended (uses standard-library modules only; zero `pip` dependencies).
- **Backend:** A running JOB-TRRACKER Spring Boot server (`./mvnw spring-boot:run`) connected to MySQL/MariaDB.
- **Standalone Use:** Extract the `job-tracker/` folder anywhere (for example under `.agents/skills/job-tracker/` or your workspace) and run commands from inside `job-tracker/` (or pass the full path to `scripts/job_tracker_cli.py`).

Verify Python and CLI availability:

```bash
python3 --version
python3 scripts/job_tracker_cli.py --help
```

## Configuration & Precedence

### Environment Variables

- `JOB_TRACKER_URL`: Base URL of the Spring Boot server (default `http://localhost:8080`). Must use `http://` or `https://` with no embedded credentials, query strings, or fragments.
- `JOB_TRACKER_TOKEN`: Optional pre-issued JWT Bearer token string.
- `JOB_TRACKER_TOKEN_FILE`: Optional custom path for the cached token file (default `~/.job-tracker/token`).

### Precedence Rules

1. **Server URL:** `--base-url` CLI flag > `JOB_TRACKER_URL` environment variable > `http://localhost:8080`.
2. **Authentication Token:** `JOB_TRACKER_TOKEN` environment variable > `JOB_TRACKER_TOKEN_FILE` (or `~/.job-tracker/token`).

> [!WARNING]
> If `JOB_TRACKER_TOKEN` is exported in your environment, it overrides the cached
> token file even after running `login`, `register`, or `logout` (the CLI emits a
> warning on `stderr` when this occurs). Unset `JOB_TRACKER_TOKEN` when relying
> on file-backed `login`/`logout` sessions.

### Token Storage & Password Input

- Passwords are read interactively via `getpass` or from `stdin` using `--password-stdin` (never via CLI flags).
- `register` and `login` store the returned JWT in `JOB_TRACKER_TOKEN_FILE` (`~/.job-tracker/token` by default) with `0600` permissions inside a `0700` directory and never print passwords or tokens.

## Preflight: Check Server & Auth Status

Run `stats` or `whoami` before mutating records:

```bash
python3 scripts/job_tracker_cli.py stats
python3 scripts/job_tracker_cli.py whoami
```

- If `HTTP 401` is returned, ask the user to sign in (`login` / `register`) or export `JOB_TRACKER_TOKEN`.
- If unreachable, instruct the user to start the Spring Boot server (`./mvnw spring-boot:run`) and confirm MySQL is running.

## CLI Command Reference

Global options (must appear before the subcommand):

- `--base-url <URL>`: Override `JOB_TRACKER_URL` for this invocation.

All subcommands support `--json` for machine-readable JSON output.

### 1. Authentication & Preferences (`register`, `login`, `logout`, `whoami`, `get-preferences`, `set-preferences`)

```bash
# Register a new account (password 8-128 chars; prompted interactively)
python3 scripts/job_tracker_cli.py register --email you@example.com

# Sign in interactively or via stdin (for automation)
python3 scripts/job_tracker_cli.py login --email you@example.com
printf '%s\n' "$PASSWORD" | python3 scripts/job_tracker_cli.py login --email you@example.com --password-stdin

# Verify active session, inspect/update language & timezone, and clear cached token on logout
python3 scripts/job_tracker_cli.py whoami --json
python3 scripts/job_tracker_cli.py get-preferences
python3 scripts/job_tracker_cli.py set-preferences --language es --timezone Europe/Madrid
python3 scripts/job_tracker_cli.py logout --json
```

Flags:
- `register`: `--email` (required), `--password-stdin`, `--json`
- `login`: `--email` (required), `--password-stdin`, `--json`
- `logout`: `--json`
- `whoami`: `--json`
- `get-preferences`: `--json`
- `set-preferences`: `--language` (`en`|`es`), `--timezone` (IANA timezone identifier, max 64 chars), `--json` (requires at least one of `--language` or `--timezone`)

### 2. Dashboard Funnel & Weekly Statistics (`stats`)

```bash
python3 scripts/job_tracker_cli.py stats
python3 scripts/job_tracker_cli.py stats --source dashboard
python3 scripts/job_tracker_cli.py stats --source dashboard --json
```

Flags: `--source {stats,dashboard}` (default `stats` -> `/api/stats`; `dashboard` -> `/api/dashboard` with funnel stages plus Mon–Sun `weeklyActivity` in both human-readable and JSON output), `--json`.

### 3. Search, Filter, Paginate & Inspect Applications (`list-apps`, `get-app`)

```bash
python3 scripts/job_tracker_cli.py list-apps --status INTERVIEWING --page 0 --size 10 --sort company,asc
python3 scripts/job_tracker_cli.py list-apps --company "Stripe" --job-title "Engineer" --keyword "spring"
python3 scripts/job_tracker_cli.py list-apps --interview-date 2026-12-20
python3 scripts/job_tracker_cli.py list-apps --upcoming-interviews --page 0 --size 20 --json
python3 scripts/job_tracker_cli.py get-app --id 1
```

Flags:
- `list-apps`: `--company`, `--job-title`, `--status` (`APPLIED|INTERVIEWING|OFFER|REJECTED`), `--interview-date` (`YYYY-MM-DD`), `--keyword`, `--page` (default `0`), `--size` (`1..100`, default `20`), `--sort` (`field[,asc|desc]`, default `id,desc`), `--upcoming-interviews` (scans server pages to filter `interviewDate >= today` with accurate filtered totals), `--json`.
- `get-app`: `--id` (required positive int), `--json`.

### 4. Create, Update & Delete Applications (`create-app`, `update-app`, `patch-app`, `delete-app`)

```bash
# Create application with optional document uploads and linked Kanban card
python3 scripts/job_tracker_cli.py create-app \
  --company "Acme Corp" \
  --job-title "Backend Engineer" \
  --description "Spring Boot microservices" \
  --app-link "https://example.com/jobs/123" \
  --status APPLIED \
  --interview-date 2026-12-20 \
  --interview-time 14:30 \
  --notes "Referred by team lead" \
  --resume /path/to/resume.pdf \
  --cover-letter /path/to/cover.pdf \
  --create-kanban-card

# Partial update via PATCH (preserves omitted fields and existing attachments)
python3 scripts/job_tracker_cli.py patch-app --id 1 --status INTERVIEWING --notes "Phone screen passed"

# Full replacement via PUT (WARNING: clears omitted optional fields & attachments)
python3 scripts/job_tracker_cli.py update-app \
  --id 1 \
  --company "Acme Corp" \
  --job-title "Senior Engineer" \
  --status OFFER

# Delete application (cascades linked Kanban card; ONLY after user confirmation)
python3 scripts/job_tracker_cli.py delete-app --id 1 --yes
```

> [!CAUTION]
> **`update-app` (`PUT`) vs. `patch-app` (`PATCH`):** Prefer `patch-app` for
> targeted edits. `update-app` performs full replacement: omitting
> `--description`, `--app-link`, `--interview-date`, `--interview-time`, or
> `--notes` resets them to `""`, omitting `--status` resets it to `APPLIED`, and
> omitting `--resume` or `--cover-letter` clears previously stored document paths.

Supported flags:
- `create-app`: `--company` (required), `--job-title` (required), `--description`, `--app-link`, `--status` (default `APPLIED`), `--interview-date`, `--interview-time` (`HH:mm`), `--notes`, `--resume`, `--cover-letter`, `--create-kanban-card`, `--json`.
- `update-app`: `--id` (required), `--company` (required), `--job-title` (required), `--description`, `--app-link`, `--status` (default `APPLIED`), `--interview-date`, `--interview-time` (`HH:mm`), `--notes`, `--resume`, `--cover-letter`, `--json`.
- `patch-app`: `--id` (required), plus any subset of `--company`, `--job-title`, `--description`, `--app-link`, `--status`, `--interview-date`, `--interview-time` (`HH:mm`), `--notes`, `--resume`, `--cover-letter`, `--json`.
- `delete-app`: `--id` (required), `--yes` (required after explicit user approval), `--json`.

### 5. Manage Kanban Job Cards (`list-jobs`, `create-job`, `update-job`, `patch-job`, `move-job`, `delete-job`)

Kanban cards (`CompUser` via `/api/jobs`) can be standalone or linked `1:1` to an
`AppUser` application (`--application-id`). Updating or moving a linked card syncs
`AppUser.status` automatically (`PHONE_SCREEN` -> `INTERVIEWING`, `HIRED` -> `OFFER`);
deleting a Kanban card unlinks it without deleting the `AppUser` record.

```bash
python3 scripts/job_tracker_cli.py list-jobs --status INTERVIEWING
python3 scripts/job_tracker_cli.py create-job --application-id 1 --notes "Tracking on board"
python3 scripts/job_tracker_cli.py create-job \
  --title "Staff Engineer - Acme" \
  --date 2026-12-20 \
  --status PHONE_SCREEN \
  --notes "Recruiter reached out" \
  --image /path/to/logo.png
python3 scripts/job_tracker_cli.py patch-job --id 1 --notes "Final loop" --image /path/to/new-logo.png
python3 scripts/job_tracker_cli.py patch-job --id 1 --remove-image
python3 scripts/job_tracker_cli.py update-job --id 1 --title "Staff Engineer - Acme" --notes "Replaced notes" --status INTERVIEWING
python3 scripts/job_tracker_cli.py move-job --id 1 --status PHONE_SCREEN
python3 scripts/job_tracker_cli.py delete-job --id 1 --yes
```

Supported flags:
- `list-jobs`: `--status` (`APPLIED|PHONE_SCREEN|INTERVIEWING|OFFER|REJECTED|HIRED`), `--json`.
- `create-job`: `--title` (max 200 chars; optional if `--application-id` given), `--notes`, `--date` (`YYYY-MM-DD`, default today), `--status`, `--application-id`, `--image`, `--image-url` (default `/images/default-company.png`), `--json`.
- `update-job`: `--id` (required), `--title` (required, max 200 chars), `--notes` (clears to `""` if omitted), `--date` (`YYYY-MM-DD`, default today), `--status` (preserves current status if omitted), `--image`, `--image-url` (defaults to `/images/default-company.png`), `--json`.
- `patch-job`: `--id` (required), plus any subset of `--title`, `--notes`, `--date` (`YYYY-MM-DD`), `--status`, `--image`, `--image-url`, `--remove-image` (resets image to `/images/default-company.png`), `--json`.
- `move-job`: `--id` (required), `--status` (required), `--json`.
- `delete-job`: `--id` (required), `--yes` (required after explicit user approval), `--json`.

### 6. Application Timeline & PDF Export (`timeline`, `export-timeline-pdf`)

Inspect real persisted application activity milestones (`APPLICATION_SUBMITTED`,
`INTERVIEW_SCHEDULED`, `INTERVIEW_COMPLETED`, `OFFER_RECEIVED`, `OFFER_ACCEPTED`,
`APPLICATION_REJECTED`) or download a formatted PDF report via `GET /api/timeline/export/pdf`.

```bash
python3 scripts/job_tracker_cli.py timeline --q "Acme" --page 0 --size 20
python3 scripts/job_tracker_cli.py timeline --application-id 1 --json
python3 scripts/job_tracker_cli.py export-timeline-pdf --output ./timeline.pdf --q "Acme" --lang es
```

Supported flags:
- `timeline`: `--q` / `--keyword`, `--application-id`, `--page` (default `0`, client-side slice), `--size` (`1..100`, default `20`, client-side slice), `--json` (includes `"serverPaginated": false` with `totalElements`/`totalPages`).
- `export-timeline-pdf`: `--output` (destination file path, default `job-tracker-timeline.pdf`), `--q` / `--keyword`, `--application-id`, `--lang` (`en` or `es`, defaults to user preference), `--json`.

### 7. Notifications (`list-notifications`)

Read-only inspection of persisted user-scoped notifications (`NEW_JOB`,
`INTERVIEW_REMINDER_24H`, `INTERVIEW_REMINDER_1H`, `INTERVIEW_REMINDER_NOW`):

```bash
python3 scripts/job_tracker_cli.py list-notifications
python3 scripts/job_tracker_cli.py list-notifications --unread-only --json
```

Supported flags:
- `list-notifications`: `--unread-only` (only unread notifications; default returns up to the 50 most recent notifications), `--json`.

## Exit Codes & Error Handling

- **`0`:** Command succeeded.
- **`1`:** Runtime/API error (`CliRequestError`): HTTP 4xx/5xx responses (including backend `fieldErrors` details), invalid/corrupted binary PDF payloads, blocked HTTP redirects, connection failures, or 15s request timeouts.
- **`2`:** Usage/validation error (`CliValidationError` or `argparse` error): unknown commands, missing required arguments, invalid URLs/dates/times/languages/timezones/statuses/lengths, invalid output paths or upload files, or `delete-app`/`delete-job` invoked without `--yes`.

## Input Validation Rules

- **`AppUser.status`:** `APPLIED`, `INTERVIEWING`, `OFFER`, `REJECTED`
- **Kanban `CompUser.status`:** `APPLIED`, `PHONE_SCREEN`, `INTERVIEWING`, `OFFER`, `REJECTED`, `HIRED`
- **Preferences:** `--language` (`en`, `es`), `--timezone` (valid IANA `ZoneId` <= 64 chars)
- **Length & format limits:** `--company` <= 150, `--job-title` <= 150, `--title` <= 200, `--app-link` <= 1024, `--image-url` <= 512, `--description` <= 50,000, `--notes` <= 20,000, `--interview-date`/`--date` <= 32 (`YYYY-MM-DD`), `--interview-time` <= 16 (`HH:mm` 24-hour)
- **Sort fields:** `id`, `company`, `jobTitle`, `status`, `interviewDate`, `createdAt`, `updatedAt`
- **Documents (`--resume`, `--cover-letter`):** `.pdf`, `.doc`, `.docx`, `.txt`, `.rtf` (default max 10 MB, queried dynamically from `/api/uploads/config`)
- **Images (`--image`):** `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp` (default max 5 MB, queried dynamically from `/api/uploads/config`)
- **URLs:** `JOB_TRACKER_URL` and `--app-link` must use `http://` or `https://` without embedded credentials; `--image-url` allows safe relative `/...` paths (not `/` or `//`) or `http://`/`https://` URLs.

## Security Rules & Guardrails

1. **Require explicit user confirmation before `delete-app --yes` or `delete-job --yes`.**
2. **Never pass passwords on the CLI or expose `JOB_TRACKER_TOKEN`, `application.properties`, or credentials.**
3. **Blocked endpoints:** Never call `/user/*`, `/signup`, `/login`, `/google-login`, `/api/auth/password`, `/api/auth/account`, or `/api/auth/google`.
4. **No invented endpoints:** Use only verified endpoints documented in [references/api-reference.md](./references/api-reference.md).
5. **No arbitrary URL fetching:** Redirects are blocked and user-supplied `--app-link` URLs are never fetched.

## Running Automated Tests

Run the standalone CLI `unittest` suite from the `job-tracker/` directory (uses an in-memory mock HTTP server; does not contact any live or production backend):

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s scripts -p "test_*.py" -v
```

## Additional Documentation & Examples

- Known limitations: [LIMITATIONS.md](./LIMITATIONS.md)
- API contract & data model: [references/api-reference.md](./references/api-reference.md)
- Security rules & limits: [references/security-and-limits.md](./references/security-and-limits.md)
- Workflows & payloads: [examples/sample-workflows.md](./examples/sample-workflows.md) and [examples/payloads.json](./examples/payloads.json)
