---
name: job-tracker
description: >-
  Manage authenticated job applications, resume/cover-letter uploads, linked
  Kanban pipeline cards, server-side search/pagination, and user-scoped
  dashboard funnel statistics against a running JOB-TRRACKER Spring Boot
  server. Use when the user asks to log, edit, search, filter, or delete job
  applications, manage Kanban job stages, or inspect job-search metrics.
---

# JOB-TRRACKER Skill

Interact securely with a running **JOB-TRRACKER** Spring Boot server using the
zero-dependency CLI at [scripts/job_tracker_cli.py](./scripts/job_tracker_cli.py).

> [!IMPORTANT]
> All application, Kanban, upload, and dashboard endpoints require JWT Bearer
> authentication and are strictly isolated per user account.

## Configuration & Authentication

- **`JOB_TRACKER_URL`:** Server base URL (default `http://localhost:8080`, `http://` or `https://` only, no embedded credentials).
- **Authentication:** Supply a JWT via `JOB_TRACKER_TOKEN`, or sign in via `login` / `register` (which stores the JWT in a `0600` file at `~/.job-tracker/token` or `JOB_TRACKER_TOKEN_FILE` without printing passwords or tokens to logs):

```bash
# Interactive password prompt (recommended; never pass passwords as CLI flags)
python3 scripts/job_tracker_cli.py login --email user@example.com
python3 scripts/job_tracker_cli.py whoami
```

## Preflight: Check Server & Auth Status

Verify connectivity and active authentication before mutations:

```bash
python3 scripts/job_tracker_cli.py stats
```

If `401 Unauthorized` is returned, ask the user to sign in (`login` / `register`)
or export `JOB_TRACKER_TOKEN`. If unreachable, instruct the user to start
JOB-TRRACKER locally (`./mvnw spring-boot:run`) and confirm MySQL is running.

## Supported Workflows & Commands

All commands support `--json` for structured output.

### 1. View Dashboard Funnel Statistics (`stats`)

```bash
python3 scripts/job_tracker_cli.py stats
python3 scripts/job_tracker_cli.py stats --source dashboard --json
```

### 2. Search, Filter, Paginate & Inspect Applications (`list-apps`, `get-app`)

`list-apps` delegates filtering, sorting, and pagination to `GET /api/applications`:

```bash
python3 scripts/job_tracker_cli.py list-apps --status INTERVIEWING --page 0 --size 10 --sort company,asc
python3 scripts/job_tracker_cli.py list-apps --company "Stripe" --keyword "backend"
python3 scripts/job_tracker_cli.py list-apps --interview-date 2026-12-20
python3 scripts/job_tracker_cli.py get-app --id 1
```

### 3. Create, Update & Delete Applications (`create-app`, `update-app`, `patch-app`, `delete-app`)

```bash
# Create application (optionally upload documents and create linked Kanban card)
python3 scripts/job_tracker_cli.py create-app \
  --company "Acme Corp" \
  --job-title "Backend Engineer" \
  --status APPLIED \
  --interview-date 2026-12-20 \
  --app-link "https://example.com/jobs/123" \
  --resume /path/to/resume.pdf \
  --create-kanban-card

# Partial update (syncs linked Kanban card status automatically)
python3 scripts/job_tracker_cli.py patch-app --id 1 --status INTERVIEWING --notes "Phone screen passed"

# Full replacement via PUT
python3 scripts/job_tracker_cli.py update-app --id 1 --company "Acme Corp" --job-title "Senior Engineer" --status OFFER

# Delete application (also deletes any linked Kanban card; ONLY after user confirmation)
python3 scripts/job_tracker_cli.py delete-app --id 1 --yes
```

### 4. Manage Kanban Job Cards (`list-jobs`, `create-job`, `move-job`, `delete-job`)

Kanban cards (`CompUser` via `/api/jobs`) can be standalone or linked `1:1` to an
`AppUser` application (`--application-id`). Moving a linked card syncs the
linked application's `JobStatus` automatically; deleting a Kanban card unlinks it
without deleting the `AppUser` record.

```bash
python3 scripts/job_tracker_cli.py list-jobs --status INTERVIEWING
python3 scripts/job_tracker_cli.py create-job --application-id 1 --notes "Tracking on board"
python3 scripts/job_tracker_cli.py move-job --id 1 --status PHONE_SCREEN
python3 scripts/job_tracker_cli.py delete-job --id 1 --yes
```

## Input Validation Rules

- **`AppUser` `JobStatus`:** `APPLIED`, `INTERVIEWING`, `OFFER`, `REJECTED`
- **Kanban `CompUser` status:** `APPLIED`, `PHONE_SCREEN`, `INTERVIEWING`, `OFFER`, `REJECTED`, `HIRED`
- **Dates (`--interview-date`):** `YYYY-MM-DD`
- **Sort fields:** `id`, `company`, `jobTitle`, `status`, `interviewDate`, `createdAt`, `updatedAt`
- **Documents (`--resume`, `--cover-letter`):** `.pdf`, `.doc`, `.docx`, `.txt`, `.rtf` (default max 10 MB, verified dynamically against `/api/uploads/config`)
- **Images (`--image`):** `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp` (default max 5 MB, verified dynamically against `/api/uploads/config`)
- **URLs:** `JOB_TRACKER_URL` and `--app-link` must use `http://` or `https://`; `--image-url` allows safe relative `/...` paths (not `//`) or `http://`/`https://` URLs without embedded credentials

## Confirmation & Security Rules

1. **Require explicit user confirmation before `delete-app --yes` or `delete-job --yes`.**
2. **Never pass passwords on the CLI or expose `JOB_TRACKER_TOKEN`, `application.properties`, or credentials.**
3. **Blocked endpoints:** Never call `/user/*`, `/signup`, `/login`, `/google-login`, `/api/auth/password`, or `/api/auth/account`.
4. **No invented endpoints:** Use only the verified endpoints documented in [references/api-reference.md](./references/api-reference.md).
5. **No arbitrary URL fetching:** Never follow redirects or fetch user-supplied `--app-link` URLs.

## Additional Documentation & Examples

- API contract and data model: [references/api-reference.md](./references/api-reference.md)
- Security rules and packaging notes: [references/security-and-limits.md](./references/security-and-limits.md)
- Workflows and payloads: [examples/sample-workflows.md](./examples/sample-workflows.md) and [examples/payloads.json](./examples/payloads.json)
