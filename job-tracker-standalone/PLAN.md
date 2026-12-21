# Job Tracker Standalone Skill — Complete Architecture and Implementation Plan

**Status:** Planning only. No implementation files exist yet.
**Last updated:** 2026-12-15 (v3 — targeted corrections: Phase 0 POC, DST validation, backup/restore consistency, add-milestone restrictions, validate-data/restore unification, Kanban mapping clarity, deleted-app statistics, attachment path limitations, backup-exclusion rationale)
**Target package:** `job-tracker-standalone/`
**Existing skill (unchanged):** `job-tracker/`
**Existing Spring Boot app (unchanged):** `/home/simon/Downloads/JOB-TRRACKER-main/`

---

## Table of Contents

1. [Project Objective and Scope](#1-project-objective-and-scope)
2. [Existing Architecture Assessment](#2-existing-architecture-assessment)
3. [Standalone Architecture](#3-standalone-architecture)
4. [Directory and File Structure](#4-directory-and-file-structure)
5. [JSON Data Schema](#5-json-data-schema)
6. [Application Status Model](#6-application-status-model)
7. [Timeline Event Rules](#7-timeline-event-rules)
8. [CLI Command Specifications](#8-cli-command-specifications)
9. [Agent Interaction Workflows](#9-agent-interaction-workflows)
10. [Feature-by-Feature Migration Matrix](#10-feature-by-feature-migration-matrix)
11. [Concurrent Access Strategy](#11-concurrent-access-strategy)
12. [Backup and Recovery Strategy](#12-backup-and-recovery-strategy)
13. [Attachment Storage Strategy](#13-attachment-storage-strategy)
14. [Timezone and Date Handling Strategy](#14-timezone-and-date-handling-strategy)
15. [Application Deletion and Historical Records](#15-application-deletion-and-historical-records)
16. [Kanban Presentation Requirements](#16-kanban-presentation-requirements)
17. [Input Validation and Security](#17-input-validation-and-security)
18. [Error Handling](#18-error-handling)
19. [Agensi Runtime Persistence — Proof-of-Concept Requirement](#19-agensi-runtime-persistence--proof-of-concept-requirement)
20. [Known Limitations and Trade-offs](#20-known-limitations-and-trade-offs)
21. [Testing Strategy](#21-testing-strategy)
22. [Agensi Packaging and Compatibility Checklist](#22-agensi-packaging-and-compatibility-checklist)
23. [Implementation Phases](#23-implementation-phases)
24. [Acceptance Criteria by Phase](#24-acceptance-criteria-by-phase)
25. [Final Release Verification Checklist](#25-final-release-verification-checklist)

---

## 1. Project Objective and Scope

### Product goal

Help job seekers organize, track, and manage job applications through an AI agent
without installing a separate Job Tracker application, server, or database.

The skill stores all data in a single buyer-owned JSON file on the buyer's local
filesystem. The buyer's AI agent reads `SKILL.md` and runs the included
self-contained Python script (`jt.py`) when performing any operation.

### Scope — V1

**In scope:**
- Full application CRUD (create, read, update, delete)
- Five application statuses: `APPLIED`, `INTERVIEWING`, `OFFER`, `HIRED`, `REJECTED`
- Kanban board operations with six stages
- Status and notes synchronisation between applications and Kanban cards
- Interview scheduling, independent of status changes
- Timezone-aware upcoming-interview filtering
- Timeline event recording with strict duplicate prevention
- On-demand interview reminder checking (`check-reminders`)
- Dashboard statistics derived from actual `createdAt` timestamps
- Language and timezone preferences
- Attachment path recording (resume, cover letter, Kanban card images)
- Markdown timeline export
- Delete safeguards (`--yes` required on destructive commands)
- `validate-data` read-only integrity check
- `mark-notification-read` for notification management
- Atomic writes, concurrent-access protection, backup, and recovery

**Explicitly out of scope (server-only features, documented in §20):**
- PDF timeline export with visual layout (requires OpenPDF / Java runtime)
- Automatic background interview reminder scheduling (requires a continuously running process)
- Multi-user data isolation (single-owner file model)
- Magic-byte file content validation on uploads
- Real-time and 1-hour reminder notifications

**Not modified by this work:**
- The existing Spring Boot application (`src/`)
- The existing API-connected skill (`job-tracker/`)
- Any committed code or git history

---

## 2. Existing Architecture Assessment

### Current dependency chain

```
Buyer's AI agent
     │  reads SKILL.md, calls CLI via temporary file
     ▼
job_tracker_cli.py          ← Python, reads ~/.job-tracker/token (JWT)
     │  HTTP + JWT Bearer
     ▼
Spring Boot on localhost:8080  ← requires Java 17+, Maven, configured application.properties
     │  JDBC
     ▼
MySQL / MariaDB               ← requires running database server
```

### Agensi compliance blockers in the current skill

| Blocker | Agensi rule violated |
|---|---|
| Requires buyer to run Spring Boot | Terms 6.3a: skill cannot depend on a server the creator runs |
| JWT is issued by the creator's login endpoint | Same — implies a creator-operated account system |
| `export-timeline-pdf` calls server-side OpenPDF | Server dependency |
| `InterviewReminderScheduler` requires continuous JVM | Server dependency |
| File uploads stored in server's `upload.dir` | Server dependency |

The existing `job-tracker/` skill is kept unchanged. It is valid for buyers who
run their own Spring Boot instance. It cannot be listed on Agensi as-is.

### What the existing CLI does well (preserved in standalone)

- Zero external dependencies (Python stdlib only)
- Self-contained single script
- Consistent exit codes (0 / 1 / 2)
- `--json` flag on all read commands
- `--yes` guard on destructive operations
- Timezone-aware `--upcoming-interviews` filtering
- Partial-update (PATCH) semantics preserving omitted fields
- Full-replace (PUT) semantics resetting omitted optional fields

---

## 3. Standalone Architecture

```
Buyer's AI agent
     │  reads SKILL.md, runs jt.py via temporary file
     ▼
jt.py                         ← self-contained Python 3.10+ script, stdlib only
     │  reads / writes (atomic, with file lock)
     ▼
data.json                     ← buyer-owned file, default: ./job-tracker-data/data.json
```

### Design principles

1. **No network calls.** `jt.py` makes zero HTTP requests.
2. **No external dependencies.** Python stdlib only. No pip, no venv.
3. **Self-contained script.** All constants, schemas, and mappings are inline.
   Required because Agensi runs each script from a temporary file; it cannot
   read other files in the ZIP at runtime.
4. **Atomic writes.** Every write uses write-to-temp-then-fsync-then-rename. The
   original file is never truncated before the new content is complete and flushed.
5. **Exclusive file locking on mutations.** A per-operation lock prevents lost
   updates when two agent processes access the same `data.json` simultaneously.
   The script fails closed if locking is unavailable — it never silently skips it.
6. **UTC storage.** All `createdAt`, `updatedAt`, and `occurredAt` timestamps are
   stored as ISO 8601 UTC strings. Display and filtering use the user's configured
   IANA timezone.
7. **Explicit confirmation for destructive operations.** `delete-app --yes` and
   `delete-job --yes` require the flag; refused otherwise (exit 2).
8. **IDs are never reused.** `_meta` auto-increment counters only increase.
9. **Historical records are preserved.** Deleting an application does not delete
   its timeline events or notifications; they are marked as belonging to a deleted
   application.
10. **Timeline events are only created by explicit user actions.** A status change
    to INTERVIEWING never automatically creates an INTERVIEW_SCHEDULED event.

---

## 4. Directory and File Structure

### Package structure (what goes in the ZIP)

```
job-tracker-standalone/
├── SKILL.md                        ← Agensi frontmatter + complete agent instructions
├── LIMITATIONS.md                  ← Standalone-specific limitations
├── scripts/
│   ├── jt.py                       ← Main CLI (target ≤ 20 KB; stdlib only)
│   └── test_jt.py                  ← unittest suite (uses temp dirs; no live I/O)
├── references/
│   ├── data-model.md               ← JSON schema documentation
│   └── security-and-limits.md      ← Validation limits and security notes
├── examples/
│   ├── sample-workflows.md         ← Agent workflow examples
│   └── data-example.json           ← Annotated example data.json
└── schemas/
    └── data.schema.json            ← JSON Schema (draft-07) for data.json
```

Total files: 9. All text. No binaries, no venv, no jars, no `.git`.

### Buyer-side runtime structure (created by `init`)

```
<buyer-chosen-path>/
└── job-tracker-data/
    ├── data.json               ← single data file (mode 0600)
    ├── data.json.lock          ← ephemeral lock file; created on first write, never deleted
    ├── data.json.bak.1         ← most recent automatic backup
    ├── data.json.bak.2
    └── data.json.bak.3         ← oldest retained backup
```

### Agensi constraint compliance

Agensi delivers scripts to the buyer's agent, which writes each to a temporary
file and runs it. The temporary file is removed after execution. This means:

- `jt.py` must be entirely self-contained. It cannot `import` from other bundled
  files at runtime.
- All lookup tables (status mappings, event type strings, field limits) are
  defined as module-level constants inside `jt.py`.
- If the script reaches 20 KB, non-critical helpers (e.g. Markdown export
  formatting) are inlined as local functions, not split into separate files.

---

## 5. JSON Data Schema

### Top-level structure

```json
{
  "version": 1,
  "preferences": { ... },
  "applications": [ ... ],
  "kanban": [ ... ],
  "timeline": [ ... ],
  "notifications": [ ... ],
  "_meta": { ... }
}
```

The `version` field is an integer identifying the schema version. The current and
only supported value is `1`. If a future `jt.py` writes a file with `"version": 2`,
the present implementation rejects it. No migration from version 2 or higher is
implemented in V1; a higher version means the buyer needs a newer `jt.py`.

### `preferences` object

```json
{
  "preferredLanguage": "en",
  "timezone": "Africa/Addis_Ababa"
}
```

| Field | Type | Allowed values | Default |
|---|---|---|---|
| `preferredLanguage` | string | `"en"` or `"es"` | `"en"` |
| `timezone` | string | Any valid IANA ZoneId, ≤ 64 chars | `"UTC"` |

### `applications` array — one item

```json
{
  "id": 1,
  "company": "Acme Corp",
  "jobTitle": "Backend Engineer",
  "description": "Spring Boot microservices team",
  "resume": "/home/alice/docs/resume.pdf",
  "coverLetter": "/home/alice/docs/acme-cover.pdf",
  "appLink": "https://jobs.acme.com/backend-123",
  "interviewDate": "2026-12-22",
  "interviewTime": "14:30",
  "notes": "Referred by team lead",
  "status": "INTERVIEWING",
  "kanbanCardId": 1,
  "createdAt": "2026-12-10T10:00:00Z",
  "updatedAt": "2026-12-15T09:00:00Z"
}
```

| Field | Type | Limit | Required |
|---|---|---|---|
| `id` | integer | auto-increment; never reused | auto |
| `company` | string | ≤ 150, non-blank | yes |
| `jobTitle` | string | ≤ 150, non-blank | yes |
| `description` | string | ≤ 50,000 | no |
| `resume` | string | ≤ 512; see §13 | no |
| `coverLetter` | string | ≤ 512; see §13 | no |
| `appLink` | string | ≤ 1,024; `http://` or `https://` only | no |
| `interviewDate` | string | `YYYY-MM-DD` or `""` | no |
| `interviewTime` | string | `HH:mm` 24h or `""` — absence means no time, not midnight | no |
| `notes` | string | ≤ 20,000 | no |
| `status` | enum | `APPLIED\|INTERVIEWING\|OFFER\|HIRED\|REJECTED` | no (default `APPLIED`) |
| `kanbanCardId` | integer or null | — | auto |
| `createdAt` | ISO 8601 UTC string | — | auto (set at creation) |
| `updatedAt` | ISO 8601 UTC string | — | auto (updated on every write) |

### `kanban` array — one item

```json
{
  "id": 1,
  "title": "Backend Engineer - Acme Corp",
  "date": "2026-12-10",
  "notes": "Added to pipeline",
  "imageUrl": "/home/alice/logos/acme.png",
  "status": "INTERVIEWING",
  "applicationId": 1,
  "createdAt": "2026-12-10T10:00:00Z",
  "updatedAt": "2026-12-15T09:00:00Z"
}
```

| Field | Type | Limit | Required |
|---|---|---|---|
| `id` | integer | auto-increment; never reused | auto |
| `title` | string | ≤ 200, non-blank | yes (unless `applicationId` given; then auto-derived) |
| `date` | string | `YYYY-MM-DD` | no (default: today's UTC date) |
| `notes` | string | ≤ 20,000 | no |
| `imageUrl` | string | ≤ 512; path (no `..`) or `http(s)://` | no |
| `status` | enum | `APPLIED\|PHONE_SCREEN\|INTERVIEWING\|OFFER\|REJECTED\|HIRED` | no (default `APPLIED`) |
| `applicationId` | integer or null | — | no |

### `timeline` array — one item

```json
{
  "id": 1,
  "applicationId": 1,
  "deletedApplication": false,
  "eventType": "APPLICATION_SUBMITTED",
  "source": "auto",
  "title": "Application Submitted",
  "description": "Applied for Backend Engineer at Acme Corp",
  "eventDate": "2026-12-10",
  "eventTime": null,
  "occurredAt": "2026-12-10T10:00:00Z"
}
```

| Field | Type | Notes |
|---|---|---|
| `id` | integer | auto-increment; never reused |
| `applicationId` | integer | References `applications[].id`; not nulled on deletion |
| `deletedApplication` | boolean | Set to `true` when the referenced application is deleted |
| `eventType` | enum | See §7 for all types and rules |
| `source` | enum | `"auto"` (created by `jt.py` rules) or `"manual"` (created by user via `add-milestone`) |
| `title` | string | ≤ 200 |
| `description` | string | ≤ 1,000 |
| `eventDate` | string | `YYYY-MM-DD` or `""` |
| `eventTime` | string | `HH:mm` or `null` |
| `occurredAt` | ISO 8601 UTC string | Auto-set to UTC now |

Event types: `APPLICATION_SUBMITTED`, `INTERVIEW_SCHEDULED`, `INTERVIEW_COMPLETED`,
`OFFER_RECEIVED`, `OFFER_ACCEPTED`, `APPLICATION_REJECTED`.

### `notifications` array — one item

```json
{
  "id": 1,
  "type": "NEW_JOB",
  "applicationId": 1,
  "deletedApplication": false,
  "kanbanCardId": null,
  "title": "Backend Engineer",
  "company": "Acme Corp",
  "message": "New application logged: Backend Engineer at Acme Corp",
  "createdAt": "2026-12-10T10:00:00Z",
  "read": false,
  "readAt": null
}
```

`deletedApplication` is set to `true` when the referenced application is deleted.
Notifications are retained after deletion for historical context (see §15).

Notification types: `NEW_JOB`, `INTERVIEW_REMINDER_24H`.

### `_meta` object

```json
{
  "nextApplicationId": 2,
  "nextKanbanId": 2,
  "nextTimelineId": 3,
  "nextNotificationId": 2,
  "createdAt": "2026-12-10T10:00:00Z",
  "updatedAt": "2026-12-15T09:00:00Z"
}
```

Auto-increment counters only increase. They are never reset, never reused after
deletion, and never computed from `max(id)` over the arrays.

---

## 6. Application Status Model

### Application statuses

The application record (`applications` array) supports five statuses:

| Status | Meaning |
|---|---|
| `APPLIED` | Application submitted; waiting for response |
| `INTERVIEWING` | In an interview process; interview may or may not be scheduled |
| `OFFER` | Offer received |
| `HIRED` | Offer accepted; role accepted |
| `REJECTED` | Application was not successful |

**`HIRED` is a distinct application status.** It is not mapped to `OFFER`.
An application moves to `HIRED` when the buyer explicitly accepts an offer.

### Kanban statuses

The Kanban card (`kanban` array) supports six statuses:

| Status | Meaning |
|---|---|
| `APPLIED` | Card entered the pipeline |
| `PHONE_SCREEN` | Recruiter or phone screening stage |
| `INTERVIEWING` | Active interview process |
| `OFFER` | Offer received |
| `REJECTED` | Rejected |
| `HIRED` | Hired |

### Kanban → Application synchronization mapping

When a Kanban card status changes (via `move-job`, `update-job`, or `patch-job`),
the linked application status is updated using this exact mapping:

| Kanban status | Application status set to |
|---|---|
| `APPLIED` | `APPLIED` |
| `PHONE_SCREEN` | `INTERVIEWING` (phone screen is an interview stage; this is a many-to-one mapping — see note below) |
| `INTERVIEWING` | `INTERVIEWING` |
| `OFFER` | `OFFER` |
| `REJECTED` | `REJECTED` |
| `HIRED` | `HIRED` ← **preserves HIRED; does not map to OFFER** |

**Many-to-one note:** Both `PHONE_SCREEN` and `INTERVIEWING` Kanban statuses map
to the `INTERVIEWING` application status. This mapping is intentionally lossy in
this direction: once an application status is `INTERVIEWING`, it is not possible
to determine from the application record alone whether the Kanban card was at
`PHONE_SCREEN` or `INTERVIEWING`. The Kanban card itself retains the distinction.
The inverse mapping (Application → Kanban) cannot reconstruct a `PHONE_SCREEN`
Kanban status from an `INTERVIEWING` application status.

**What cannot be reconstructed from the application status:**
- Whether the interview stage was a phone screen, technical screen, or on-site
- The Kanban card's specific sub-stage (PHONE_SCREEN vs INTERVIEWING)
- The Kanban card's `date` and `imageUrl` fields (these are Kanban-only fields)

This is by design. The application record is the source of truth for outcome-level
status. The Kanban card is the source of truth for pipeline-stage detail.

### Application → Kanban synchronization mapping

When an application status changes (via `patch-app` or `update-app`), the linked
Kanban card status is updated using this exact mapping:

| Application status | Kanban status set to |
|---|---|
| `APPLIED` | `APPLIED` |
| `INTERVIEWING` | `INTERVIEWING` |
| `OFFER` | `OFFER` |
| `HIRED` | `HIRED` |
| `REJECTED` | `REJECTED` |

### Status validation

- Application `--status` allowed values: `APPLIED`, `INTERVIEWING`, `OFFER`, `HIRED`, `REJECTED`
- Kanban `--status` allowed values: `APPLIED`, `PHONE_SCREEN`, `INTERVIEWING`, `OFFER`, `REJECTED`, `HIRED`
- Any other value: exit 2 with a message listing allowed values

### Statistics status counts

`stats` counts applications by all five statuses:

```
Total Applications : N
  Applied          : N
  Interviewing     : N
  Offer            : N
  Hired            : N
  Rejected         : N
```

---

## 7. Timeline Event Rules

This section defines the complete, authoritative rules for when timeline events are
created, what creates them, and how duplicates are prevented.

### Authoritative trigger table

| User action | Auto-created event | Condition |
|---|---|---|
| Create application | `APPLICATION_SUBMITTED` | Always |
| Create application with `--interview-date` | `INTERVIEW_SCHEDULED` | Only if `--interview-date` is non-empty |
| Create application with `--status OFFER` | `OFFER_RECEIVED` | Only if status is OFFER at creation |
| Create application with `--status HIRED` | `OFFER_ACCEPTED` | Only if status is HIRED at creation |
| Create application with `--status REJECTED` | `APPLICATION_REJECTED` | Only if status is REJECTED at creation |
| `patch-app --status INTERVIEWING` | **No event** | Status change to INTERVIEWING alone never creates INTERVIEW_SCHEDULED |
| `patch-app --interview-date <date>` | `INTERVIEW_SCHEDULED` | Only when date actually changes or is newly set |
| `patch-app --interview-time <time>` (date already set) | `INTERVIEW_SCHEDULED` | Only when time actually changes while a non-empty date is already stored |
| `patch-app --interview-date <date> --interview-time <time>` | `INTERVIEW_SCHEDULED` | One event for the combined new date+time, subject to duplicate check |
| `patch-app --status OFFER` | `OFFER_RECEIVED` | Only if status actually changes from a non-OFFER value |
| `patch-app --status HIRED` | `OFFER_ACCEPTED` | Only if status actually changes from a non-HIRED value |
| `patch-app --status REJECTED` | `APPLICATION_REJECTED` | Only if status actually changes from a non-REJECTED value |
| `update-app` (PUT) | Same as patch rules above | Applied after detecting what changed |
| `move-job` or `patch-job --status` | Timeline synced to linked application using same rules | Via application update path |
| `add-milestone` | As specified by user | Manual; `source: "manual"` |

**Rule 1 — INTERVIEWING status never implies INTERVIEW_SCHEDULED.**
Moving an application to INTERVIEWING or moving a Kanban card to INTERVIEWING or
PHONE_SCREEN does not create any timeline event beyond what the status-change
rules above specify. An interview is a separately scheduled event with a date.

**Rule 2 — Only an explicit interview date or time change creates INTERVIEW_SCHEDULED.**
The trigger is any change to `interviewDate` or `interviewTime` that results in a
different (date, normalizedTime) pair than what is currently stored. Specifically:
- Setting a non-empty `interviewDate` for the first time → event.
- Changing `interviewDate` to a different value → event.
- Changing `interviewTime` while `interviewDate` is already non-empty → event
  (the time is part of the scheduled interview identity).
- Changing both date and time simultaneously → one event (not two).
- Repeating the same date and time → no event (duplicate check).
- Clearing `interviewDate` (setting it to `""`) → no event.

**Rule 3 — Updating unrelated fields creates no timeline events.**
Changing `notes`, `description`, `resume`, `appLink`, `company`, `jobTitle`,
`imageUrl`, or `coverLetter` does not create any timeline event.

### Duplicate-prevention strategy

A timeline event is a duplicate if another event already exists with the same
combination of:

```
applicationId + eventType + eventDate + normalizedEventTime
```

**Normalization rules for `eventTime`:**
- `null`, `""`, and absent are all normalized to `""` before comparison.
- `"14:30"` and `"14:30"` are equal.
- `"14:30"` and `"14:31"` are different — a rescheduled event.

**How normalization is applied:**
Before writing any INTERVIEW_SCHEDULED event, `jt.py` queries the timeline array
for any existing entry matching all four identity fields (after normalization).
If a match exists, no new event is written.

**Example — same date/time (idempotent):**
```
patch-app --id 1 --interview-date 2026-12-22 --interview-time 10:00
  → Check: existing INTERVIEW_SCHEDULED for app 1 / 2026-12-22 / 10:00? NO → write event
patch-app --id 1 --interview-date 2026-12-22 --interview-time 10:00
  → Check: existing INTERVIEW_SCHEDULED for app 1 / 2026-12-22 / 10:00? YES → skip
```

**Example — rescheduled interview:**
```
patch-app --id 1 --interview-date 2026-12-22 --interview-time 10:00
  → Check: existing event for 2026-12-22 / 10:00? NO → write event #A
patch-app --id 1 --interview-date 2026-12-23 --interview-time 14:00
  → Check: existing event for 2026-12-23 / 14:00? NO → write event #B
```
Both events #A and #B remain in the timeline as history. The application record
shows the latest date (2026-12-23 / 14:00). The timeline shows both scheduled
dates as a rescheduling history.

**Example — clearing an interview date:**
```
patch-app --id 1 --interview-date ""
  → interviewDate set to ""; no timeline event created (clearing is not scheduling)
```

**Status-change duplicate prevention:**
Before writing `OFFER_RECEIVED`, `OFFER_ACCEPTED`, or `APPLICATION_REJECTED`,
`jt.py` checks whether the status actually changed from a different value. If the
status was already OFFER and `patch-app --status OFFER` is called again, no new
event is written.

### Manual milestones (`add-milestone`)

Manual milestones are restricted to event types that **cannot be reliably inferred
from application state changes**. This prevents users from creating conflicting
records for events the system already tracks automatically.

**Permitted manual event types:**
- `INTERVIEW_COMPLETED` — the system does not automatically detect when an
  interview finishes; this must be recorded by the user.

**Prohibited manual event types (rejected with exit 2):**
- `APPLICATION_SUBMITTED` — always auto-recorded on `create-app`; a manual
  duplicate would create a false second submission record.
- `INTERVIEW_SCHEDULED` — auto-recorded when `--interview-date` is set; the user
  should use `patch-app --interview-date` instead, which correctly updates the
  application record and triggers the event.
- `OFFER_RECEIVED` — auto-recorded on `patch-app --status OFFER`; use that command.
- `OFFER_ACCEPTED` — auto-recorded when the application is transitioned to
  `HIRED` via `patch-app --status HIRED` or `move-job --status HIRED`. That
  transition is the single authoritative path: it updates the application record,
  synchronises the linked Kanban card to `HIRED`, and creates exactly one
  `OFFER_ACCEPTED` event. Allowing a manual `OFFER_ACCEPTED` without the status
  transition would leave the application at `OFFER` status while the timeline
  claims the offer was accepted — an inconsistent state. Use
  `patch-app --status HIRED` instead.
- `APPLICATION_REJECTED` — auto-recorded on `patch-app --status REJECTED`; use
  that command.

**Rationale:** Allowing manual creation of lifecycle events that are also
automatically generated would produce conflicting records (e.g. two
`APPLICATION_SUBMITTED` events) and break the assumption that timeline events
reflect the actual application state. The duplicate-prevention identity key
cannot prevent this because the auto-recorded event and a manually created one
may have different dates. For `OFFER_ACCEPTED` specifically, allowing a manual
route would create a split between timeline state and application-record state,
which the rest of the skill cannot reconcile.

**`INTERVIEW_COMPLETED` does not update application fields.** Recording a
completed interview via `add-milestone` is a historical annotation only. It does
not change `interviewDate`, `interviewTime`, or `status`. To update the
application status after an interview, use `patch-app --status`.

The same duplicate-prevention identity check applies: same `applicationId +
eventType + eventDate + normalizedEventTime` → exit 1 with a clear message.

```
jt.py add-milestone --application-id <int> \
  --event-type INTERVIEW_COMPLETED \
  [--event-date YYYY-MM-DD] [--event-time HH:mm] [--description <str>] [--json]
```

---

## 8. CLI Command Specifications

### Global flags

```
jt.py [--data <path>] [--json] <subcommand> [subcommand flags]
```

| Flag | Description | Default |
|---|---|---|
| `--data <path>` | Path to `data.json`. Also readable from `JT_DATA_FILE` env var. | `./job-tracker-data/data.json` |
| `--json` | Print machine-readable JSON to stdout; errors go to stderr as JSON | off |

Precedence: `--data` flag > `JT_DATA_FILE` > default.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Runtime error (file missing, corrupt JSON, record not found, lock timeout, locking unsupported) |
| 2 | Validation/usage error (missing required arg, invalid enum, bad date, `--yes` missing, duplicate milestone) |

### Command summary table

| Command | Reads | Mutates | Requires lock | Requires backup | Requires `--yes` |
|---|---|---|---|---|---|
| `init` | — | creates | no (new file) | no | no (use `--confirm-overwrite` to replace existing) |
| `backup` | yes | no | no | no | no |
| `restore` | backup file | yes | yes | yes (of current data.json) | yes |
| `validate-data` | yes | no | no | no | no |
| `create-app` | yes | yes | yes | no | no |
| `get-app` | yes | no | no | no | no |
| `list-apps` | yes | no | no | no | no |
| `update-app` | yes | yes | yes | yes | no |
| `patch-app` | yes | yes | yes | yes | no |
| `delete-app` | yes | yes | yes | yes | yes |
| `create-job` | yes | yes | yes | no | no |
| `get-job` | yes | no | no | no | no |
| `list-jobs` | yes | no | no | no | no |
| `update-job` | yes | yes | yes | yes | no |
| `patch-job` | yes | yes | yes | yes | no |
| `move-job` | yes | yes | yes | yes | no |
| `delete-job` | yes | yes | yes | yes | yes |
| `add-milestone` | yes | yes | yes | yes | no |
| `stats` | yes | no | no | no | no |
| `get-preferences` | yes | no | no | no | no |
| `set-preferences` | yes | yes | yes | yes | no |
| `timeline` | yes | no | no | no | no |
| `export-timeline` | yes | no (writes output file) | no | no | no |
| `check-reminders` | yes | no | no | no | no |
| `list-notifications` | yes | no | no | no | no |
| `mark-notification-read` | yes | yes | yes | no | no |

### Setup commands

**`init`**
```
jt.py init [--data <path>] [--confirm-overwrite]
```
- If `data.json` already exists: exits 1 with a message explaining the file exists
  and showing its size and last-modified time.
- `--confirm-overwrite` replaces the existing file. This flag replaces the former
  `--force` flag; its name makes the consequence explicit.
- Creates parent directories with mode `0700` if they do not exist.
- Creates `data.json` with mode `0600` (owner read/write only).
- Writes a minimal valid schema: `version`, empty arrays, default preferences,
  zeroed `_meta`.
- Does not create a backup before overwriting (there is no "previous valid state"
  for a fresh init).

**`backup`**
```
jt.py backup --output <path> [--data <path>]
```
- Uses `shutil.copy2` to preserve file metadata.
- Validates that `data.json` is readable and parseable before copying.
- Exit 2 if `--output` path fails path-safety checks (see §13).

**`restore`**
```
jt.py restore --from <path> [--data <path>] [--yes]
```
Requires `--yes` (exit 2 without it).

**Sequence:**
1. Validate `--from` file through all 12 integrity checks listed below. If any
   check fails, exit 1 with a specific message. The current `data.json` is not
   touched.
2. Acquire the exclusive lock on `data.json.lock`.
3. Create a backup of the current `data.json` (rotation: `.bak.1/.2/.3`) inside
   the lock. If backup creation fails, exit 1 and release the lock. `data.json`
   is not modified.
4. Write the validated restore target to `data.json` atomically (temp file →
   fsync → rename).
5. Release the lock.

If the rename in step 4 fails (e.g. Windows target-locked), the temp file is
cleaned up, the lock is released, and exit 1 is returned. The `.bak.1` backup
created in step 3 contains the pre-restore state and can be used for recovery.

Before writing, validates the restore target:
1. Valid JSON parseable by `json.loads`.
2. `"version"` field present, is an integer (not a boolean — `True`/`False` are
   rejected even though Python's `bool` is a subclass of `int`), equals exactly
   `1`. Any other integer value means the file was written by an unsupported
   future version of `jt.py`. Reject with exit 1:
   ```
   Error: data.json has schema version 2, but this version of jt.py only
          supports version 1. Upgrade jt.py or restore from an older backup.
   ```
   Negative integers and zero are also rejected with exit 1.
3. All required top-level keys present: `preferences`, `applications`, `kanban`,
   `timeline`, `notifications`, `_meta`.
4. All `applications` entries have required fields with correct types and
   non-blank required strings.
5. All enum values (`status`, `eventType`, `source`, `type`) are within allowed sets.
6. All `id` values within each array are unique (no two records share an id).
7. All `applicationId` references in `kanban`, `timeline`, `notifications` either
   point to an existing application or have `deletedApplication: true`.
8. All `kanbanCardId` references in `applications` point to an existing kanban card.
9. `_meta.nextApplicationId` is strictly greater than the maximum `id` in
   `applications`. Same check for the other three counters.
10. `createdAt`, `updatedAt`, `occurredAt` are parseable ISO 8601 strings.
11. `interviewDate` and `eventDate` are parseable `YYYY-MM-DD` or empty string.
12. `interviewTime` and `eventTime` are `HH:mm` format or null/empty.

If any validation step fails, exit 1 with a specific message identifying the
failing check and the offending field or record. The current `data.json` is not
modified.

**`validate-data`**
```
jt.py validate-data [--data <path>] [--json]
```
Runs the **identical** 12-check validation used by `restore` against the current
`data.json` without modifying it. Reports all problems found, not just the first.

**Errors** (structural problems that would prevent correct operation or that
`restore` would reject): duplicate IDs, broken application references where
`deletedApplication` is false, invalid enum values, invalid or unparseable
timestamps, `_meta` counters below their required minimum, missing required
top-level keys, missing required fields in records. A file with any error cannot
be safely restored to or operated on.

**Warnings** (non-blocking conditions that do not prevent operation): past
interview dates, `interviewDate` set without `interviewTime`, `kanbanCardId` on
an application that also has `deletedApplication: true` on linked timeline events
(indicates a partially-deleted state), `applicationId` references in timeline
entries where `deletedApplication: true` (informational; not an error).

`validate-data` and `restore` must agree: a file that `validate-data` reports as
error-free must pass `restore` validation. A file that `restore` would reject must
be reported as an error (not a warning) by `validate-data`. There is one
authoritative set of 12 checks; both commands use it.

Output (human-readable):
```
Validating data.json...
  ✅ JSON parseable
  ✅ Schema version: 1 (supported)
  ✅ All required top-level keys present
  ❌ applications[1].status: invalid value 'PENDING' (allowed: APPLIED, INTERVIEWING, OFFER, HIRED, REJECTED)
  ⚠  applications[0].interviewDate = '2026-12-01' is in the past
  ✅ No duplicate IDs
  ✅ All _meta counters ≥ max(id) in each array
  ...
  Found 1 error, 1 warning.
```

Output (`--json`): `{"valid": false, "errors": [...], "warnings": [...]}`.
`valid` is `false` if there are any errors; `true` if only warnings or neither.

Exit 0 if no errors (warnings are acceptable). Exit 1 if any errors found.

### Application commands

**`create-app`**
```
jt.py create-app \
  --company <str> \
  --job-title <str> \
  [--description <str>] \
  [--app-link <url>] \
  [--status APPLIED|INTERVIEWING|OFFER|HIRED|REJECTED] \
  [--interview-date YYYY-MM-DD] \
  [--interview-time HH:mm] \
  [--notes <str>] \
  [--resume <path>] \
  [--cover-letter <path>] \
  [--create-kanban-card] \
  [--json]
```
- `--company` and `--job-title` are required.
- `--status` defaults to `APPLIED`.
- `--interview-time` without `--interview-date` causes exit 2 (a time without a date is meaningless).
- Attachment paths are stored; files are never read (see §13).
- `--create-kanban-card` creates a linked Kanban card with auto-generated title
  (`<jobTitle> - <company>`, truncated to 200 chars).
- Timeline events created per §7 trigger table.
- Writes `NEW_JOB` notification.
- Acquires lock, reads current data, writes atomically.

**`list-apps`**
```
jt.py list-apps \
  [--company <str>] [--job-title <str>] \
  [--status APPLIED|INTERVIEWING|OFFER|HIRED|REJECTED] \
  [--interview-date YYYY-MM-DD] \
  [--keyword <str>] \
  [--upcoming-interviews] \
  [--page <int>] [--size <int>] \
  [--sort <field>[,asc|desc]] \
  [--json]
```
- All filtering is client-side over `data.json`.
- `--keyword` searches `company`, `jobTitle`, `description`, `notes` (case-insensitive).
- `--interview-date` is exact string equality (`YYYY-MM-DD`).
- `--upcoming-interviews` filters to `interviewDate >= today` where `today` is
  computed in the user's configured timezone (see §14). Applications with an empty
  `interviewDate` are excluded.
- `--sort` allowed fields: `id`, `company`, `jobTitle`, `status`, `interviewDate`,
  `createdAt`, `updatedAt`. Default: `id,desc`.
- `--size` range: 1–100. Default: 20. `--page` default: 0.

**`get-app`**
```
jt.py get-app --id <int> [--json]
```
Exit 1 if not found. If the application has `interviewDate` set but the file at
`resume` or `coverLetter` does not exist on disk, a warning is printed to stderr
(does not affect exit code).

**`update-app`** (PUT — full replacement)
```
jt.py update-app \
  --id <int> --company <str> --job-title <str> \
  [--description <str>] [--app-link <url>] \
  [--status APPLIED|INTERVIEWING|OFFER|HIRED|REJECTED] \
  [--interview-date YYYY-MM-DD] [--interview-time HH:mm] \
  [--notes <str>] [--resume <path>] [--cover-letter <path>] [--json]
```
- `--company` and `--job-title` are required.
- Omitted optional string fields are reset to `""`.
- Omitting `--status` resets to `APPLIED`.
- Omitting `--resume` or `--cover-letter` clears stored paths.
- Omitting `--interview-date` clears the interview date and time.
- Timeline events created per §7 (by comparing previous state to new state).
- Automatic backup rotation before write.

**`patch-app`** (PATCH — partial update; preserves omitted fields)
```
jt.py patch-app \
  --id <int> \
  [--company <str>] [--job-title <str>] [--description <str>] \
  [--app-link <url>] [--status APPLIED|INTERVIEWING|OFFER|HIRED|REJECTED] \
  [--interview-date YYYY-MM-DD] [--interview-time HH:mm] \
  [--notes <str>] [--resume <path>] [--cover-letter <path>] [--json]
```
- Only explicitly supplied flags are applied. All other fields are left unchanged.
- Timeline events created per §7 (by comparing previous state to new state).
- Automatic backup rotation before write.

**`delete-app`**
```
jt.py delete-app --id <int> --yes [--json]
```
Requires `--yes` (exit 2 without it — the message explains the consequences).
- Removes the `applications` entry.
- Removes the linked Kanban card entry (if `kanbanCardId` is set).
- Sets `deletedApplication: true` on all matching `timeline` entries.
- Sets `deletedApplication: true` on all matching `notifications` entries.
- Does not delete attachment files (they are the buyer's files).
- `_meta` counters are not changed.

### Kanban commands

**`create-job`**
```
jt.py create-job \
  [--title <str>] [--date YYYY-MM-DD] [--status <KanbanStatus>] \
  [--notes <str>] [--image-url <path-or-url>] \
  [--application-id <int>] [--json]
```
- `--title` is required unless `--application-id` is given (title auto-derived as
  `<jobTitle> - <company>`, truncated to 200 chars).
- Exit 1 if `--application-id` references a non-existent application.
- Exit 1 if the referenced application already has a linked Kanban card.
- Writes `NEW_JOB` notification for standalone cards.
- `--date` defaults to today's UTC date if omitted.

**`get-job`**
```
jt.py get-job --id <int> [--json]
```
Exit 1 if not found.

**`list-jobs`**
```
jt.py list-jobs [--status <KanbanStatus>] [--json]
```
Returns all Kanban cards, optionally filtered by exact status.
Each card in the output includes an `interviewScheduled` boolean field derived
from the linked application's `interviewDate` being non-empty. See §16 for
display requirements.

**`update-job`** (PUT — resets omitted notes/date/imageUrl)
```
jt.py update-job --id <int> --title <str> \
  [--notes <str>] [--date YYYY-MM-DD] [--status <KanbanStatus>] \
  [--image-url <path-or-url>] [--json]
```
- Omitting `--notes` resets `notes` to `""` and also resets the linked
  application's `notes` to `""` (PUT resets all editable fields).
- Omitting `--date` resets `date` to today's UTC date.
- Omitting `--image-url` resets `imageUrl` to `""`.
- Status change triggers application sync and timeline via §7 rules.
- Automatic backup rotation before write.

**`patch-job`** (PATCH — preserves omitted fields)
```
jt.py patch-job --id <int> \
  [--title <str>] [--notes <str>] [--date YYYY-MM-DD] \
  [--status <KanbanStatus>] [--image-url <path-or-url>] \
  [--remove-image] [--json]
```
- Only explicitly supplied flags are written.
- `--notes` explicitly supplied: syncs to linked application notes.
- `--notes` omitted: linked application notes are unchanged.
- `--remove-image` resets `imageUrl` to `""`.
- Status change triggers application sync via §6 mapping.
- Automatic backup rotation before write.

**`move-job`**
```
jt.py move-job --id <int> --status <KanbanStatus> [--json]
```
Equivalent to `patch-job --status` for the status field only. Syncs linked
application status per §6 mapping.

**`delete-job`**
```
jt.py delete-job --id <int> --yes [--json]
```
Requires `--yes`. Removes the Kanban card entry. Sets the linked application's
`kanbanCardId` to `null`. Does not delete the application or its timeline.

### Manual milestone

**`add-milestone`**
```
jt.py add-milestone \
  --application-id <int> \
  --event-type INTERVIEW_COMPLETED \
  [--event-date YYYY-MM-DD] \
  [--event-time HH:mm] \
  [--description <str>] \
  [--json]
```
- Only `INTERVIEW_COMPLETED` is accepted. All other event types exit 2 with a
  message directing the user to the correct command. For example:
  - "To record an accepted offer, use: `patch-app --status HIRED`"
  - "To schedule an interview, use: `patch-app --interview-date <date>`"
- Stored with `source: "manual"`.
- Duplicate check applies: same identity key (applicationId + eventType +
  eventDate + normalizedEventTime) causes exit 1 with a clear message.
- `--event-date` defaults to today's UTC date if omitted.
- Does not update application status, interviewDate, or any other application field.

### Statistics and preferences

**`stats`**
```
jt.py stats [--json]
```
Counts applications by all five statuses. Weekly activity is computed from actual
`createdAt` timestamps in the configured timezone; applications with `createdAt`
in Mon–Sun of the current week are counted by local day-of-week. This requires
real timestamps stored at application creation — the command never invents or
estimates counts.

**`get-preferences`**
```
jt.py get-preferences [--json]
```

**`set-preferences`**
```
jt.py set-preferences [--language en|es] [--timezone <IANA>] [--json]
```
- At least one flag required (exit 2 otherwise).
- For `--timezone`: attempt `zoneinfo.ZoneInfo(value)`. On systems where `zoneinfo`
  raises `ZoneInfoNotFoundError`, exit 2 with a message explaining the identifier
  is invalid or the system IANA database is unavailable. Never silently store an
  invalid timezone string.

### Timeline

**`timeline`**
```
jt.py timeline [--q <keyword>] [--application-id <int>] \
               [--page <int>] [--size <int>] [--json]
```
- Events grouped by application, most recent activity first.
- Keyword search covers company, jobTitle, event title, event description.
- Applications that have been deleted are shown with a `[Application deleted]`
  label in place of company and job title.
- `--application-id` accepts IDs of deleted applications; their events are still
  returned (with the deleted label).

**`export-timeline`**
```
jt.py export-timeline --output <path> [--format md|txt] \
                      [--q <keyword>] [--application-id <int>] [--lang en|es]
```
- `--format` defaults to `md`.
- `--lang` defaults to `preferredLanguage` from preferences.
- Exit 2 if `--output` path fails safety checks (see §13).
- Deleted applications are labeled `[Application deleted]` in the export.

Markdown output example:
```markdown
# Job Tracker — Application Timeline
Generated: December 15, 2026 (UTC)
Applications: 2 | Activities: 4

---

## Backend Engineer — Acme Corp
**Status:** Interviewing
**Interview:** December 22, 2026 at 14:30 *(scheduled)*

| Date | Event | Description | Source |
|---|---|---|---|
| Dec 10, 2026 | ➜ Application Submitted | Applied for Backend Engineer at Acme Corp | auto |
| Dec 10, 2026 | ◆ Interview Scheduled | Interview scheduled with Acme Corp on Dec 22 at 14:30 | auto |

---

## [Application deleted] — ID 3
*(Application was deleted; historical events preserved)*

| Date | Event | Description | Source |
|---|---|---|---|
| Dec 09, 2026 | ➜ Application Submitted | Applied for Software Engineer at Unknown Co | auto |
```

### Reminders and notifications

**`check-reminders`**
```
jt.py check-reminders [--within-hours <int>] [--json]
```
- `--within-hours` defaults to 24. Must be a positive integer (exit 2 otherwise).
- Scans `applications` for entries where `interviewDate` and optionally
  `interviewTime` fall within the next N hours in the configured timezone.
- **Important:** Applications with no `interviewDate` (empty string) are excluded.
- **Important:** Applications with an `interviewDate` but no `interviewTime` are
  treated as date-only. They appear in `--upcoming-interviews` output but do NOT
  appear in `check-reminders` hour-based output unless `interviewDate` itself is
  today or tomorrow (the range is day-granular for date-only interviews).
- Read-only command. No writes. No lock required.
- This is an on-demand check. It is not a background scheduler. It cannot
  guarantee notifications while the agent is inactive. See §20 for this limitation.

**`list-notifications`**
```
jt.py list-notifications [--unread-only] [--json]
```
Returns persisted notifications. Notifications from deleted applications show
`"[Application deleted]"` as the company value and are clearly labeled.

**`mark-notification-read`**
```
jt.py mark-notification-read --id <int> [--json]
```
Sets `read: true` and `readAt` to current UTC timestamp for the specified
notification. Exit 1 if notification not found.

---

## 9. Agent Interaction Workflows

### First-time setup

```
Agent: "Let me initialize your job tracker. Where should I save your data?"
User: "~/job-search/data.json"
Agent runs: jt.py init --data ~/job-search/data.json
Agent: "Done. Data file created at ~/job-search/data.json (permissions: 0600).
        I'll use this location for all job tracking commands."
```

### Session start (recommended pattern — documented in SKILL.md)

At the start of every session involving job tracking, the agent runs:
```
Agent runs: jt.py check-reminders --data ~/job-search/data.json --json
```
If the result includes upcoming interviews, the agent surfaces them before
doing anything else:
```
Agent: "You have an interview with Acme Corp in 18 hours (Dec 22 at 14:30).
        Would you like to review your preparation notes?"
```

### Full application lifecycle: Applied → Interviewing → Offer → Hired

```bash
# 1. Log application
jt.py create-app --company "Acme Corp" --job-title "Backend Engineer" \
  --status APPLIED --create-kanban-card --json
# → Application #1, Kanban #1 created. Timeline: APPLICATION_SUBMITTED.

# 2. Phone screen scheduled — move Kanban card, no interview date yet
jt.py move-job --id 1 --status PHONE_SCREEN --json
# → Kanban: APPLIED → PHONE_SCREEN. App: APPLIED → INTERVIEWING.
#   NO timeline event (no interview date).

# 3. Phone screen date provided
jt.py patch-app --id 1 --interview-date 2026-12-18 --interview-time 10:00 --json
# → Timeline: INTERVIEW_SCHEDULED for 2026-12-18 10:00.

# 4. Repeat same date — idempotent, no duplicate
jt.py patch-app --id 1 --interview-date 2026-12-18 --interview-time 10:00 --json
# → Duplicate check: event exists for 2026-12-18 / 10:00. No new event.

# 5. Reschedule to new date
jt.py patch-app --id 1 --interview-date 2026-12-20 --interview-time 14:00 --json
# → New event: INTERVIEW_SCHEDULED for 2026-12-20 14:00.
#   Old event for 2026-12-18 remains as history.

# 6. Offer received
jt.py patch-app --id 1 --status OFFER --json
# → App: INTERVIEWING → OFFER. Kanban synced to OFFER.
#   Timeline: OFFER_RECEIVED.

# 7. Offer accepted
jt.py patch-app --id 1 --status HIRED --json
# → App: OFFER → HIRED. Kanban synced to HIRED.
#   Timeline: OFFER_ACCEPTED.
```

### Before bulk operations

```
Agent: "I'm about to update several records. Creating a backup first."
Agent runs: jt.py backup \
  --data ~/job-search/data.json \
  --output ~/job-search/data.backup.2026-12-15.json
Agent: "Backup created. Proceeding with updates."
```

---

## 10. Feature-by-Feature Migration Matrix

| Feature | Existing skill | Standalone | Classification |
|---|---|---|---|
| Application create | `POST /api/applications` → MySQL | Write to `data.json` | ✅ Equivalent |
| Application read | `GET /api/applications/{id}` | Read from `data.json` by ID | ✅ Equivalent |
| Application list/filter | Server-side SQL + pagination | Client-side filter, same flags | ✅ Equivalent |
| Keyword search | SQL `LIKE` on 4 fields | Python `in` on same 4 fields | ✅ Equivalent |
| Application update (PUT) | `PUT /api/applications/{id}` | Same reset semantics | ✅ Equivalent |
| Application patch (PATCH) | `PATCH /api/applications/{id}` | Same preserve semantics | ✅ Equivalent |
| Application delete | Cascades Kanban card | Same; marks timeline/notifications as deleted | ✅ Equivalent |
| Delete safeguard `--yes` | Required | Required; exit 2 without it | ✅ Equivalent |
| **Application status: HIRED** | Mapped to OFFER (lossy) | **Preserved as HIRED** | ✅ **Fixed** |
| Kanban list | `GET /api/jobs` with optional status | Filter over kanban array | ✅ Equivalent |
| Kanban create (standalone) | `POST /api/jobs` | `create-job` | ✅ Equivalent |
| Kanban create (linked) | 409 if already linked | Exit 1 if already linked | ✅ Equivalent |
| Kanban update (PUT) | Resets omitted notes/date/imageUrl | Same reset semantics | ✅ Equivalent |
| Kanban patch (PATCH) | Preserves omitted fields | Same preserve semantics | ✅ Equivalent |
| Kanban move | `PATCH /api/jobs/{id}/status` | `move-job --status` | ✅ Equivalent |
| Kanban delete | Unlinks application | Sets `kanbanCardId` to null | ✅ Equivalent |
| Status sync Kanban→App | PHONE_SCREEN→INTERVIEWING; HIRED→OFFER (lossy) | HIRED→HIRED (lossless) | ✅ **Fixed** |
| Notes sync Kanban→App | Syncs only when notes explicitly supplied | Same guard | ✅ Equivalent |
| Status sync App→Kanban | Direct mapping | Direct mapping including HIRED | ✅ Equivalent |
| Interview scheduling | `interviewDate`/`interviewTime` on AppUser | Same fields | ✅ Equivalent |
| **INTERVIEWING status ≠ scheduled interview** | Spring Boot created event fallback | No event without date | ✅ **Corrected** |
| Upcoming-interview filter | CLI-side, user's timezone | Identical logic, `zoneinfo` | ✅ Equivalent |
| **Timeline — no false INTERVIEW_SCHEDULED** | Backend created events on status | Only on explicit date | ✅ **Corrected** |
| Timeline duplicate prevention | Not explicitly documented | Explicit identity key | ✅ **Added** |
| Timeline view | `GET /api/timeline` grouped | `timeline` command | ✅ Equivalent |
| Timeline — deleted application events | Cascade-deleted | Retained with `[Application deleted]` label | ✅ **Improved** |
| Manual milestones | `POST /api/applications/{id}/events` | `add-milestone` command | ✅ Equivalent |
| PDF export | OpenPDF on server | Markdown (`export-timeline --format md`) | ⚠️ Replaced |
| Notifications (new job) | `NotificationService` on create | Written to notifications array | ✅ Equivalent |
| Notifications (24h reminder) | Background scheduler | `check-reminders` on demand | ⚠️ Reimplemented — on-demand |
| Notifications (1h / real-time) | Scheduler | **Not available** | ❌ Removed |
| **Notification mark-read** | `PATCH /api/notifications/{id}/read` | `mark-notification-read --id` | ✅ **Added to V1** |
| Dashboard stats | `GET /api/stats` and `GET /api/dashboard` | `stats` from `data.json` | ✅ Equivalent |
| **Weekly activity from real timestamps** | MySQL `createdAt` grouping | `createdAt` stored at creation; never estimated | ✅ **Explicit requirement** |
| Language preference | `PUT /api/auth/preferences` → MySQL | `set-preferences --language` → JSON | ✅ Equivalent |
| Timezone preference | `PUT /api/auth/preferences` → MySQL | `set-preferences --timezone` → JSON | ✅ Equivalent |
| `validate-data` command | Not present | New `validate-data` command | ✅ **Added to V1** |
| Resume/cover-letter attachment | Uploaded to server | Path stored only | ⚠️ Reimplemented |
| Kanban company images | Uploaded to server | Path or URL stored | ⚠️ Reimplemented |
| User authentication | JWT / Spring Security | Not present — single-owner local file | ❌ Removed — not needed |
| Multi-user isolation | Per-user rows | Not present | ❌ Removed |
| Google OAuth | `POST /api/auth/google` | Not present | ❌ Removed |

---

## 11. Concurrent Access Strategy

### The risk

If two agent processes load `data.json`, mutate different records, and write back,
one write silently overwrites the other. Atomic write-then-rename prevents file
corruption but does not prevent this lost-update problem.

### Strategy: exclusive file locking, fail-closed

Every mutating command acquires an exclusive lock on `data.json.lock` before
reading `data.json`. The lock is held through the complete read-modify-write
cycle. The data file is re-read after acquiring the lock (not before), ensuring
the in-memory state reflects any writes made by other processes while this one
was waiting.

If locking is unavailable on the current platform, the script **exits 1 with an
error** rather than silently skipping the lock. The user is told their platform
does not support safe concurrent access and that they should ensure only one
process uses the file at a time.

```
Supported platforms:
  POSIX (Linux, macOS): fcntl.flock (non-blocking with retry loop)
  Windows: msvcrt.locking
  Other: fail closed — exit 1 with explicit message
```

The script detects the platform at import time and selects the correct
implementation. It never falls back to "no locking" silently.

### POSIX locking (fcntl)

```
Lock file: data.json.lock
Timeout: 10 seconds (documented constant; not configurable in V1)
Retry interval: 0.1 seconds
Lock type: LOCK_EX | LOCK_NB (non-blocking with retry loop)
```

Sequence for every mutating operation:
1. Open `data.json.lock` with `O_CREAT | O_WRONLY` (creates if absent; harmless if present).
2. Acquire `LOCK_EX` with retry loop until timeout.
3. On timeout: close fd, exit 1 with message naming the lock file.
4. After acquiring: load `data.json` (reading inside the lock).
5. Apply mutation.
6. Run backup rotation.
7. Write temp file, fsync, rename to `data.json`.
8. Release lock (`LOCK_UN`), close fd.

### Windows locking (msvcrt)

`msvcrt.locking` with `LK_NBLCK` mode and the same 10-second retry loop.

### Lock-file lifecycle and crash recovery

The lock file (`data.json.lock`) is created on the first mutation and is never
deleted. It is a persistent companion to `data.json`. The OS kernel lock
(not the file itself) is released automatically when:
- The process exits normally.
- The process is killed.
- The file descriptor is closed for any reason.

A stale lock file on disk is harmless: the next process opens the same file
and acquires the kernel lock. Users should **never** be told to delete the lock
file as a recovery step. Doing so races with a lock-holding process and can cause
data corruption.

### Reader safety during writes

Read-only operations (`list-apps`, `get-app`, `stats`, `timeline`, `check-reminders`,
`list-notifications`, `validate-data`) do not acquire the lock.

The atomic rename used by the writer (`os.replace`) ensures that a concurrent
reader either sees the complete old file or the complete new file. It never sees
a partially written file. This is the POSIX guarantee of `rename(2)`. On Windows,
`os.replace` is best-effort atomic; a reader on Windows that opens the file
during a concurrent write may see an error, which it should handle by retrying
the read once.

### Process-level concurrency vs. thread-level

Tests must spawn actual subprocesses for concurrency testing (see §21, CA tests).
Thread-level tests are insufficient because `fcntl.flock` locking semantics
differ between threads (not recommended for per-thread locking) vs. processes.

---

## 12. Backup and Recovery Strategy

### When backups are created

Automatic backup rotation occurs immediately before any mutating write to the
data file. This includes:
- `update-app`, `patch-app`, `delete-app`
- `update-job`, `patch-job`, `move-job`, `delete-job`
- `add-milestone`
- `set-preferences`
- `restore` — backs up the **current** `data.json` before replacing it, so a
  failed or unwanted restore can itself be undone.

**Why `create-app` and `create-job` are excluded:**
Creating a new record adds to the file; it does not modify or delete existing
records. If a create operation fails mid-way, the previous state (which lacked
the new record) is still valid and recoverable via the atomic write guarantee.
Backing up before every create would double the I/O on the most common operation
and produce backups that differ from the current file by only one new record —
providing no meaningful recovery value.

**Why `mark-notification-read` is excluded:**
This command toggles a boolean field (`read`) and sets a timestamp (`readAt`).
It is not a structural mutation: it cannot corrupt application records, delete
data, or change identifiers. The worst consequence of losing a `mark-notification-read`
write is that a notification appears unread again on the next session — a minor
inconvenience, not data loss. Triggering a full backup rotation for this operation
would impose disproportionate overhead.

**Why `init` is excluded:**
`init` creates a new file. There is no existing data to protect.

**Backup failure aborts the write:** If the backup rotation fails at any step
(e.g. disk full, permission error), the mutation is aborted and the original
`data.json` is left unchanged. The user is told which step failed and that their
data was not modified.

### Backup naming and rotation

```
Before write:
  data.json.bak.2 → data.json.bak.3   (oldest retained; overwrites any existing .bak.3)
  data.json.bak.1 → data.json.bak.2
  data.json       → data.json.bak.1   (copy, not move; uses shutil.copy2)

Then write new data.json atomically.
```

All rotation steps happen inside the exclusive lock.

**If backup creation fails:** The write is aborted. The error is reported to the
user. The original `data.json` is not modified. The user is told which backup
step failed.

### Atomic write sequence

```
1. Create a temp file in the same directory as data.json (mkstemp, suffix=".tmp")
2. Write JSON to the temp file (indent=2, ensure_ascii=False)
3. flush() — flush Python buffer to OS
4. fsync() — flush OS buffer to disk (best-effort; not available on all platforms)
5. close temp file
6. os.replace(tmp_path, data_path)  — atomic rename
```

If any step fails:
- Try to delete the temp file.
- Raise the error.
- The original `data.json` is never touched.

Stale temp files (`.tmp` suffix, older than 60 seconds, in the data directory)
are cleaned up with a warning on the next invocation. This handles the case where
the process crashed between writing the temp file and renaming it.

### Corrupted-file detection

On every load, `jt.py` performs:
1. File read — `FileNotFoundError` → exit 1 with init instructions.
2. `json.loads` — `JSONDecodeError` → exit 1 with line number, message, and
   recovery command. The corrupted file is never overwritten.
3. Schema-version check — `version` field missing, not an integer, a boolean,
   zero, negative, or any value other than `1` → exit 1 with a specific message.
   This applies during normal load (not just restore). The same logic is used in
   both `load` and the restore validation so the two commands always agree.

If the data file is corrupted, the error message always includes:
- The specific problem (line number for JSON errors).
- The path to the most recent automatic backup.
- The exact `restore` command to run.

### Restore validation

`restore` validates the backup file through all checks listed in §8 `restore`
command specification. If any check fails, exit 1 with a specific message. The
current `data.json` is not touched.

### Manual backup and restore commands

```bash
# Manual backup before a risky operation
jt.py backup --output ~/job-search/data.backup.2026-12-15.json

# Inspect backup before restoring
jt.py validate-data --data ~/job-search/data.backup.2026-12-15.json

# Restore
jt.py restore --from ~/job-search/data.backup.2026-12-15.json \
  --data ~/job-search/data.json --yes
```

### Recovery workflow (documented verbatim in SKILL.md)

```
If data.json appears corrupted:
1. Run: jt.py validate-data --data ~/job-search/data.json
   to see the specific problem.

2. Check automatic backups:
   jt.py validate-data --data ~/job-search/data.json.bak.1

3. If the backup is valid:
   jt.py restore --from ~/job-search/data.json.bak.1 \
     --data ~/job-search/data.json --yes

4. Verify the restored data:
   jt.py list-apps --data ~/job-search/data.json

If no backup is available, open data.json in a text editor.
JSON truncation is usually a missing closing ] or }. Fix and
re-run validate-data to confirm before using the file.
```

---

## 13. Attachment Storage Strategy

### How it works

No files are copied, moved, uploaded, read, or downloaded. The buyer's filesystem
path (or URL for Kanban images) is stored as a string in `data.json`. The file
remains on the buyer's machine under their control.

The skill does not recreate the Spring Boot upload API. It records paths only.

### Path safety

The skill stores paths as strings. It cannot guarantee complete traversal
protection for every OS and filesystem configuration. The following layers are
applied; their limitations are documented explicitly.

**Layer 1 — `..` component check, platform-explicit:**

`pathlib.PurePath` selects its parsing rules based on the OS the Python
interpreter is running on. When `jt.py` runs on Linux (which is the case in the
Agensi execution environment and typical CI/development), `PurePath` uses POSIX
rules and does **not** parse Windows backslash separators. A path like
`C:\Users\..\etc\passwd` is treated as a single component on POSIX, so the `..`
is not found and the traversal is not detected.

To handle both path styles regardless of the host OS, the check runs against
**both** `PurePosixPath` and `PureWindowsPath` and rejects the value if either
parser finds a `..` component:

```python
from pathlib import PurePosixPath, PureWindowsPath

def _has_traversal(val: str) -> bool:
    """Return True if the path contains '..' under either POSIX or Windows parsing."""
    try:
        if ".." in PurePosixPath(val).parts:
            return True
    except Exception:
        pass
    try:
        if ".." in PureWindowsPath(val).parts:
            return True
    except Exception:
        pass
    return False
```

If `_has_traversal(val)` returns `True`, the input is rejected with exit 2.

**What this protects against:**
- POSIX traversal: `/home/user/../etc/passwd` — detected by `PurePosixPath`.
- Windows traversal with backslashes: `C:\Users\..\etc\passwd` — detected by
  `PureWindowsPath` even when the script runs on Linux.
- Mixed separators: `C:/Users/../etc` — detected by both parsers.

**What this does not protect against:**
- Symlinks pointing outside any intended directory (see Layer 3).
- Encoded traversal sequences (e.g. URL-percent-encoded `%2F..%2F`) — no URL
  decoding is applied; these pass through as literal characters.
- Absolute paths pointing to sensitive system files (e.g. `/etc/passwd`). The
  skill does not restrict which absolute paths are stored; it only records paths
  and never reads the referenced files.

**Layer 2 — UNC path rejection:**
- Paths starting with `\\` or `//` (Windows UNC / POSIX root-relative) are
  rejected (exit 2) because they may reference remote shares.
- Windows drive-letter paths (e.g. `C:\Users\alice\resume.pdf`) are accepted.
  On POSIX, such a path is stored as-is but will not resolve to the intended file
  if the buyer later runs on a POSIX system. SKILL.md advises buyers to prefer
  absolute POSIX paths for cross-platform reliability.

**Layer 3 — Symlink limitation (all platforms):**
The skill does not resolve symlinks. A path that passes all checks above may
still point outside any intended directory via a symlink chain. Preventing this
would require calling `os.path.realpath` and checking the resolved path at
validation time, which would (a) access the filesystem, (b) fail if the file does
not yet exist, and (c) differ from the Agensi temp-file execution environment.
This limitation is documented explicitly in LIMITATIONS.md.

**Layer 4 — Extension allowlist:**
Resume/cover letter: `.pdf`, `.doc`, `.docx`, `.txt`, `.rtf` only (case-insensitive).
Kanban image URL (local path): `.png`, `.jpg`, `.jpeg`, `.gif`, `.webp` only.
Applied using `PurePosixPath(val).suffix.lower()` as the primary check, with
`PureWindowsPath(val).suffix.lower()` as the fallback for Windows-style paths.
Paths that are `http://` or `https://` URLs are exempt from the extension check.

**Layer 5 — Length:**
≤ 512 characters.

### Missing-file warning

When `get-app` or `list-apps` returns a record and the stored resume or
cover-letter path does not exist on disk, a warning is printed to stderr:
```
Warning: resume file not found: /home/alice/docs/resume-2026.pdf
         The path is recorded in your data but the file cannot be found.
```
This does not affect the exit code.

The check is performed only when the path is a local filesystem path, not for
`http://` or `https://` URLs.

### Listing, replacing, removing

- `patch-app --resume <new-path>` — replaces the path.
- `update-app` without `--resume` — clears the path (PUT resets all optional fields).
- `patch-app --resume ""` — clears the path explicitly.
- `patch-job --remove-image` — resets `imageUrl` to `""`.

### Documented limitation vs. existing skill

The existing skill stores files on the server, serves them with authentication,
and validates file content with magic-byte inspection. The standalone skill stores
paths only. No file content is read or validated beyond the extension string.
Documented explicitly in LIMITATIONS.md.

---

## 14. Timezone and Date Handling Strategy

### Storage conventions

| Field | Storage format | Notes |
|---|---|---|
| `createdAt`, `updatedAt`, `occurredAt` | ISO 8601 UTC: `2026-12-15T09:00:00Z` | Always UTC |
| `interviewDate`, `eventDate` | Local date: `YYYY-MM-DD` | No timezone; represents the user's intended date |
| `interviewTime`, `eventTime` | 24-hour: `HH:mm` or `null`/`""` | Absence means "no time specified", NOT midnight |

**A missing `interviewTime` is never interpreted as 00:00.** Applications with a
date but no time are date-only interviews. They appear in `--upcoming-interviews`
but are excluded from exact-hour reminder calculations in `check-reminders`.

### Timezone resolution — strict rules

```
1. If preferences.timezone is set and valid → use it.
2. If preferences.timezone is "" or "UTC" → use UTC.
3. If preferences.timezone is set but ZoneInfoNotFoundError is raised:
     a. For set-preferences: exit 2. Do not store the value.
     b. For display/filtering operations: exit 1 with a clear message:
        "Configured timezone 'Africa/Addis_Ababa' cannot be loaded.
         The system IANA timezone database may be unavailable.
         Run: jt.py set-preferences --timezone UTC
         to use UTC until the timezone database is restored."
4. If zoneinfo module itself is unavailable (ImportError):
     a. Exit 1 with message explaining Python 3.9+ is required for timezone support.
        UTC is not silently used because operations on wrong dates corrupt user data.
```

The system **never silently falls back to UTC** when a configured timezone is
invalid or unavailable. The user is told what is wrong and how to fix it. This
prevents silent date miscalculations (e.g. wrong day for upcoming-interview
filtering) that would be worse than a visible error.

### IANA timezone database on Windows

On Windows, Python's `zoneinfo` module requires the `tzdata` package when the
system IANA database is absent. The script detects this at the point of use:
- If `zoneinfo.ZoneInfo("America/New_York")` raises `ZoneInfoNotFoundError`
  on Windows, the error message tells the user to install `tzdata`:
  `pip install tzdata`
- This is documented in LIMITATIONS.md and in SKILL.md under Requirements.

### Daylight-saving time

`zoneinfo` correctly converts UTC instants to local times. It does **not**
automatically raise an error when a user-supplied local time string is ambiguous
or nonexistent. The script must validate local times explicitly.

#### Detecting nonexistent local times (spring-forward gaps)

A local time is nonexistent if it falls in the gap created when clocks spring
forward. The algorithm uses a round-trip validation:

```
1. Parse the user's date + time as a naive datetime.
2. Attach the user's timezone using replace(tzinfo=tz).
3. Convert to UTC: utc_dt = local_dt.utctimetuple() + timedelta approach,
   or more precisely: utc_dt = local_dt.astimezone(datetime.timezone.utc)
4. Convert back to local: roundtrip = utc_dt.astimezone(tz)
5. If roundtrip.time() != original naive time → the time was nonexistent;
   it was silently shifted by the OS/zoneinfo fold resolution.
6. Exit 2 with a message identifying the gap.
```

Example: `2026-03-08 02:30` in `America/New_York`. Clocks skip from 02:00 to
03:00. `replace(tzinfo=...)` silently moves this to 03:30 EST. The round-trip
comparison detects that `03:30 != 02:30` and exits 2:
```
Error: 02:30 on 2026-03-08 does not exist in America/New_York
       (clocks spring forward past that time). Use a time before 02:00 or
       after 03:00.
```

#### Detecting ambiguous local times (fall-back duplicates)

A local time is ambiguous if it occurs twice during a DST fall-back. The script
detects this using the `fold` attribute:

```
1. Parse the user's date + time as a naive datetime.
2. Create two candidates:
     dt_first = naive.replace(tzinfo=tz)              # fold=0, first occurrence (DST)
     dt_second = naive.replace(tzinfo=tz, fold=1)     # fold=1, second occurrence (STD)
3. If dt_first.utcoffset() != dt_second.utcoffset():
     → the time is ambiguous.
```

**Policy for ambiguous times:** The script does **not** exit with an error.
Instead, it always uses `fold=0` (the first occurrence — the DST / earlier UTC
offset) and prints an informational warning to stderr:

```
Warning: 01:30 on 2026-11-01 is ambiguous in America/New_York
         (clocks fall back through this time). Using the first occurrence (EDT, UTC-4).
         To use the second occurrence, reschedule with an explicitly non-ambiguous time.
```

V1 does not support a `--fold` override flag. `fold=0` is the fixed policy for
all ambiguous local times. If a user needs the second occurrence, they should
schedule the interview at a non-ambiguous time (before 01:00 or after 02:00 on
the transition date). This is documented in `LIMITATIONS.md`.

#### UTC comparison for reminder calculations

Reminder calculations always convert **both** the interview time and the current
time to UTC before comparing. Local-time arithmetic is never used for duration
calculations because DST transitions can cause local-time deltas to be wrong by
one hour.

```python
def is_within_hours(interview_date: str, interview_time: str,
                    user_tz, within_hours: int) -> bool:
    """
    Both timestamps converted to UTC before comparison.
    interview_time may be empty; in that case, date-only granularity is used.
    """
    now_utc = datetime.datetime.now(tz=datetime.timezone.utc)

    if not interview_time:
        # Date-only: compare calendar dates in the user's timezone
        today_local = now_utc.astimezone(user_tz).date()
        interview_date_obj = datetime.date.fromisoformat(interview_date)
        days_ahead = (interview_date_obj - today_local).days
        return 0 <= days_ahead <= (within_hours // 24)

    # Parse as naive local datetime
    naive_dt = datetime.datetime.fromisoformat(f"{interview_date}T{interview_time}")
    # Attach timezone (fold=0 by default; silently uses first occurrence for ambiguous times)
    local_dt = naive_dt.replace(tzinfo=user_tz)
    # Convert to UTC for arithmetic
    interview_utc = local_dt.astimezone(datetime.timezone.utc)
    delta = interview_utc - now_utc
    return 0 <= delta.total_seconds() <= within_hours * 3600
```

This ensures that a 23-hour reminder for an interview at 11:00 AM on the day
after a fall-back is correctly computed as 23 hours away, not 22 or 24.

**`Africa/Addis_Ababa`** is UTC+3 year-round (no DST). The ambiguous/nonexistent
time checks will never trigger for this timezone; they add no overhead beyond the
offset lookup.

### Upcoming-interview filtering

```python
def resolve_today_in_tz(prefs: dict) -> datetime.date:
    """
    Returns today's date in the user's configured timezone.
    Fails closed: raises CliRuntimeError if timezone cannot be loaded,
    rather than silently falling back to UTC.
    """
    tz_str = prefs.get("timezone", "UTC") or "UTC"
    if tz_str == "UTC":
        return datetime.datetime.now(tz=datetime.timezone.utc).date()
    try:
        import zoneinfo
        tz = zoneinfo.ZoneInfo(tz_str)
        return datetime.datetime.now(tz=tz).date()
    except zoneinfo.ZoneInfoNotFoundError:
        raise CliRuntimeError(
            f"Configured timezone '{tz_str}' cannot be loaded. "
            "Run: jt.py set-preferences --timezone UTC"
        )
```

Filter logic (unchanged from existing CLI fix):
```python
def filter_upcoming(apps: list, today: datetime.date) -> list:
    result = []
    for app in apps:
        raw = str(app.get("interviewDate") or "").strip()
        if not raw:
            continue
        try:
            parsed = datetime.date.fromisoformat(raw)
        except ValueError:
            continue  # malformed date — skip; validate-data will catch it
        if parsed >= today:
            result.append(app)
    return result
```

### Interview reminder time comparison

See §14 "Daylight-saving time — UTC comparison for reminder calculations" for the
authoritative `is_within_hours` algorithm. All duration comparisons convert both
the interview time and the current wall-clock time to UTC before subtracting.
Local-time arithmetic is never used for duration calculations.

### Past interview dates

Past interview dates are accepted and stored without error. They appear in the
timeline. They do not appear in `--upcoming-interviews` output (correctly
excluded because `parsed < today`). They do not trigger `check-reminders` because
the delta is negative. The user is not warned that an interview date is in the
past unless `validate-data` is run, which reports past interview dates as
informational warnings.

### Timezone test cases

| ID | Scenario | Timezone | UTC now | interviewDate | interviewTime | Expected |
|---|---|---|---|---|---|---|
| TZ-01 | UTC user, interview today | UTC | 2026-12-14T22:00Z | 2026-12-14 | — | Included in upcoming |
| TZ-02 | EAT user, interview yesterday in EAT | Africa/Nairobi | 2026-12-14T22:00Z | 2026-12-14 | — | Excluded (yesterday in EAT) |
| TZ-03 | EAT user, interview today in EAT | Africa/Nairobi | 2026-12-14T22:00Z | 2026-12-15 | — | Included |
| TZ-04 | Addis Ababa (UTC+3), date boundary | Africa/Addis_Ababa | 2026-12-14T21:00Z | 2026-12-14 | — | Excluded (22:00 EAT = already 15th) |
| TZ-05 | DST end, US/Eastern | America/New_York | 2026-11-01T05:30Z | 2026-11-01 | — | Included |
| TZ-06 | DST end, hour reminder, 23h away | America/New_York | 2026-11-01T12:00Z | 2026-11-02 | 11:00 | Included (23h delta) |
| TZ-07 | Date-only interview, 2 days away | UTC | 2026-12-15T12:00Z | 2026-12-17 | — | Excluded from check-reminders --within-hours 24; included with --within-hours 48 |
| TZ-08 | Invalid timezone loaded | Invalid/Zone | — | 2026-12-15 | — | Exit 1, clear error |
| TZ-09 | Missing timezone (empty string) | "" | 2026-12-15T00:00Z | 2026-12-15 | — | Uses UTC |
| TZ-10 | Nonexistent DST time | America/New_York | — | 2026-03-08 | 02:30 | Exit 2, nonexistent time error |

---

## 15. Application Deletion and Historical Records

### Behavior on `delete-app`

When `delete-app --id <n> --yes` is executed:

1. The `applications[n]` entry is removed from the array.
2. If `applications[n].kanbanCardId` is set, the matching `kanban` entry is also
   removed.
3. All `timeline` entries where `applicationId == n` have `deletedApplication`
   set to `true`. They are **not removed**.
4. All `notifications` entries where `applicationId == n` have `deletedApplication`
   set to `true`. They are **not removed**.
5. `_meta` counters are not changed. The deleted ID is never reused.

### Statistics and deleted applications

The `stats` command counts **active application records** — records currently
present in the `applications` array. Deleted applications are not counted in
any status total.

This is consistent with the data model: when an application is deleted, its
entry is removed from `applications`. The five status counts in `stats` reflect
the current state of open/active applications.

**Historical activity (weekly counts)** are derived from `createdAt` timestamps.
Once an application is deleted, its `createdAt` timestamp no longer exists in
the `applications` array, so it is not counted in historical weekly activity
either.

**Rationale:** `stats` is a dashboard showing the user's current pipeline state.
It answers "where do I stand right now?" Deleted applications are no longer part
of the active pipeline. Including them would inflate status counts and confuse
the funnel view.

**If the user needs historical context** (e.g. "how many total applications have
I ever made?"), the `timeline` command is the right tool — it retains events from
deleted applications and can be counted or exported. This distinction is
documented in `sample-workflows.md`.

### Rationale for retaining timeline and notification records

The timeline represents a factual history of events. The user applied, scheduled
interviews, and made decisions. Deleting the application record (because, for
example, they want to remove it from their active list) does not un-make those
events. Retaining them:

- Preserves accountability (the user can review their history).
- Avoids accidental data loss when applications are deleted by mistake.

### Display rules for deleted-application records

**`timeline` command:**
Applications with `deletedApplication: true` on their events are shown with a
`[Application deleted]` heading and a note:
```
[Application deleted] — ID 7
  *(Application was deleted; historical events are preserved below)*
  ➜ Application Submitted    Dec 10, 2026
  ◆ Interview Scheduled      Dec 15, 2026
```

**`list-notifications` command:**
Notifications with `deletedApplication: true` show `[deleted]` in place of the
company name:
```
[7] INTERVIEW_REMINDER_24H — [deleted] — Interview reminder: Dec 15, 2026 10:00
    (Application has been deleted; this notification is historical)
```

**`timeline --application-id <n>` where n is a deleted application:**
Still returns events (with the deleted label). Does not exit 1.

**`export-timeline`:**
Exports deleted-application events with their labels. Does not skip them.

### No ID reuse

`_meta.nextApplicationId` is a monotonically increasing counter. After deleting
application #7, the next created application will be #8 (or higher, depending on
prior creates). This prevents timeline events for deleted application #7 from
accidentally becoming associated with a new application #7.

### Tests for deletion behavior

See §21, section DL (data layer deletion) and TL (timeline) test cases.

---

## 16. Kanban Presentation Requirements

### The status/schedule distinction

An application's `status` being `INTERVIEWING` means it is in an interview
process. It does not mean an interview is scheduled. These are independent facts:

- `status = INTERVIEWING` and `interviewDate = ""` → in interview process, no date set
- `status = INTERVIEWING` and `interviewDate = "2026-12-22"` → in interview process, interview scheduled

The Kanban board and all display output must make this distinction visible.

### CLI display format

For `list-jobs` (human-readable, non-JSON):

```
Card #1: Backend Developer — Acme Corp
  Status  : INTERVIEWING
  Schedule: Interview not scheduled
  Linked  : App #1

Card #2: Software Engineer Intern — OpenAI
  Status  : INTERVIEWING
  Schedule: Interview scheduled: 2026-12-22 at 10:00
  Linked  : App #4

Card #3: Junior Software Engineer — Amazon
  Status  : REJECTED
  Schedule: —
  Linked  : App #3
```

For `list-jobs --json`, each card includes an `interviewScheduled` boolean and
`interviewDate`/`interviewTime` fields drawn from the linked application:
```json
{
  "id": 2,
  "title": "Software Engineer Intern — OpenAI",
  "status": "INTERVIEWING",
  "interviewScheduled": true,
  "interviewDate": "2026-12-22",
  "interviewTime": "10:00",
  "applicationId": 4
}
```

### In `stats` output

The stats command includes a summary:
```
Interviewing     : 2
  with scheduled interview : 1
  interview not yet set    : 1
```

---

## 17. Input Validation and Security

All inputs are validated before the data file is read or written.

| Input | Rule | Error |
|---|---|---|
| `--company`, `--job-title` | Non-blank, ≤ 150 chars | Exit 2 |
| `--title` (kanban) | Non-blank, ≤ 200 chars | Exit 2 |
| `--description` | ≤ 50,000 chars | Exit 2 |
| `--notes` | ≤ 20,000 chars | Exit 2 |
| `--app-link` | `http://` or `https://`; ≤ 1,024; no credentials in URL (`@` before host) | Exit 2 |
| `--status` (app) | `APPLIED\|INTERVIEWING\|OFFER\|HIRED\|REJECTED` | Exit 2 |
| `--status` (kanban) | `APPLIED\|PHONE_SCREEN\|INTERVIEWING\|OFFER\|REJECTED\|HIRED` | Exit 2 |
| `--interview-date`, `--date` | `datetime.date.fromisoformat(val)` must succeed | Exit 2 |
| `--interview-time` without `--interview-date` | Rejected — time without date is meaningless | Exit 2 |
| `--interview-time` | `HH:mm`; `datetime.time.fromisoformat(val)` must succeed | Exit 2 |
| `--resume`, `--cover-letter` | ≤ 512; path safety checks (§13); extension allowlist | Exit 2 |
| `--image-url` | ≤ 512; path safety (§13) or `http(s)://` URL | Exit 2 |
| `--timezone` | `zoneinfo.ZoneInfo(val)` must succeed; ≤ 64 chars | Exit 2 |
| `--language` | `en` or `es` | Exit 2 |
| `--id` | Positive integer | Exit 2 |
| `--application-id` | Positive integer | Exit 2 |
| `--page` | Non-negative integer | Exit 2 |
| `--size` | Integer 1–100 | Exit 2 |
| `--within-hours` | Positive integer | Exit 2 |
| `--data` path | No `..` components (checked via `PurePosixPath` and `PureWindowsPath`); parent must exist on write operations | Exit 2 |
| `--output` path | No `..` components; parent directory writable | Exit 2 |
| `--from` path (restore) | Must exist and be readable | Exit 1 |

**No URL fetching.** `appLink` and `imageUrl` URLs are stored as strings, never
fetched. No `urllib`, `http.client`, or `socket` calls for external hosts.

**No code execution from data.** `json.loads` only. No `eval`, `exec`, `pickle`,
`yaml.load`, or any dynamic import using data from the file.

**File permissions.** `data.json` is created with mode `0600` (owner read/write
only). The `.lock` file is created with mode `0600`.

**Invalid input never partially modifies the file.** All validation runs before
the lock is acquired. If validation fails, the file is never touched.

---

## 18. Error Handling

### Error categories and format

```
Error: <short, specific description>
  <optional detail — what exactly went wrong>
  <optional recovery instruction>
```

| Situation | Exit | Example message |
|---|---|---|
| Invalid status value | 2 | `Error: Invalid status 'PENDING'. Allowed: APPLIED, INTERVIEWING, OFFER, HIRED, REJECTED.` |
| Record not found | 1 | `Error: Application #99 not found in data.json.` |
| Corrupt JSON | 1 | `Error: data.json is not valid JSON (line 42, col 8): Expecting ',' delimiter. Original preserved. Restore: jt.py restore --from data.json.bak.1 --data data.json --yes` |
| Lock timeout | 1 | `Error: Could not acquire lock on data.json.lock after 10s. Another agent session may be running. Wait and retry, or investigate which process holds the lock.` |
| Locking unavailable | 1 | `Error: File locking is not supported on this platform. Safe concurrent access cannot be guaranteed. Ensure only one agent session uses data.json at a time.` |
| Invalid timezone | 2 | `Error: Timezone 'Invalid/Zone' is not a valid IANA identifier. Run: jt.py set-preferences --timezone UTC` |
| Configured timezone unavailable | 1 | `Error: Configured timezone 'Africa/Addis_Ababa' cannot be loaded (IANA database not found). On Windows, install tzdata: pip install tzdata` |
| Nonexistent DST time | 2 | `Error: 02:30 on 2026-03-08 does not exist in America/New_York (clocks spring forward). Use a time before 02:00 or after 03:00.` || Duplicate milestone | 1 | `Error: An INTERVIEW_SCHEDULED event already exists for application #1 on 2026-12-22 at 10:00. Use a different date/time to record a rescheduled interview.` |

### `--json` error format

When `--json` is passed, all errors go to stderr as JSON (not stdout):
```json
{"error": true, "code": 2, "message": "Invalid status 'PENDING'. Allowed: ..."}
```
stdout remains empty on error so it can be safely piped.

### Stale temp-file cleanup

If a previous run left a `.tmp` file (crashed between write and rename), the
next invocation cleans up stale temp files older than 60 seconds in the data
directory with a warning:
```
Warning: Cleaned up stale temp file: data.json.abc123.tmp (from interrupted write)
```

---

## 19. Agensi Runtime Persistence — Proof-of-Concept Requirement

### The unverified assumption

The standalone architecture assumes the buyer's AI agent can:
1. Run a Python script from a temporary file and pass a `--data` path to a
   persistent local file.
2. Read back the same file in a separate session and find the data unchanged.
3. Modify the data in the second session and find the modification in a third.

**This has not been verified in the actual Agensi execution environment.**

The workflow simulations in this planning document are conversational: they
demonstrate logical consistency but do not prove file I/O persistence.

### Why this matters

If Agensi's execution environment:
- Runs scripts in a sandboxed container that is destroyed after the session, or
- Does not give the agent a consistent view of the buyer's filesystem across
  sessions,

then the entire data persistence model is blocked and an alternative architecture
is required (e.g. cloud-hosted data, or agent-managed conversation memory).

### Phase 0 — Minimal persistence experiment (must run before Phase 1)

**Phase 0 uses a disposable minimal script, not `jt.py`.** This is intentional:
`jt.py` does not exist yet. Phase 0 must not create or depend on any Job Tracker
implementation file.

The Phase 0 script is a ~10-line throwaway that any developer can write in
minutes. It is not shipped in the final package and must be discarded after the
experiment. It must not be committed to the repository.

**Phase 0 script (write inline; do not save to repo):**
```python
# poc_persist.py — disposable Phase 0 test; delete after experiment
import json, sys, pathlib, datetime

path = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("poc_data.json")
mode = sys.argv[2] if len(sys.argv) > 2 else "read"

if mode == "init":
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"created": datetime.datetime.utcnow().isoformat() + "Z",
                                 "value": "initial"}), encoding="utf-8")
    print(f"Created: {path}")

elif mode == "write":
    data = json.loads(path.read_text(encoding="utf-8"))
    data["value"] = sys.argv[3] if len(sys.argv) > 3 else "modified"
    path.write_text(json.dumps(data), encoding="utf-8")
    print(f"Written: {path}")

else:  # read
    data = json.loads(path.read_text(encoding="utf-8"))
    print(json.dumps(data, indent=2))
```

**Three-session test sequence:**

```
Session 1:
  python3 poc_persist.py ~/poc_data.json init
  python3 poc_persist.py ~/poc_data.json read
  → Confirm output includes "value": "initial"
  End session.

Session 2 (genuinely separate — close and reopen the agent):
  python3 poc_persist.py ~/poc_data.json read
  → If this fails (file not found): architecture is BLOCKED.
  → If this succeeds: continue.
  python3 poc_persist.py ~/poc_data.json write "session2-modified"
  End session.

Session 3 (genuinely separate):
  python3 poc_persist.py ~/poc_data.json read
  → Confirm output includes "value": "session2-modified"
  → If it shows "initial" instead: write persistence is BLOCKED.
```

**Path consistency test:**
In each session, also run the following one-liner to print the fully-resolved
absolute path that the agent is using:
```python
from pathlib import Path; print(Path("~/poc_data.json").expanduser().resolve())
```
Compare the output across all three sessions. It must be identical. If the path
differs between sessions, the agent is resolving `~` or relative paths
inconsistently and the `--data` flag must be passed with a pre-expanded absolute
path in the actual skill usage.

**Delete `poc_persist.py` and `poc_data.json` after the experiment completes.**

### Results classification

| Outcome | Action |
|---|---|
| All three sessions succeed | Persistence confirmed. Proceed to Phase 1. |
| Session 2 fails (file not found) | Architecture blocked. Investigate cloud storage alternatives. |
| Session 2 succeeds but Session 3 shows stale value | Write persistence blocked. Investigate environment constraints. |
| Path is inconsistent across sessions | **Phase 1 remains blocked.** An inconsistent path is an unresolved persistence problem, not a configuration note. Identify a genuinely shared persistent path that all agent sessions resolve to the same absolute location. Repeat the full three-session experiment using that path. Phase 1 may proceed only after all three sessions successfully read and write the same file at the same resolved path. |

**Phase 1 must not begin until this experiment has been completed and its result
recorded. The result — confirmed or blocked — must be documented in this section.**

---

## 20. Known Limitations and Trade-offs

### Features that require a continuously running process

These cannot be provided by a local-file skill. They are explicitly not available.

| Feature | Why not available | What is provided instead |
|---|---|---|
| Automatic 24h interview reminder | Requires background scheduler | `check-reminders --within-hours 24` on demand; SKILL.md instructs agent to run it at session start |
| Automatic 1h interview reminder | Same | `check-reminders --within-hours 1` on demand |
| Real-time interview alert | Same | Not available |
| SSE notification stream | Requires persistent HTTP server | Not available |

**Important:** `check-reminders` is explicitly described as an on-demand check
in all documentation. It is not described as a background reminder or automatic
notification. The user will only receive interview reminders if they start a
session and the SKILL.md instructs the agent to run `check-reminders`.

### Feature differences from the API-connected skill

| Feature | Standalone behavior | Impact |
|---|---|---|
| PDF export | Markdown (`export-timeline --format md`) | No visual layout. Agent renders Markdown inline. |
| File uploads | Path stored; file not uploaded | Buyer's files stay on their machine. No magic-byte check. |
| Multi-user | Single-owner local file | No impact for individual buyer. |
| File content validation | Extension check only | Marginally weaker. Documents the limitation. |
| Pagination | Fully client-side | No performance issue at typical scale (< 1,000 records). |

### Platform limitations

| Issue | Affected platform | Mitigation |
|---|---|---|
| `fcntl` unavailable | Windows | `msvcrt.locking` used instead |
| IANA timezone database absent | Windows (some configurations) | Error message instructs `pip install tzdata` |
| `os.replace` atomicity | Windows best-effort | Error handling on rename failure; documented |
| Symlink target validation | All | Cannot be guaranteed; documented in LIMITATIONS.md |
| Background reminders | All | Cannot be provided; on-demand only |

---

## 21. Testing Strategy

### Framework and execution

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s scripts -p "test_*.py" -v
```

Each test creates a `tempfile.TemporaryDirectory`, runs `init` to produce a
fresh `data.json`, then invokes `jt.py`'s `main()` function with `--data`
pointing into the temp directory. No network, no server, no live files.

Concurrency tests (CA-* group) spawn actual subprocesses using `subprocess.Popen`,
not threads, because `fcntl.flock` semantics are process-scoped.

### Data layer and storage (DL)

| ID | Test |
|---|---|
| DL-01 | `init` creates `data.json` with all required top-level keys and correct defaults |
| DL-02 | `init` with existing file fails (exit 1); shows file size and modification time |
| DL-03 | `init --confirm-overwrite` replaces existing file; previous data lost |
| DL-04 | `load` with corrupt JSON exits 1; message names line/col; recovery command shown |
| DL-05 | `load` with truncated JSON exits 1; original file preserved unchanged |
| DL-06 | `load` with valid JSON but missing `version` exits 1 |
| DL-06b | `load` with `"version": 2` (unsupported) exits 1 with upgrade message |
| DL-06c | `load` with `"version": -1` (negative) exits 1 |
| DL-06d | `load` with `"version": 0` exits 1 |
| DL-06e | `load` with `"version": true` (boolean) exits 1 — bool is not accepted even though `isinstance(True, int)` is `True` in Python |
| DL-06f | `load` with `"version": "1"` (string) exits 1 |
| DL-07 | `save` with simulated rename failure leaves original file intact; temp file cleaned up |
| DL-08 | Backup rotation: 3 consecutive mutations produce correct `.bak.1/.2/.3` |
| DL-09 | Backup rotation: 4th mutation drops `.bak.3`, shifts others |
| DL-10 | `backup --output` copies file; validate-data on output passes |
| DL-11 | `restore` without `--yes` exits 2 |
| DL-12 | `restore` with valid backup atomically replaces data.json |
| DL-13 | `restore` with corrupt backup exits 1; data.json not modified |
| DL-14 | `restore` with backup failing ref-integrity check exits 1 with specific message |
| DL-14b | `restore` with `"version": 2` in backup exits 1 with unsupported-version message |
| DL-14c | `restore` with `"version": true` in backup exits 1 (boolean rejected) |
| DL-14d | `restore` with `"version": -1` in backup exits 1 |
| DL-15 | Stale `.tmp` files older than 60s cleaned up with warning on next run |
| DL-16 | `validate-data` on clean file exits 0 with no errors |
| DL-16b | `validate-data` on file with `"version": 2` reports error (unsupported version) |
| DL-16c | `validate-data` on file with `"version": true` reports error (boolean rejected) |
| DL-17 | `validate-data` on file with duplicate IDs reports all duplicates |
| DL-18 | `validate-data` on file with broken applicationId reference (deletedApplication=false) reports **error** (not warning) |
| DL-19 | `validate-data` on file with invalid status enum reports error |
| DL-20 | `validate-data` on file with nextApplicationId less than max id reports error |

### Concurrent access (CA)

| ID | Test |
|---|---|
| CA-01 | Two subprocesses write simultaneously; both succeed; combined result has both records |
| CA-02 | Subprocess holds lock; second process times out after 10s with exit 1 and message |
| CA-03 | Subprocess crashes while holding lock; OS releases lock; next process succeeds |
| CA-04 | Reader subprocess reads during writer's rename; reader gets complete old or new file |
| CA-05 | Locking stubbed as unavailable; write exits 1 with unsupported-platform error |
| CA-06 | Rename fails during save; temp file cleaned up; original unchanged |

### Application CRUD (AP)

| ID | Test |
|---|---|
| AP-01 | `create-app` minimum flags creates valid record with correct defaults |
| AP-02 | `create-app` all flags round-trips via `get-app` |
| AP-03 | `create-app --create-kanban-card` creates linked kanban entry with correct title |
| AP-04 | `create-app --interview-time 10:00` without `--interview-date` exits 2 |
| AP-05 | Second `create-app` increments ID; IDs do not reset after deletion |
| AP-06 | `update-app` (PUT) resets omitted optional fields to `""` |
| AP-07 | `update-app` (PUT) omitting `--status` resets to `APPLIED` |
| AP-08 | `update-app` (PUT) omitting `--interview-date` clears the interview date |
| AP-09 | `patch-app` preserves `description` when flag not supplied |
| AP-10 | `patch-app` preserves `resume` when flag not supplied |
| AP-11 | `patch-app --notes ""` explicitly clears notes |
| AP-12 | `delete-app --yes` removes record and linked kanban entry |
| AP-13 | `delete-app --yes` sets `deletedApplication: true` on timeline events |
| AP-14 | `delete-app --yes` sets `deletedApplication: true` on notifications |
| AP-15 | `delete-app` without `--yes` exits 2 with message explaining consequence |
| AP-16 | `get-app` with non-existent ID exits 1 |
| AP-17 | After `delete-app`, the deleted ID is never reused by a subsequent `create-app` |
| AP-18 | `create-app --resume /path/with/../traversal` exits 2 |
| AP-19 | `create-app --resume /valid/path/resume.pdf` stores path; warns on stderr if file absent |
| AP-20 | `create-app --resume /valid/path/resume.exe` exits 2 (bad extension) |
| AP-21 | `create-app --status HIRED` creates record and `OFFER_ACCEPTED` timeline event |
| AP-22 | `patch-app --status HIRED` on OFFER record creates `OFFER_ACCEPTED` event |
| AP-23 | `patch-app --status HIRED` on already-HIRED record does not create duplicate event |

### Search and filter (SF)

| ID | Test |
|---|---|
| SF-01 | `list-apps --status HIRED` returns only HIRED records |
| SF-02 | `list-apps --status INTERVIEWING` returns only INTERVIEWING records |
| SF-03 | `list-apps --keyword acme` matches company (case-insensitive) |
| SF-04 | `list-apps --keyword engineer` matches jobTitle |
| SF-05 | `list-apps --keyword spring` matches description |
| SF-06 | `list-apps --keyword hint` matches notes |
| SF-07 | `list-apps --upcoming-interviews` UTC user at UTC 22:00: 2026-12-14 included |
| SF-08 | `list-apps --upcoming-interviews` EAT user at UTC 22:00: 2026-12-14 excluded |
| SF-09 | `list-apps --upcoming-interviews` EAT user at UTC 22:00: 2026-12-15 included |
| SF-10 | `list-apps --upcoming-interviews` past interview excluded |
| SF-11 | `list-apps --upcoming-interviews` with invalid timezone exits 1 (not silently UTC) |
| SF-12 | `list-apps --upcoming-interviews` app with no interviewDate excluded |
| SF-13 | `list-apps --page 1 --size 1` returns correct page slice |
| SF-14 | `list-apps --sort company,asc` returns records in ascending company order |

### Kanban (KB)

| ID | Test |
|---|---|
| KB-01 | `create-job --title` creates standalone card (`applicationId` null) |
| KB-02 | `create-job --application-id` links card to application |
| KB-03 | `create-job --application-id` when app already has card exits 1 |
| KB-04 | `move-job --status PHONE_SCREEN` with linked app sets app status to INTERVIEWING |
| KB-05 | `move-job --status HIRED` with linked app sets app status to HIRED (not OFFER) |
| KB-06 | `move-job --status REJECTED` with linked app sets app status to REJECTED |
| KB-07 | `move-job --status INTERVIEWING` does NOT create INTERVIEW_SCHEDULED event |
| KB-08 | `update-job` (PUT) omitting `--notes` resets notes to `""` and syncs to linked app |
| KB-09 | `patch-job --notes "new"` syncs notes to linked application |
| KB-10 | `patch-job` without `--notes` does NOT overwrite application notes |
| KB-11 | `patch-job --remove-image` resets imageUrl to `""` |
| KB-12 | `delete-job --yes` removes card; sets application `kanbanCardId` to null |
| KB-13 | `delete-job` without `--yes` exits 2 |
| KB-14 | `list-jobs --status HIRED` returns only HIRED cards |
| KB-15 | `list-jobs` INTERVIEWING card with scheduled interview shows `interviewScheduled: true` |
| KB-16 | `list-jobs` INTERVIEWING card without interview date shows `interviewScheduled: false` |

### Timeline (TL)

| ID | Test |
|---|---|
| TL-01 | `create-app` records `APPLICATION_SUBMITTED` event |
| TL-02 | `create-app --interview-date` records `INTERVIEW_SCHEDULED` event |
| TL-03 | `create-app --status OFFER` records `OFFER_RECEIVED` event |
| TL-04 | `create-app --status HIRED` records `OFFER_ACCEPTED` event |
| TL-05 | `create-app --status INTERVIEWING` does NOT record `INTERVIEW_SCHEDULED` |
| TL-06 | `patch-app --status INTERVIEWING` does NOT record `INTERVIEW_SCHEDULED` |
| TL-07 | `patch-app --interview-date 2026-12-22` records `INTERVIEW_SCHEDULED` |
| TL-08 | Repeating same date/time: second patch does NOT create duplicate event |
| TL-09 | Rescheduling to different date: new `INTERVIEW_SCHEDULED` event added; old preserved |
| TL-09b | Changing only the interview time (date unchanged): new `INTERVIEW_SCHEDULED` event created; old event preserved |
| TL-10 | `patch-app --interview-date ""` clears date; NO timeline event created |
| TL-11 | `patch-app --status OFFER` records `OFFER_RECEIVED`; calling again does NOT duplicate |
| TL-12 | `patch-app --status HIRED` records `OFFER_ACCEPTED` |
| TL-13 | `patch-app --status REJECTED` records `APPLICATION_REJECTED` |
| TL-14 | `patch-app --notes "x"` does NOT create any timeline event |
| TL-15 | `move-job --status HIRED` on linked card creates `OFFER_ACCEPTED` via app sync |
| TL-16 | `delete-app`: timeline events retained with `deletedApplication: true` |
| TL-17 | `timeline` shows deleted-application events with `[Application deleted]` label |
| TL-18 | `timeline --application-id <deleted-id>` returns events without error |
| TL-19 | `add-milestone --event-type INTERVIEW_COMPLETED` creates event with `source: "manual"` |
| TL-20 | `add-milestone --event-type INTERVIEW_SCHEDULED` exits 2 (prohibited; use patch-app --interview-date) |
| TL-21 | `add-milestone --event-type APPLICATION_SUBMITTED` exits 2 (prohibited; auto-only) |
| TL-22 | `add-milestone --event-type OFFER_ACCEPTED` exits 2 (prohibited; use `patch-app --status HIRED`) |
| TL-23 | `add-milestone --event-type OFFER_RECEIVED` exits 2 (prohibited; use `patch-app --status OFFER`) |
| TL-24 | `add-milestone` duplicate (same identity key) exits 1 with specific message |
| TL-25 | `export-timeline --format md` writes valid Markdown |
| TL-26 | `export-timeline --output /path/../traversal` exits 2 |
| TL-27 | `export-timeline` includes deleted-application events with label |

### Statistics (ST)

| ID | Test |
|---|---|
| ST-01 | `stats` counts all five statuses including HIRED for active applications only |
| ST-02 | `stats` weekly activity uses actual `createdAt` timestamps; correct day counts |
| ST-03 | `stats` with empty `data.json` returns all zeros |
| ST-04 | `stats` INTERVIEWING count includes sub-counts: scheduled vs not scheduled |
| ST-05 | After `delete-app`, `stats` total decreases by 1; deleted app no longer counted in any status |
| ST-06 | Deleted application's `createdAt` is not counted in weekly activity |

### Notifications (NT)

| ID | Test |
|---|---|
| NT-01 | `create-app` creates `NEW_JOB` notification |
| NT-02 | `check-reminders --within-hours 24` returns interview 23h away (with time) |
| NT-03 | `check-reminders --within-hours 24` excludes interview 25h away |
| NT-04 | `check-reminders --within-hours 24` excludes date-only interview 2 days away |
| NT-05 | `check-reminders` with no upcoming interviews returns empty list |
| NT-06 | `check-reminders` with invalid timezone exits 1 (not silently UTC) |
| NT-07 | `check-reminders` with date-only interview: included only with day-granular range |
| NT-08 | `delete-app`: notifications retained with `deletedApplication: true` |
| NT-09 | `list-notifications` shows deleted-app notifications with `[deleted]` label |
| NT-10 | `mark-notification-read --id 1` sets read=true and readAt timestamp |
| NT-11 | `mark-notification-read --id 999` exits 1 |

### Preferences (PR)

| ID | Test |
|---|---|
| PR-01 | `get-preferences` returns default `en` / `UTC` after `init` |
| PR-02 | `set-preferences --language es` persists; returned by `get-preferences` |
| PR-03 | `set-preferences --timezone Africa/Addis_Ababa` persists correctly |
| PR-04 | `set-preferences --timezone Invalid/Zone` exits 2; preference unchanged |
| PR-05 | `set-preferences` without any flag exits 2 |

### Timezone and reminders (TZ)

All TZ test cases from §14 table, plus:

| ID | Test |
|---|---|
| TZ-11 | `list-apps --upcoming-interviews` with invalid timezone exits 1 (not silently UTC) |
| TZ-12 | `check-reminders` correctly computes delta for Africa/Addis_Ababa using UTC arithmetic |
| TZ-13 | `check-reminders` date-only interview included with day-range check |
| TZ-14 | Nonexistent DST time `02:30` on spring-forward date detected via round-trip; exits 2 |
| TZ-15 | `stats` weekly activity correct for Africa/Addis_Ababa user at UTC midnight boundary |
| TZ-16 | Ambiguous DST time `01:30` on fall-back date: warning printed; first occurrence (fold=0) used; command succeeds; no `--fold` flag exists |
| TZ-17 | Reminder delta for 23h-away interview crossing DST fall-back computed correctly in UTC (not 22h or 24h) |
| TZ-18 | Round-trip validation: `01:30` on non-DST date passes (not ambiguous) |
| TZ-19 | Round-trip validation: `03:00` on spring-forward date passes (not in gap) |

### Input validation (IV)

| ID | Test |
|---|---|
| IV-01 | `--company ""` exits 2 |
| IV-02 | `--company` 151-char string exits 2 |
| IV-03 | `--app-link "ftp://example.com"` exits 2 |
| IV-04 | `--interview-date 2026-13-01` exits 2 |
| IV-05 | `--interview-time 25:00` exits 2 |
| IV-06 | `--interview-time 10:00` without `--interview-date` exits 2 |
| IV-07 | `--status PENDING` exits 2 for both app and kanban |
| IV-08 | `--data /path/../traversal` exits 2 |
| IV-09 | Invalid operation never partially modifies data.json |
| IV-10 | `--status HIRED` valid for both app and kanban |

### Security and paths (SEC)

| ID | Test |
|---|---|
| SEC-01 | `--resume /home/user/../etc/passwd` rejected (POSIX traversal detected by `PurePosixPath`) |
| SEC-02 | `--resume C:\Users\..\etc\passwd` rejected (Windows traversal detected by `PureWindowsPath` even on Linux) |
| SEC-03 | `--image-url //server/share/file.png` rejected (UNC path) |
| SEC-04 | `--resume C:\Users\alice\resume.pdf` accepted (valid Windows drive-letter path) |
| SEC-05 | `data.json` created with mode 0600 |
| SEC-06 | `data.json.lock` created with mode 0600 |
| SEC-07 | No subprocess, eval, exec, or pickle calls present in jt.py (static analysis) |

### Agensi compatibility (AG)

| ID | Test | Type |
|---|---|---|
| AG-01 | `jt.py --help` exits 0 when run from temp file | Local execution |
| AG-02 | `jt.py create-app ...` succeeds from temp file with `--data` pointing to persistent path | Local execution |
| AG-03 | Data file exists after script process exits | Local execution |
| AG-04 | Data persists to separate session in Agensi environment | **Agensi POC required** |
| AG-05 | Write in session 2 visible in session 3 in Agensi environment | **Agensi POC required** |
| AG-06 | `JT_DATA_FILE` env var accepted and used | Local execution |
| AG-07 | Script size ≤ 20,480 bytes | Build verification |
| AG-08 | No non-stdlib imports (import scan) | Static analysis |

---

## 22. Agensi Packaging and Compatibility Checklist

| Requirement | Design decision | Status |
|---|---|---|
| One ZIP package | `job-tracker-standalone/` zipped | Verify at build time |
| Valid SKILL.md frontmatter | `name`, `description`, `summary`, `version`, `tags`, `keywords`, `use_cases` | Phase 5 |
| Text files only | No images, PDFs, JARs, `.class`, `.so`, `.dll`, `.exe` | ✅ Enforced by design |
| Scripts self-contained | All constants inline; no sibling imports at runtime | ✅ Enforced by design |
| Each script ≤ 20 KB | Target: ≤ 18 KB; measured at build time | Verify at build time |
| No bundled venv / node_modules | stdlib: `argparse`, `json`, `datetime`, `zoneinfo`, `os`, `tempfile`, `fcntl`/`msvcrt`, `shutil`, `sys`, `pathlib`, `subprocess` (tests only) | ✅ |
| No executable binaries | Python scripts only | ✅ |
| No creator-operated server | Zero HTTP calls; no JWT; no login | ✅ |
| No separate sign-up / access code | No authentication model | ✅ |
| `Requires:` section lists Python 3.10+ | In SKILL.md | Phase 5 |
| ≤ 200 text files | Projected: 9 | ✅ |
| ≤ 6 million total characters | Projected: < 150 KB | ✅ |
| No `.git`, `__pycache__`, `.DS_Store` | Excluded on creation | Verify at build time |
| Works without Spring Boot | ✅ | ✅ |
| Works without MySQL | ✅ | ✅ |
| Works without JWT | ✅ | ✅ |
| Works without any API server | ✅ | ✅ |
| SKILL.md documents `check-reminders` as on-demand | Required in SKILL.md text | Phase 5 |
| SKILL.md documents file persistence assumption | Required in SKILL.md text | Phase 5 |
| SKILL.md does not describe reminders as automatic | Required | Phase 5 |

### Open assumptions requiring verification

1. **Filesystem persistence across Agensi sessions.** This is the primary product
   risk. See §19 for the proof-of-concept test that must pass before Phase 1.
2. **`JT_DATA_FILE` env var in Agensi.** Confirm the agent can pass environment
   variables or `--data` flags when running the script from a temp file.
3. **Python in `Requires:`.** Confirm whether Python 3.10+ must be listed under
   `Requires:` as a standard runtime dependency.
4. **Windows `tzdata`.** If buyers may be on Windows without `tzdata`, the
   `Requires:` section may need to list it as conditional.
5. **Script size enforcement.** The 20 KB note is a recommendation; confirm it
   is not a hard delivery limit.

---

## 23. Implementation Phases

**Phase 0 must be completed before Phase 1 begins. Phase 1 is blocked until
the Agensi persistence experiment (§19) produces a "persistence confirmed" result.**

### Phase 0 — Agensi persistence experiment

Deliverables:
- Write and run the disposable `poc_persist.py` script described in §19.
- Complete all three sessions in the actual Agensi environment.
- Document the result in §19: "persistence confirmed" or "blocked" (path-inconsistent counts as blocked) |
- Delete `poc_persist.py` and `poc_data.json` after the experiment.
- If blocked: halt and investigate alternative architectures before proceeding.

### Phase 1 — Core data layer and application CRUD

Deliverables:
- `scripts/jt.py`: argument parser, `--data` resolution, `load`/`save`/`rotate_backups`,
  file locking (`fcntl` + `msvcrt`, fail-closed on unsupported platform),
  `init` (with `--confirm-overwrite`), `backup`, `restore` (with full validation),
  `validate-data`,
  `create-app`, `get-app`, `list-apps` (no filters yet), `update-app`, `patch-app`,
  `delete-app` (with `deletedApplication` flag on timeline/notifications)
- `scripts/test_jt.py`: DL-01–20, CA-01–06, AP-01–23, IV-01–10, SEC-01–07

### Phase 2 — Search, filtering, Kanban, and status model

Deliverables:
- `list-apps` with all filters including timezone-aware `--upcoming-interviews`
  (fail-closed on invalid timezone)
- Full status model: APPLIED / INTERVIEWING / OFFER / HIRED / REJECTED on applications
- Kanban commands with corrected HIRED sync
- Kanban display distinguishing scheduled vs unscheduled interviews
- Tests: SF-01–14, KB-01–16

### Phase 3 — Timeline, stats, notifications, preferences

Deliverables:
- Timeline event rules per §7: INTERVIEWING status alone never creates INTERVIEW_SCHEDULED; OFFER/HIRED/REJECTED transitions create their lifecycle events; explicit interview scheduling or rescheduling (including time-only changes) creates INTERVIEW_SCHEDULED; unrelated field changes create no events
- Duplicate-prevention strategy (identity key check)
- `add-milestone` command
- `timeline`, `export-timeline`
- `stats` with HIRED count and scheduled/unscheduled split
- `check-reminders` (on-demand; fail-closed on invalid timezone)
- `list-notifications`, `mark-notification-read`
- `get-preferences`, `set-preferences` (fail-closed on invalid timezone)
- Tests: TL-01–23, ST-01–04, NT-01–11, PR-01–05, TZ-01–15

### Phase 4 — Validation hardening, security, full test pass

Deliverables:
- Complete input validation for all commands per §17
- Path traversal protection per §13
- Nonexistent-time DST error handling
- Tests: IV-01–10, SEC-01–07, CA-01–06
- Full test suite: all tests pass
- Size check: `jt.py` ≤ 20 KB
- Static analysis: no non-stdlib imports, no exec/eval/pickle

### Phase 5 — Documentation and Agensi packaging

Deliverables:
- `SKILL.md` with complete frontmatter; agent instructions including:
  - Session-start `check-reminders` guidance
  - Data path setup
  - Backup-before-bulk-operation guidance
  - Clear statement that reminders are on-demand only
  - Recovery workflow
  - Filesystem persistence assumption documented
- `LIMITATIONS.md` documenting all features in §20
- `references/data-model.md`
- `references/security-and-limits.md`
- `examples/sample-workflows.md`
- `examples/data-example.json`
- `schemas/data.schema.json`
- ZIP package creation; file-count and size verification
- Skill tested end-to-end in own agent session

---

## 24. Acceptance Criteria by Phase

### Phase 0 (Agensi experiment — must complete before Phase 1)

- [ ] `poc_persist.py` disposable script written and run in the actual Agensi environment
- [ ] Session 1 (init + write), Session 2 (read + modify), Session 3 (verify modification) all succeed
- [ ] Path resolves to the same absolute path across all three sessions; if not, repeat experiment with a shared persistent path before proceeding
- [ ] Result documented in §19: "persistence confirmed" or "blocked"
- [ ] `poc_persist.py` and `poc_data.json` deleted after experiment

### Phase 1

- [ ] `init` creates `data.json` with all required top-level keys
- [ ] `init` with existing file exits 1 (not silently overwritten)
- [ ] `init --confirm-overwrite` replaces file; previous data lost as expected
- [ ] `create-app` with all flags, then `get-app`, returns all fields unchanged
- [ ] `patch-app --notes "new"` does not modify `description` or `company`
- [ ] `update-app` without `--description` sets `description` to `""`
- [ ] `delete-app --yes` removes record and linked kanban; timeline/notifications get `deletedApplication: true`
- [ ] `delete-app` without `--yes` exits 2 with message explaining consequence
- [ ] After `delete-app`, the deleted ID is never assigned to a new application
- [ ] Corrupt `data.json` → exit 1 with recovery instructions; original preserved
- [ ] `restore` with invalid backup file → exit 1 with specific validation failure; original unchanged
- [ ] `validate-data` on clean file exits 0; on file with errors exits 1 with all problems listed
- [ ] Write with locking stubbed as unavailable → exit 1 (not silently skipped)
- [ ] DL-01–20, AP-01–23, IV-01–10, SEC-01–07, CA-01–06 all pass

### Phase 2

- [ ] `list-apps --status HIRED` returns only HIRED applications
- [ ] `list-apps --upcoming-interviews` UTC user at UTC 22:00 includes today's interview
- [ ] `list-apps --upcoming-interviews` EAT user at UTC 22:00 excludes 2026-12-14
- [ ] `list-apps --upcoming-interviews` with invalid configured timezone exits 1 (not silently UTC)
- [ ] `move-job --status HIRED` on linked app sets app status to `HIRED` (not `OFFER`)
- [ ] `move-job --status PHONE_SCREEN` sets linked app status to `INTERVIEWING`
- [ ] INTERVIEWING card with no interview date shows `interviewScheduled: false`
- [ ] INTERVIEWING card with interview date shows `interviewScheduled: true` and the date/time
- [ ] SF-01–14, KB-01–16 all pass

### Phase 3

- [ ] `create-app --status INTERVIEWING` without `--interview-date` → no INTERVIEW_SCHEDULED event
- [ ] `create-app --interview-date 2026-12-22` → INTERVIEW_SCHEDULED event created
- [ ] `patch-app --status INTERVIEWING` → no INTERVIEW_SCHEDULED event
- [ ] `patch-app --interview-date 2026-12-22` → INTERVIEW_SCHEDULED event created
- [ ] Repeating same date/time → no duplicate event
- [ ] Rescheduling to new date → new event added; old event preserved
- [ ] Changing only the interview time (date unchanged) → new event added; old event preserved
- [ ] `patch-app --status HIRED` → OFFER_ACCEPTED event; not duplicated on second call
- [ ] `delete-app`: timeline events retained, displayed with [Application deleted] label
- [ ] `stats` shows HIRED count and scheduled/unscheduled INTERVIEWING split
- [ ] `check-reminders` with invalid configured timezone exits 1 (not silently UTC)
- [ ] `check-reminders` excludes date-only interviews from exact-hour calculations
- [ ] `mark-notification-read` sets read=true and readAt
- [ ] `add-milestone --event-type INTERVIEW_SCHEDULED` exits 2 with message directing user to `patch-app --interview-date`
- [ ] `add-milestone --event-type INTERVIEW_COMPLETED` succeeds
- [ ] `add-milestone --event-type OFFER_ACCEPTED` exits 2 with message directing user to `patch-app --status HIRED`
- [ ] TL-01–27, ST-01–06, NT-01–11, PR-01–05, TZ-01–19 all pass

### Phase 4

- [ ] All 90+ tests pass
- [ ] `git diff --check` on `jt.py` exits 0
- [ ] `wc -c scripts/jt.py` ≤ 20,480 bytes
- [ ] `grep -n 'import ' scripts/jt.py` lists only stdlib modules
- [ ] `grep -n 'eval\|exec\|pickle\|subprocess' scripts/jt.py` returns nothing (excluding test file)
- [ ] IV-01–10, SEC-01–07 all pass

### Phase 5

- [ ] `SKILL.md` has valid YAML frontmatter with `name`, `description`, `version`
- [ ] `SKILL.md` instructs agent to run `check-reminders` at session start
- [ ] `SKILL.md` describes reminders as on-demand checks, not automatic notifications
- [ ] `SKILL.md` documents filesystem persistence requirement
- [ ] ZIP contains only text files; `file` command confirms no binary entries
- [ ] ZIP contains ≤ 200 files
- [ ] ZIP total characters ≤ 6,000,000
- [ ] Full workflow test in own agent: init → create-app → list-apps → move-job → schedule → stats → export-timeline all correct
- [ ] Agensi Phase 0 (§19) result documented and either confirmed or blocked

---

## 25. Final Release Verification Checklist

**Prerequisite:**
- [ ] Phase 0 (§19) completed and result is "persistence confirmed"

**Code quality:**
- [ ] All 90+ unit tests pass
- [ ] `git diff --check` exits 0
- [ ] No imports of non-stdlib modules
- [ ] No `subprocess` (except test file), `os.system`, `eval`, `exec`, `pickle` calls
- [ ] No hardcoded paths, secrets, or usernames

**Functional verification (own agent session):**
- [ ] `init` → `create-app` → `list-apps` → `get-app` → `patch-app` → `delete-app`
- [ ] `move-job --status HIRED` → app shows HIRED (not OFFER)
- [ ] `patch-app --status INTERVIEWING` → no INTERVIEW_SCHEDULED event
- [ ] `patch-app --interview-date 2026-12-22 --interview-time 10:00` → INTERVIEW_SCHEDULED event
- [ ] Repeat same date/time → no duplicate event
- [ ] `export-timeline --format md` output is readable Markdown including deleted-app label
- [ ] `stats` shows all 5 status counts accurately from actual createdAt timestamps
- [ ] `check-reminders` returns correct upcoming interview with explicit time calculation
- [ ] `validate-data` on clean file exits 0
- [ ] Corrupt `data.json` → exit 1 → `restore` → working
- [ ] `--upcoming-interviews` with `Africa/Addis_Ababa` timezone correct at UTC midnight boundary
- [ ] `mark-notification-read` persists correctly

**Package verification:**
- [ ] ZIP created from `job-tracker-standalone/` directory (not parent)
- [ ] `unzip -l package.zip` shows no `.git`, `__pycache__`, `.DS_Store`
- [ ] All listed files are text (confirmed by `file` command on each entry)
- [ ] `SKILL.md` is at the root of the ZIP or the single top-level folder
- [ ] File count ≤ 200
- [ ] Total characters ≤ 6,000,000

**Documentation:**
- [ ] `LIMITATIONS.md` documents all features in §20 including reminder limitations
- [ ] `SKILL.md` agent instructions cover: data path setup, session-start `check-reminders`,
     backup-before-bulk guidance, on-demand reminder description, recovery workflow,
     persistence assumption
- [ ] `sample-workflows.md` covers full lifecycle: Applied → Interviewing → Offer → Hired

**Existing skill and app — unchanged:**
- [ ] `job-tracker/` directory unchanged (`git diff job-tracker/` clean)
- [ ] Spring Boot source unchanged (`git diff src/` clean)
- [ ] No new commits made
