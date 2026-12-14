# Known Limitations — JOB-TRRACKER Skill

All limitations below are verified directly against the Spring Boot backend (`com.job_tracker.job.tracker`) and [scripts/job_tracker_cli.py](./scripts/job_tracker_cli.py).

## 1. Unsupported Endpoints & Operations

- **No Company Directory API:** There is no `Company` entity or `/api/companies` endpoint. Company names are stored as text on `AppUser` (`company`) and Kanban board cards (`CompUser` under `/api/jobs`).
- **Browser-Only Settings vs. Backend Preferences:** `preferredLanguage` (`en` / `es`) and `timezone` (IANA `ZoneId`) are persisted on the backend (`PUT /api/auth/preferences` -> `set-preferences`). Visual/UI toggles (`darkMode`, `emailNotif`, `profileVisibility`, Cloud Sync) remain browser `localStorage`-only in the web Settings view and have no backend API.
- **Blocked High-Risk & Legacy Endpoints:** [scripts/job_tracker_cli.py](./scripts/job_tracker_cli.py) explicitly rejects `/user/*`, `/signup`, `/login`, `/google-login`, `/api/auth/password`, `/api/auth/account`, and `/api/auth/google`.
- **Google OAuth Not Supported in CLI:** Google Sign-In (`POST /api/auth/google`) is web-only and blocked in the CLI; CLI authentication uses email/password (`login` / `register`) or an existing JWT via `JOB_TRACKER_TOKEN`.
- **Backend Endpoints Intentionally Not Exposed as CLI Subcommands:**
  - `GET /uploads/{fileName}` and `GET /api/uploads/{fileName}` (authenticated document/image binary download)
  - `DELETE /api/images/{id}` (delete uploaded image metadata/file)
  - `POST /api/applications/{id}/events` (manual timeline milestone creation; CLI provides read-only `timeline` inspection and `export-timeline-pdf`, while core milestones are recorded automatically on app creation, edits, and Kanban moves)
  - `GET /api/notifications/stream`, `PATCH /api/notifications/{id}/read`, and `POST /api/notifications/read-all` (CLI notification access is intentionally read-only via `list-notifications`)

## 2. Backend Field-Length & Format Restrictions

Verified against Flyway migrations (`V2__security_relationships_and_columns.sql`, `V3__timeline_notifications_preferences.sql`) and DTO Bean Validation (`ApplicationRequest`, `ApplicationPatchRequest`, `JobCardRequest`, `JobCardUpdateRequest`, `UserPreferencesRequest`, `RegisterRequest`):

| Entity / Field | Max Length / Format | Notes |
|---|---|---|
| `LoginUser.email` | 255 chars, valid email | Unique case-insensitive |
| `LoginUser.preferredLanguage` | 10 chars, `en` or `es` | Defaults to `en`; used for localization and PDF export (`--lang`) |
| `LoginUser.timezone` | 64 chars, valid IANA `ZoneId` | Defaults to `UTC`; used for dashboard weekly activity & interview reminders |
| `RegisterRequest.password` | 8–128 chars | BCrypt-hashed; never returned in API/CLI responses |
| `AppUser.company` | 150 chars, non-blank | Required in `create-app` and `update-app` |
| `AppUser.jobTitle` | 150 chars, non-blank | Required in `create-app` and `update-app` |
| `AppUser.description` | 50,000 chars (`LONGTEXT`) | Optional |
| `AppUser.notes` | 20,000 chars (`TEXT`) | Optional |
| `AppUser.appLink` | 1,024 chars | Must be empty or `http://` / `https://` (`@Pattern` rejects non-HTTP schemes) |
| `AppUser.interviewDate` | 32 chars, `YYYY-MM-DD` | Optional |
| `AppUser.interviewTime` | 16 chars, `HH:mm` (24h) | Optional; used by timeline events and interview reminder scheduler |
| `AppUser.resume` / `coverLetter` | 512 chars | Server-generated `/uploads/...` path without `..` |
| `AppUser.status` | Enum | `APPLIED`, `INTERVIEWING`, `OFFER`, `REJECTED` |
| `CompUser.title` | 200 chars | Required in `create-job` (unless `--application-id` is set) and `update-job` |
| `CompUser.date` | 32 chars | CLI validates `YYYY-MM-DD`; defaults to today if omitted |
| `CompUser.notes` | 20,000 chars (`TEXT`) | Optional |
| `CompUser.imageUrl` | 512 chars | Safe relative `/...` (not `/` or `//`, no `..`) or `http://` / `https://`; default `/images/default-company.png` |
| `CompUser.status` | 32 chars | `APPLIED`, `PHONE_SCREEN`, `INTERVIEWING`, `OFFER`, `REJECTED`, `HIRED` |

## 3. Application (`AppUser`) & Kanban (`CompUser`) Relationship Limitations

- **Optional 1:1 Link Only:** `AppUser` and `CompUser` live in separate tables (`app_user`, `comp_user`) linked by a unique nullable foreign key (`comp_user.application_id`). Each application can have at most **one** Kanban card; creating a second card for the same `--application-id` fails with `HTTP 409 Conflict`.
- **Asymmetric Deletion:**
  - `delete-app` (`DELETE /api/applications/{id}`) cascades and **also deletes** any linked Kanban card.
  - `delete-job` (`DELETE /api/jobs/{id}`) deletes **only** the Kanban card and unlinks it, leaving the `AppUser` record intact.
- **Lossy Status Sync (`CompUser` -> `AppUser`):** Moving a linked Kanban card via `move-job` updates `AppUser.status` using `KanbanStatus.toJobStatus()`:
  - `PHONE_SCREEN` -> `INTERVIEWING`
  - `HIRED` -> `OFFER`
- **Kanban Card Editing (`update-job`, `patch-job`, `move-job`):**
  - `update-job` (`PUT /api/jobs/{id}`) replaces editable card fields (`title`, `date`, `notes`, `imageUrl`, and optional `status`). Omitted `notes` clear to `""`, omitted `date` resets to today, and omitted `imageUrl` resets to `/images/default-company.png`.
  - `patch-job` (`PATCH /api/jobs/{id}`) updates only supplied fields; use `--remove-image` (or `--image-url ""`) to reset `imageUrl` back to `/images/default-company.png`.
  - Moving or updating status on a linked Kanban card also triggers backend timeline activity tracking and clears unread interview reminders when moved to `REJECTED`.

## 4. Authentication & Token Limitations

- **Mandatory JWT Authentication:** All application, Kanban, upload, and dashboard endpoints require a valid HS256 JWT (`401 Unauthorized` when missing/expired/invalid) and enforce strict user ownership (`403 Forbidden` on cross-user IDs).
- **Ephemeral Server JWT Secret in Dev:** If the Spring Boot server starts without `JWT_SECRET` (`app.jwt.secret`) configured, `JwtService` generates a random 32-byte key on startup, invalidating previously cached tokens on restart.
- **Environment Token Precedence:** `JOB_TRACKER_TOKEN` in the process environment takes precedence over `JOB_TRACKER_TOKEN_FILE` (`~/.job-tracker/token`). Running `login`, `register`, or `logout` updates/deletes the token file, but `JOB_TRACKER_TOKEN` continues overriding it until unset (the CLI prints a warning to `stderr` when this occurs).
- **Plaintext Localhost Default:** `JOB_TRACKER_URL` defaults to `http://localhost:8080` for local development. Always configure an `https://` URL when connecting to remote hosts.

## 5. Pagination & Filtering Limitations

- **Applications (`list-apps`):**
  - `GET /api/applications` clamps `size` to `1..100` (`MAX_PAGE_SIZE = 100`) and restricts `sort` fields to `id`, `company`, `jobTitle`, `status`, `interviewDate`, `createdAt`, `updatedAt`.
  - `--interview-date` filters by exact string equality (`YYYY-MM-DD`), not date ranges.
  - `--upcoming-interviews` (`interviewDate >= today`) is applied **client-side** because the backend has no `>=` date filter. To compute accurate totals and pagination slices, the CLI scans up to `100` backend pages (`100` items/page, max `10,000` records). If the user has more than `10,000` matching applications, results are capped and marked `truncated: true`.
- **Kanban Cards (`list-jobs`):** `GET /api/jobs` has no pagination, sorting, or keyword search; it supports only an optional exact `?status=` filter.
- **Timeline (`timeline`):** `GET /api/timeline` returns the full user-scoped `List<ApplicationTimelineGroupResponse>` without server-side pagination (filtered optionally by `?q=` and `?applicationId=`). The CLI applies client-side `--page`/`--size` slicing and reports `serverPaginated: false` in JSON output.
- **Notifications (`list-notifications`):** `GET /api/notifications` returns up to the **most recent 50** notifications when `unreadOnly=false` (default), or all unread notifications when `--unread-only` (`unreadOnly=true`) is set, alongside the total `unreadCount`.

## 6. File Upload Limitations

- **Supported Formats & Default Size Caps:**
  - Documents (`--resume`, `--cover-letter`): `.pdf`, `.doc`, `.docx`, `.txt`, `.rtf` (default max 10 MB).
  - Images (`--image`): `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp` (default max 5 MB).
  - Limits are queried dynamically from `/api/uploads/config` when authenticated, and the backend enforces magic-byte inspection (`400 Bad Request` on mismatched content, `413 Payload Too Large` when limits are exceeded).
- **Storage Persistence:** Files are written to the backend's local `upload.dir` directory (`uploads` by default).

## 7. `PUT` (`update-app` / `update-job`) vs. `PATCH` (`patch-app` / `patch-job`) Behavior

- **`update-app` (`PUT /api/applications/{id}`):** Performs **full replacement** of the application record:
  - `--company` and `--job-title` are required.
  - Omitted optional text fields (`--description`, `--app-link`, `--interview-date`, `--interview-time`, `--notes`) default to `""` and **overwrite existing values**.
  - Omitting `--resume` or `--cover-letter` sends `""` and **clears any previously stored file paths** on the application.
  - `--status` defaults to `APPLIED` if omitted.
- **`patch-app` (`PATCH /api/applications/{id}`):** Performs **partial update**; only explicitly supplied flags are sent, preserving all omitted fields (including existing `resume`, `coverLetter`, and `interviewTime` values).
- **`update-job` (`PUT /api/jobs/{id}`) vs. `patch-job` (`PATCH /api/jobs/{id}`):**
  - `update-job` (`PUT`) requires `--title` and resets omitted `notes` (`""`), omitted `date` (today), and omitted `imageUrl` (`/images/default-company.png`), while preserving existing card `status` if `--status` is omitted.
  - `patch-job` (`PATCH`) updates only provided fields and leaves all other fields intact; `--remove-image` resets the card image to `/images/default-company.png`.
