---
name: job-tracker-standalone
description: >-
  Manage job applications and Kanban pipeline without a backend server.
  Create, track, search, and manage job applications with interview dates,
  notes, reminders, and application status. All data stored in a user-owned JSON file.
  Zero external dependencies; Python 3.10+ only.
compatibility: >-
  Requires Python 3.10 or later. Runs offline with no external network dependencies.
  Cross-platform (Linux, macOS, Windows). Standalone CLI; no backend server required.
  Data stored in user-owned JSON file with automatic backups and atomic writes.
license: MIT
---

# Job Tracker Standalone

**A self-contained, offline-first job application tracker for Agensi agents.**

Manage your job search with no backend server, no database, no authentication. Everything runs on your machine. Your data stays in your JSON file, full stop.

## Features

- **Application Management:** Create, list, search, update, and delete job applications
- **Kanban Pipeline:** Manage Kanban cards with status tracking and updates (APPLIED → HIRED)
- **Interview Reminders:** Check upcoming and overdue interviews on-demand (not automatic background reminders)
- **Data Export:** Export all applications as JSON or CSV for analysis and backup
- **Search & Filter:** Find applications by company name, job title, or status (case-insensitive)
- **Automatic Backups:** 3-level backup rotation with atomic writes for data safety
- **File Locking:** Safe concurrent access with file-based concurrency control
- **Cross-Platform:** Works on Linux, macOS, and Windows

## Quick Start

### Initialize

```bash
python3 jt.py --data /absolute/path/to/data.json init
```

### Create an Application

```bash
python3 jt.py --data /path/to/data.json create-app \
  --company "Acme Corp" \
  --job-title "Senior Backend Engineer" \
  --description "Microservices team, Spring Boot stack" \
  --app-link "https://jobs.acme.com/backend-123" \
  --interview-date 2026-12-25 \
  --interview-time 14:30 \
  --notes "Referred by Sarah"
```

### List and Search Applications

```bash
# List all applications
python3 jt.py --data /path/to/data.json list-apps

# Filter by status
python3 jt.py --data /path/to/data.json list-apps --status INTERVIEWING

# Search by company (case-insensitive)
python3 jt.py --data /path/to/data.json list-apps --company "acme"

# Get JSON output
python3 jt.py --data /path/to/data.json list-apps --json
```

### Update an Application

```bash
python3 jt.py --data /path/to/data.json patch-app --id 1 --status OFFER
python3 jt.py --data /path/to/data.json patch-app --id 1 \
  --interview-date 2026-12-25 --interview-time 14:30
```

### Delete an Application

```bash
python3 jt.py --data /path/to/data.json delete-app --id 1 --yes
```

### Manage Kanban Pipeline

```bash
# Create a Kanban card
python3 jt.py --data /path/to/data.json create-job \
  --title "Backend Engineer - Acme Corp" \
  --status PHONE_SCREEN \
  --notes "Recruiter screen scheduled"

# Update card status and details
python3 jt.py --data /path/to/data.json patch-job --id 1 --status INTERVIEWING

# List cards
python3 jt.py --data /path/to/data.json list-jobs
python3 jt.py --data /path/to/data.json list-jobs --status INTERVIEWING

# Delete card
python3 jt.py --data /path/to/data.json delete-job --id 1 --yes
```

### Check for Upcoming Interviews

```bash
# Check for reminders
python3 jt.py --data /path/to/data.json check-reminders

# Get JSON output
python3 jt.py --data /path/to/data.json check-reminders --json
```

### Export Your Data

```bash
# Export as JSON to stdout
python3 jt.py --data /path/to/data.json export-json

# Export as JSON to file
python3 jt.py --data /path/to/data.json export-json --output backup.json

# Export as CSV
python3 jt.py --data /path/to/data.json export-csv --output applications.csv
```

### View Statistics

```bash
python3 jt.py --data /path/to/data.json stats
python3 jt.py --data /path/to/data.json stats --json
```

### Validate Data

```bash
python3 jt.py --data /path/to/data.json validate-data
```

## Complete CLI Reference

### Global Options

- `--data <PATH>`: **Required**. Absolute path to your data file.

### Commands

#### `init`
Initialize a new data file.

**Usage:** `python3 jt.py --data /path/data.json init`

**Exits:** 0 (success), 1 (file exists)

#### `create-app`
Create a new job application.

**Usage:**
```bash
python3 jt.py --data /path/data.json create-app \
  --company <COMPANY> \
  --job-title <JOB_TITLE> \
  [--description <TEXT>] \
  [--resume <PATH>] \
  [--cover-letter <PATH>] \
  [--app-link <URL>] \
  [--interview-date <YYYY-MM-DD>] \
  [--interview-time <HH:mm>] \
  [--notes <TEXT>] \
  [--status {APPLIED|INTERVIEWING|OFFER|HIRED|REJECTED}] \
  [--create-kanban-card]
```

**Exits:** 0 (success), 1 (I/O error), 2 (validation error)

#### `list-apps`
List applications with optional filtering.

**Usage:**
```bash
python3 jt.py --data /path/data.json list-apps \
  [--status <STATUS>] \
  [--company <NAME>] \
  [--job-title <TITLE>] \
  [--page <N>] \
  [--size <N>] \
  [--json]
```

**Filtering:** Company name and job title are case-insensitive substring matches.

**Exits:** 0 (success), 1 (error)

#### `get-app`
Retrieve a single application by ID.

**Usage:** `python3 jt.py --data /path/data.json get-app --id <ID>`

**Exits:** 0 (success), 1 (not found)

#### `patch-app`
Update an application (PATCH semantics - only specified fields are updated).

**Usage:**
```bash
python3 jt.py --data /path/data.json patch-app --id <ID> \
  [--company <COMPANY>] \
  [--job-title <TITLE>] \
  [--description <TEXT>] \
  [--status <STATUS>] \
  [--interview-date <DATE>] \
  [--interview-time <TIME>] \
  [--notes <TEXT>]
```

**Exits:** 0 (success), 1 (not found), 2 (validation error)

#### `delete-app`
Delete an application (requires `--yes` confirmation).

**Usage:** `python3 jt.py --data /path/data.json delete-app --id <ID> --yes`

**Exits:** 0 (success), 1 (not found), 2 (missing --yes)

#### `create-job`
Create a Kanban card.

**Usage:**
```bash
python3 jt.py --data /path/data.json create-job \
  [--title <TITLE>] \
  [--date <DATE>] \
  [--status {APPLIED|PHONE_SCREEN|INTERVIEWING|OFFER|REJECTED|HIRED}] \
  [--notes <NOTES>] \
  [--image-url <URL>] \
  [--application-id <ID>]
```

**Exits:** 0 (success), 1 (error), 2 (validation error)

#### `list-jobs`
List Kanban cards with optional status filtering.

**Usage:**
```bash
python3 jt.py --data /path/data.json list-jobs \
  [--status <STATUS>] \
  [--json]
```

**Exits:** 0 (success), 1 (error)

#### `patch-job`
Update a Kanban card.

**Usage:**
```bash
python3 jt.py --data /path/data.json patch-job --id <ID> \
  [--title <TITLE>] \
  [--date <DATE>] \
  [--status <STATUS>] \
  [--notes <NOTES>] \
  [--image-url <URL>]
```

**Exits:** 0 (success), 1 (not found), 2 (validation error)

#### `delete-job`
Delete a Kanban card (requires `--yes` confirmation).

**Usage:** `python3 jt.py --data /path/data.json delete-job --id <ID> --yes`

**Exits:** 0 (success), 1 (not found), 2 (missing --yes)

#### `stats`
Display application statistics.

**Usage:**
```bash
python3 jt.py --data /path/data.json stats [--json]
```

**Output:**
```
Application Statistics:
  Total: 25
    APPLIED: 10
    INTERVIEWING: 8
    OFFER: 4
    HIRED: 2
    REJECTED: 1
```

**Exits:** 0 (success)

#### `check-reminders`
Check for upcoming interviews and overdue follow-ups (on-demand, not automatic).

**Usage:**
```bash
python3 jt.py --data /path/data.json check-reminders [--json]
```

**Output:**
```
Reminders (3):
  - Interview today at 14:30 - Engineer at Acme
  - Interview tomorrow - Designer at Beta
  - Interview in 3 days - Manager at Gamma
```

**Note:** This command checks interviews on the current date. Run periodically to stay updated.

**Exits:** 0 (success)

#### `export-json`
Export all data as JSON.

**Usage:**
```bash
python3 jt.py --data /path/data.json export-json [--output <FILE>]
```

If `--output` is omitted, JSON is printed to stdout.

**Exits:** 0 (success), 1 (I/O error)

#### `export-csv`
Export applications as CSV (Kanban cards not included).

**Usage:**
```bash
python3 jt.py --data /path/data.json export-csv --output <FILE>
```

**Columns:** id, company, jobTitle, status, interviewDate, interviewTime, appLink, notes, createdAt, updatedAt

**Exits:** 0 (success), 1 (I/O error), 2 (missing --output)

#### `validate-data`
Check data integrity without modifying files.

**Usage:**
```bash
python3 jt.py --data /path/data.json validate-data
```

**Exits:** 0 (valid), 1 (corruption detected)

## Statuses

### Application Statuses
- `APPLIED` - Application submitted
- `INTERVIEWING` - In interview process
- `OFFER` - Offer received
- `HIRED` - Offer accepted
- `REJECTED` - Application rejected

### Kanban Statuses
- `APPLIED` - Entered pipeline
- `PHONE_SCREEN` - Recruiter/phone screening
- `INTERVIEWING` - Active interview
- `OFFER` - Offer stage
- `REJECTED` - Rejected
- `HIRED` - Hired

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | Runtime error (I/O, file not found, record not found, locking failure) |
| 2 | Validation error (bad input, missing required fields, missing confirmation flag) |

## Data Storage

Your data is stored in a single JSON file at the path you specify with `--data`. The file contains:

- Applications with all details
- Kanban cards
- Timeline events
- Notifications (for future use)
- Automatic backups (.bak.1, .bak.2, .bak.3)

**Security:**
- Files created with 0600 permissions (read/write owner only)
- Atomic writes ensure data integrity even if interrupted
- File locking prevents concurrent modification issues
- No external network access

See [LIMITATIONS.md](./LIMITATIONS.md) for design decisions and trade-offs.
