# Job Tracker Standalone Skill — Complete Architecture and Implementation Plan

**Status:** Planning only. No implementation files exist yet.
**Last updated:** 2026-12-20 (v5.4 — four targeted corrections: (1) 20 KB hard delivery limit for every packaged `.py` script confirmed and made consistent across §4, §22, AG-07, Phase 4, §25; Open assumption 5 resolved and removed; (2) AG-07 and AG-08 individually named in the §23 test-group assignment table as Phase 4; (3) Phase 5 acceptance criteria updated to check all seven required SKILL.md frontmatter fields; (4) Phase 0 retry behavior clarified — a blocked result remains blocked until a genuinely successful three-session experiment changes it to PERSISTENCE CONFIRMED. TZ-10 Phase 1 assignment preserved. All other v5.3 content unchanged.) §30-BLOCKING DST nonexistent-time validation moved to Phase 1 so create-app/update-app/patch-app cannot save invalid interview times; §1 validate-data concurrent-snapshot note; §2 --from path safety (.. check); §3/#10 os.path.samefile gap documented; §4 patch-app DST check ordering note; §11 --data-before-subcommand error message; §12 DL-10b hook added to test hooks list; §13 updatedAt link-bookkeeping note in create-job; §15 TL-28 moved to Phase 1; §20 export-timeline output mode 0600; §21 update-app --interview-date "" error message; §22 NT-01 moved to Phase 1; §27 mark-notification-read idempotency; §28 DP-14 scope clarified; §31 restore backup mechanism aligned with §12. Retains all v5.1 content: PHONE_SCREEN sync origin rule, linked-record creation status inheritance, mandatory absolute data path, reminder day-boundary table, DST gap check on full local date+time, timezone exit-code categories, backup-rotation partial-failure semantics, deleted-application history validation, AG-04/AG-05 owned by Phase 0 only.)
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

> **Persistence is unverified.** Whether Agensi preserves a local JSON file
> between separate skill executions has **not** been established. Nothing in this
> plan may be read as a guarantee of persistence in Agensi until the Phase 0
> proof of concept (§19) has been run and its result recorded. Phase 1 is blocked
> until then.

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
data.json                     ← buyer-owned file at an ABSOLUTE path supplied by the buyer
                                 (`--data` or `JT_DATA_FILE`); there is no default path (§8)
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
11. **Validated bytes are the written bytes.** `restore` reads its source once,
    validates exactly those bytes, and writes exactly those bytes (§8).
12. **One data path, never silently changed.** The data file location is an
    absolute path supplied explicitly by the buyer. `jt.py` has no default and
    never falls back to a relative path, the working directory, a temp directory,
    or another data file. Only `init` ever creates `data.json` (§8, "Data path
    contract").
13. **Linked records change together or not at all.** Any operation that touches
    both an application and its Kanban card does so inside one lock, one load, one
    backup rotation (where required), and one atomic write (§6, §11).

---

## 4. Directory and File Structure

### Package structure (what goes in the ZIP)

```
job-tracker-standalone/
├── SKILL.md                        ← Agensi frontmatter + complete agent instructions
├── LIMITATIONS.md                  ← Standalone-specific limitations
├── scripts/
│   ├── jt.py                       ← Main CLI (hard delivery limit: ≤ 20 KB / 20,480 bytes; development target: ≤ 18 KB; stdlib only)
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
<buyer-chosen-ABSOLUTE-directory>/      ← e.g. /home/alice/job-search (never relative)
└── job-tracker-data/
    ├── data.json               ← single data file (mode 0600)
    ├── data.json.lock          ← persistent companion lock file; created on first lock-taking command, never deleted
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
  Every packaged `.py` script has a **hard delivery limit of 20,480 bytes**;
  the 18 KB development target is the recommended working budget.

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
| `interviewTime` | string | `HH:mm` 24h or `""` — absence means no time, not midnight. **Invariant:** a non-empty `interviewTime` requires a non-empty `interviewDate` (enforced on every write and by `validate-data`/`restore`). Additionally, a non-empty `interviewTime` must not represent a nonexistent local time in the saved timezone (enforced on every write by the DST round-trip check; see §14). | no |
| `notes` | string | ≤ 20,000 | no |
| `status` | enum | `APPLIED\|INTERVIEWING\|OFFER\|HIRED\|REJECTED` | no (default `APPLIED`) |
| `kanbanCardId` | integer or null | — | auto |
| `createdAt` | ISO 8601 UTC string | — | auto (set at creation) |
| `updatedAt` | ISO 8601 UTC string | — | auto (updated whenever a field of this record is changed by `update-*`, `patch-*`, `move-job`, or synchronization; **not** changed by link bookkeeping — see `create-job --application-id`, §8) |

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

**Derived output fields.** `interviewScheduled`, `interviewDate`, and
`interviewTime` appear in `list-jobs` and `get-job` output only. They are derived
at output time from the linked application and are **never stored** in
`data.json`. See §16 for the exact values, including the unlinked-card case.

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
the linked application status is updated using this exact mapping (this is a
**Kanban-originated** change; the origin rule below governs what happens next):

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
Kanban status from an `INTERVIEWING` application status, which is exactly why
Kanban-originated changes must never be reverse-synchronized (see the origin rule
below).

**What cannot be reconstructed from the application status:**
- Whether the interview stage was a phone screen, technical screen, or on-site
- The Kanban card's specific sub-stage (PHONE_SCREEN vs INTERVIEWING)
- The Kanban card's `date` and `imageUrl` fields (these are Kanban-only fields)

This is by design. The application record is the source of truth for outcome-level
status. The Kanban card is the source of truth for pipeline-stage detail.

### Application → Kanban synchronization mapping

When an application status **actually changes** (via `patch-app` or `update-app`),
the linked Kanban card status is updated using this exact mapping (an
**application-originated** change):

| Application status | Kanban status set to |
|---|---|
| `APPLIED` | `APPLIED` |
| `INTERVIEWING` | `INTERVIEWING` |
| `OFFER` | `OFFER` |
| `HIRED` | `HIRED` |
| `REJECTED` | `REJECTED` |

### Synchronization origin rule (authoritative; resolves the PHONE_SCREEN conflict)

Every status change carries an **origin**: `kanban` (from `move-job`,
`update-job`, `patch-job`) or `application` (from `create-app`, `update-app`,
`patch-app`). Synchronization is **one-directional per operation**: it flows from
the origin record to the other record exactly once and never flows back.

| Origin | Origin record | Linked (other) record |
|---|---|---|
| `kanban` | Card status is set to **exactly the requested Kanban status** (e.g. `PHONE_SCREEN` stays `PHONE_SCREEN`) | Application status is set to `kanbanToApp[status]` (§6 table above). `PHONE_SCREEN` → `INTERVIEWING` |
| `application` | Application status is set to the requested value | Card status is set to `appToKanban[status]` **only if the application status actually changed** and the card's current status does not already map to the new application status (`kanbanToApp[card.status] != new app status`). A card already at a status consistent with the new application status is left unchanged — in particular a `PHONE_SCREEN` card is not rewritten to `INTERVIEWING` by an application-originated `INTERVIEWING` |

Rules:

1. **No reverse synchronization.** After a Kanban-originated change has updated the
   application, `jt.py` does **not** apply the Application → Kanban mapping back
   onto the card. (Without this rule the mapping `PHONE_SCREEN → INTERVIEWING →
   INTERVIEWING` would overwrite the card's `PHONE_SCREEN` with `INTERVIEWING`.)
   Implementation: a single `apply_status_change(data, origin, ...)` function; the
   origin is a required parameter and the opposite-direction branch is never
   entered for the same operation.
2. **Kanban-originated, resulting statuses.** `move-job --id N --status
   PHONE_SCREEN` on a linked card leaves the card at `PHONE_SCREEN` **and** sets the
   application to `INTERVIEWING`. If the application was already `INTERVIEWING`,
   its status is unchanged (no lifecycle event, no status-driven `updatedAt` bump).
3. **Application-originated.** `patch-app --status OFFER` on an application whose
   card is `PHONE_SCREEN` sets the card to `OFFER` (the application status changed
   and `kanbanToApp[PHONE_SCREEN]` = `INTERVIEWING` ≠ `OFFER`).
4. **Atomicity.** Both records are changed in the same operation: one lock
   acquisition, one load, both in-memory mutations, one backup rotation (for
   commands that require it, §8), and **one** atomic write (`os.replace`). If any
   step fails, neither record is changed on disk. No code path writes
   `data.json` twice for one command.
5. **Unlinked cards and applications.** Cards with `applicationId: null` and
   applications with `kanbanCardId: null` have nothing to synchronize; the status
   change applies only to the record addressed.
6. **Timeline events** are derived from the *application* status transition that
   results from the operation (§7), regardless of origin. A Kanban-only change that
   leaves the application status unchanged creates no event.
7. **Notes** synchronize Kanban → application only when `--notes` is explicitly
   supplied (§8) and are subject to the same one-directional, single-write rules.

### Linked-record creation: status inheritance (authoritative)

Creating a linked record **never** changes the status of an existing record, and
the **existing record is authoritative** whenever one exists.

| Creation command | Authoritative record | Status of the new record | Effect on existing records |
|---|---|---|---|
| `create-app --status S --create-kanban-card` | The application being created in the same operation (its `S`, default `APPLIED`) | New card status = `appToKanban[S]`. `INTERVIEWING` → card `INTERVIEWING` (never `PHONE_SCREEN`); `OFFER` → `OFFER`; `HIRED` → `HIRED`; `REJECTED` → `REJECTED` | None. No other application or card is read for modification |
| `create-job --application-id A` (no `--status`) | The existing application `A` | New card status = `appToKanban[A.status]` — for `OFFER` the card is `OFFER`; for `HIRED` the card is `HIRED` | Application `A`: only `kanbanCardId` is set. Its `status`, `notes`, interview fields, and `updatedAt` are untouched (setting `kanbanCardId` is link bookkeeping and does not update `A.updatedAt`); no timeline event and no notification is written |
| `create-job --application-id A --status K` | The existing application `A` | Allowed only if `kanbanToApp[K] == A.status` (so `K` is consistent with `A`); the card is created at exactly `K` (e.g. `PHONE_SCREEN` for an `INTERVIEWING` application). Otherwise **exit 2** and nothing is written | Same as above — application `A` is never modified by creation, in particular `K` never overwrites `A.status` |

Additional creation rules:

- Creating a card never triggers the Kanban → Application mapping and never
  triggers a status-driven timeline event (an application created at `HIRED`
  already records exactly one `OFFER_ACCEPTED` through the application-creation
  path in §7; linking a card to an existing `HIRED` application records none).
- `create-job --application-id A` copies no notes from the request into the
  application (`--notes` populates the card only) and does not alter
  `A.notes`.
- Both records of `create-app --create-kanban-card` are created in one atomic
  write; the card's `applicationId` and the application's `kanbanCardId` are set in
  that same write.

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
| `patch-app --interview-time <time>` (date already stored) | `INTERVIEW_SCHEDULED` | Only when time actually changes while a non-empty date is already stored. If no date is stored and no `--interview-date` is supplied, the command is rejected (exit 2); see the create/patch matrix in §8. |
| `patch-app --interview-date <date> --interview-time <time>` | `INTERVIEW_SCHEDULED` | One event for the combined new date+time, subject to duplicate check |
| `patch-app --status OFFER` | `OFFER_RECEIVED` | Only if status actually changes from a non-OFFER value |
| `patch-app --status HIRED` | `OFFER_ACCEPTED` | Only if status actually changes from a non-HIRED value |
| `patch-app --status REJECTED` | `APPLICATION_REJECTED` | Only if status actually changes from a non-REJECTED value |
| `update-app` (PUT) | Same as patch rules above | Applied after detecting what changed |
| `move-job`, `update-job` (status change), or `patch-job --status` | Lifecycle event derived from the resulting **application** status transition, same rules as `patch-app --status` | Only when the mapped application status actually changes (§6 origin rule). `PHONE_SCREEN` while the application is already `INTERVIEWING` → no event |
| `create-app --create-kanban-card` | Only the application-creation events above | Card creation adds no event |
| `create-job --application-id` | **No event** | Linking never records or repeats a lifecycle event (§6). No `NEW_JOB` notification is written — it was already written by `create-app`. |
| `add-milestone` | `INTERVIEW_COMPLETED` only | Manual; `source: "manual"` |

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
- Clearing `interviewDate` (setting it to `""`) → no event. Clearing the date
  also clears `interviewTime` (a time without a date is never stored).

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

**Strict identity-key consequence:** If the user later changes the interview back
to the exact original date/time (A → B → A), no third event is created because an
event with A's identity key already exists. V1 treats that as a duplicate even
though B intervened; it does not distinguish a repeated occurrence from a retry.
The original A event remains in the timeline. This limitation is intentional and
is also covered by TL-28 and documented in §20.

**Example — time-only change with a stored date:**
```
(app 1 already has interviewDate 2026-12-23, interviewTime 14:00)
patch-app --id 1 --interview-time 15:30
  → date taken from stored record; (2026-12-23, 15:30) is new → write event
```

**Example — clearing an interview date:**
```
patch-app --id 1 --interview-date ""
  → interviewDate and interviewTime both set to ""; no timeline event created
    (clearing is not scheduling)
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
eventType + eventDate + normalizedEventTime` → **exit 2** with a clear message
(a duplicate milestone is a rejected user action, not a runtime failure; see the
exit-code convention in §8).

```
jt.py add-milestone --application-id <int> \
  --event-type INTERVIEW_COMPLETED \
  [--event-date YYYY-MM-DD] [--event-time HH:mm] [--description <str>] [--json]
```

---

## 8. CLI Command Specifications

### Global flags

```
jt.py <subcommand> [--data <path>] [--json] [subcommand flags]
```

| Flag | Description | Default |
|---|---|---|
| `--data <path>` | Absolute path to `data.json` (leading `~` allowed; see the data path contract below). Also readable from the `JT_DATA_FILE` env var. | **None — required.** Exit 2 if neither is supplied |
| `--json` | Print machine-readable JSON to stdout; errors go to stderr as JSON | off |

**Placement rule:** `--data` and `--json` are accepted **after the subcommand** in
V1, as shown in every command synopsis and example. They are not accepted before
the subcommand. Each subparser must register these two options through one shared
`add_common_options(subparser)` helper; `JT_DATA_FILE` is resolved only after
argument parsing. `--data` may be omitted only when `JT_DATA_FILE` is set. This
keeps one unambiguous argparse layout and avoids inconsistent global-option parsing.

If a user or agent supplies `--data` **before** the subcommand (e.g.
`jt.py --data /path/data.json create-app ...`), argparse will report it as an
unrecognized argument. The error message in that case is:

```
Error: '--data' must appear after the subcommand.
       Usage: jt.py <subcommand> --data <absolute-path> [other flags]
       Run 'jt.py --help' for a list of subcommands.
```

This is surfaced as exit 2 to distinguish it from a missing path (also exit 2).

Precedence: `--data` flag > `JT_DATA_FILE` > error (exit 2: no data path
configured). There is **no default path** and no relative-path default.

#### Data path contract (authoritative)

The data file lives at one stable, buyer-owned **absolute** path. The path is
never derived from the working directory, which can differ between Agensi
sessions and between temporary-file executions of `jt.py`.

**Selection and configuration.**
- The buyer chooses the location once, at first-time setup (§9). SKILL.md tells the
  agent to propose an absolute path inside the buyer's home (for example
  `/home/alice/job-search/job-tracker-data/data.json`, or
  `C:\Users\alice\job-search\job-tracker-data\data.json` on Windows) and to
  have the buyer confirm it.
- The chosen path is carried between sessions **only as an explicit, identical
  string** that the agent passes on every command: either `--data <path>` or the
  buyer's `JT_DATA_FILE` environment variable. `jt.py` itself stores no pointer to
  the data file and keeps no state outside it. How the buyer's agent retains the
  string between genuinely separate Agensi sessions (environment variable versus
  buyer-supplied agent instructions) is an open assumption (§22, item 2) that the
  Phase 0 experiment must exercise with the real string (§19).
- If an agent starts a session and does not know the path, it **asks the buyer**.
  It must not guess a location, run `init` to "make it work", or pick a different
  file.

**Why it stays identical across sessions.** The value is absolute, so it does not
depend on the current working directory, the temporary location of `jt.py`, or the
agent's shell. Tests DP-12 and AG-02 show identical results from different working
directories. Persistence of the *file at that path* across Agensi sessions is a
separate question that is **unverified** until Phase 0 is run (§19).

**`~` expansion.**
- A leading `~` or `~/` (and `~\` on Windows) in `--data` or `JT_DATA_FILE` is
  expanded with `os.path.expanduser` **before** any other check.
- `~user` forms, `$VAR`/`%VAR%` references, and any value that is still not
  absolute after expansion (e.g. `HOME` cannot be resolved) are rejected: **exit 2**.
- The fully resolved absolute path is echoed by `init` and appears as `dataPath` in
  `--json` output of `init`, `validate-data`, and `get-preferences`, so the agent
  and buyer can confirm which file is in use. The agent should still pass an
  already-expanded absolute path (a shell may expand `~` before `jt.py` runs; the
  resulting string must then be absolute).

**Rejected path forms (exit 2, nothing read or written).** Relative paths
(`data.json`, `./x/data.json`), paths containing `..` components (checked via
`PurePosixPath` and `PureWindowsPath` per §13 Layer 1), `~user`, empty string,
and unsupported UNC forms.

**Missing parent directories.**
- `init` creates missing parent directories (mode `0700`) and then `data.json`
  (mode `0600`). If a parent cannot be created (permission denied, a component is
  a regular file, read-only or unmounted volume) → exit 1 naming the absolute path;
  no file is created anywhere else.
- Every other command **never creates directories or `data.json`**. If the parent
  directory is missing → exit 1 naming the path.

**Unavailable path.** If the configured path cannot be used (parent missing, file
missing, permission denied, path is a directory, volume not mounted) the command
exits **1** with a message that names the exact absolute path and says that no other
data file was used. For a missing `data.json` the message includes the `init` and
`restore` instructions **and** a warning to run `init` only if this really is a new
setup: if the buyer previously used a different path, the agent must locate that
path instead of creating a second, empty data file.

**No silent substitution.** `jt.py` never switches to a different path: not to a
relative path, not to the working directory, not to a temp directory, not to the
default of an older version, not to another `data.json`-looking file it happens to
find. Backups and the lock file are always placed next to the configured
`data.json` (same directory).

### Exit codes

This is the single authoritative exit-code convention. Every other section,
example, and test refers back to it.

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Runtime/operational failure: data file missing, corrupt, or failing integrity validation (`load`, `restore` source, `validate-data`), record not found, lock timeout, locking unsupported, backup failure, **configured data path unavailable (parent directory missing, permission denied, path is a directory)**, **saved/configured timezone cannot be loaded** (database unavailable or unusable saved value; see §14) |
| 2 | Invalid arguments, validation errors, or rejected user actions: missing required arg, invalid enum, bad date, time without an effective date, `--yes` missing, prohibited milestone type, **duplicate milestone**, unsafe path, **no data path configured / relative or otherwise malformed data path**, an *invalid timezone identifier supplied on the command line* (`set-preferences --timezone`), a `create-job --application-id` whose explicit `--status` is inconsistent with the application, **`--data` supplied before the subcommand** |

### Command summary table

| Command | Reads | Mutates `data.json` | Requires lock | Requires backup | Requires `--yes` |
|---|---|---|---|---|---|
| `init` | yes (checks current file) | yes | yes | only with `--confirm-overwrite` when a file exists | no (use `--confirm-overwrite` to replace existing) |
| `backup` | yes (one validated byte snapshot) | no (writes separate output file) | yes | no | no |
| `restore` | restore source (once, as bytes) | yes | yes | yes (raw copy of current data.json using the §12 rotation mechanism, if it exists) | yes |
| `validate-data` | yes | no | no | no | no |
| `create-app` | yes | yes | yes | no | no |
| `get-app` | yes | no | no | no | no |
| `list-apps` | yes | no | no | no | no |
| `update-app` | yes | yes | yes | yes | no |
| `patch-app` | yes | yes | yes | yes | no |
| `delete-app` | yes | yes | yes | yes | yes |
| `create-job` | yes | yes | yes | only with `--application-id` (modifies an existing application's `kanbanCardId`) | no |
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
| `export-timeline` | yes | no (writes separate output file, mode 0600) | no | no | no |
| `check-reminders` | yes | no | no | no | no |
| `list-notifications` | yes | no | no | no | no |
| `mark-notification-read` | yes | yes | yes | no | no |

### Setup commands

**`init`**
```
jt.py init [--data <path>] [--confirm-overwrite]
```
- Creates missing parent directories with mode `0700` before opening the lock file.
- Acquires the same persistent `data.json.lock` exclusive lock used by every other
  mutating command **before checking whether `data.json` exists**. The lock is held
  through the existence check and the complete create/overwrite operation.
- If `data.json` exists and `--confirm-overwrite` is absent: exits 1 with a message
  explaining that the file exists and showing its size and last-modified time; no
  data or backup file is changed.
- If `data.json` exists and `--confirm-overwrite` is present: while still holding
  the lock, re-checks the file and performs the §12 automatic backup rotation before
  replacing it. A backup failure aborts the overwrite and leaves `data.json`
  unchanged. The overwrite itself uses the §12 atomic-write sequence.
- If `data.json` does not exist: creates it under the lock without a backup.
- Creates `data.json` with mode `0600` (owner read/write only).
- Writes a minimal valid schema: `version`, empty arrays, default preferences,
  zeroed `_meta`.
- `--confirm-overwrite` is an explicit destructive confirmation; it does not bypass
  locking or backup rotation. The flag replaces the former `--force` flag.

**`backup`**
```
jt.py backup --output <path> [--data <path>]
```
- Acquires the same exclusive `data.json.lock` used by writers before reading
  `data.json`; this serializes the snapshot with mutations and automatic backup
  rotation. Lock timeout or unsupported locking → exit 1.
- Reads `data.json` exactly once as raw bytes, validates those exact bytes with
  `validate_bytes(raw)`, and writes those same bytes to `--output` using a temporary
  file in the output directory followed by flush, fsync, close, and `os.replace`.
  It must not validate one read and then call a separate second read for copying.
  The bytes written to output are exactly the bytes read from the source.
- The output is a content-identical backup. The output file is created with mode
  `0600`. Its parent directory must already exist and be writable; the command
  does not create output directories.
- **`--output` path safety:** `--output` must pass the absolute-path rules (leading
  `~` expanded; must be absolute after expansion; `..` components rejected via
  `PurePosixPath` and `PureWindowsPath` per §13 Layer 1; UNC paths rejected).
  Unlike `--data`, its parent directory must already exist. The output must not
  identify `data.json`, `data.json.lock`, or `data.json.bak.1`/`.bak.2`/`.bak.3`;
  compare normalized absolute paths and use `os.path.samefile` as a secondary check
  only when the output file already exists (since `os.path.samefile` raises
  `FileNotFoundError` when either argument does not exist, the normalized absolute-path
  string comparison is the primary check and handles the case of a not-yet-existing
  output). Invalid output paths exit 2. Missing/unwritable output parent or
  output-write failure exits 1.
- Exit 1 for read, validation, lock, or output-write failures. The lock is released
  in `finally` on every path.

**`restore`**
```
jt.py restore --from <path> [--data <path>] --yes
```
Requires `--yes` (exit 2 without it; checked before any file is read).

**`--from` path safety:** The `--from` source path must pass the `..`-traversal
check (via `PurePosixPath` and `PureWindowsPath` per §13 Layer 1) and the UNC
rejection. A leading `~` is expanded. The path is not required to be absolute
(the source file is read-only), but `..` components are rejected (exit 2) to
prevent path-traversal reads. An unreadable or missing source → exit 1.

**Sequence — the bytes written are exactly the bytes validated (no TOCTOU):**

1. **Read once.** Read the restore source (`--from`) a single time as raw bytes
   (`raw = open(src, "rb").read()`) and hold `raw` in memory. The source path is
   never opened again for the remainder of the command. Unreadable or missing
   source → exit 1; `data.json` and the lock file are untouched.
2. **Validate those exact bytes.** Run the shared `validate_bytes(raw)` function
   (the same function `validate-data` uses) on the in-memory bytes: UTF-8 decode,
   JSON structure, schema version, and application data — all 12 checks listed
   below. If any check reports an error → exit 1 with a specific message;
   `data.json` is not touched.
3. **Acquire the lock.** Acquire the exclusive lock on `data.json.lock` (timeout
   → exit 1; see §11).
4. **Back up current data (inside the lock).** Run the §12 backup rotation
   (`.bak.1/.2/.3`; partial-rotation semantics in §12). The backup of `data.json`
   to `.bak.1` uses the same §12 mechanism as regular mutations: read the current
   `data.json` once as raw bytes, write those bytes to a named temp file
   (`.data.json.bak.1.<pid>.<random>.tmp`), flush, fsync best-effort, close, then
   `os.replace(temp, data.json.bak.1)`. The current file is **not** parsed or
   validated: restore is a recovery tool and must work when the current file is
   corrupt. If `data.json` does not exist, the backup step is skipped. If backup
   creation fails → release the lock, exit 1; `data.json` is not modified.
5. **Atomic write of the validated bytes.** Write `raw` to `data.json` atomically
   (temp file in the same directory → write bytes → flush → fsync → close →
   `os.replace`). `raw` is written as-is: it is **not** re-serialized with
   `json.dumps`, and the source file is **not** re-read.
6. **Release the lock** (in a `finally` block, so it is released on every path).
7. **Failure handling.** If step 5 fails (e.g. `os.replace` blocked on Windows),
   the temp file is deleted, the lock is released, and the command exits 1.
   `data.json` is then either the complete previous file or the complete restored
   file — never partially written or invalid. The `.bak.1` created in step 4
   holds the pre-restore state for recovery.

Because the source is fully read into memory in step 1, `--from data.json.bak.1`
is safe even though the rotation in step 4 overwrites `.bak.1`.

**Validation checks (applied in step 2 to the in-memory bytes):**
1. Bytes decode as UTF-8 and parse via `json.loads`.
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
7. **Application references (deleted-application history is valid).**
   - `kanban[].applicationId` (when not null) must point to an existing
     application. Kanban cards have no `deletedApplication` flag: `delete-app`
     removes the card, so a card pointing at a missing application is an **error**.
   - `timeline[].applicationId` and `notifications[].applicationId` must either
     point to an existing application, or — when the application no longer exists —
     carry `deletedApplication: true`. Such historical entries for deleted
     applications are **valid** (not an error and not a warning). A missing
     application with `deletedApplication: false` is an **error**.
   - A referenced `applicationId` that no longer exists must be strictly less than
     `_meta.nextApplicationId` (a deleted application's id was once issued); an id
     that was never issued is an **error** even with `deletedApplication: true`.
   - `deletedApplication: true` on an entry whose application **still exists** is a
     **warning** (inconsistent flag; not an error, so `restore` accepts it).
8. All `kanbanCardId` references in `applications` point to an existing kanban card.
9. `_meta.nextApplicationId` is strictly greater than the maximum `id` in
   `applications`. Same check for the other three counters.
10. `createdAt`, `updatedAt`, `occurredAt` are parseable ISO 8601 strings.
11. `interviewDate` and `eventDate` are parseable `YYYY-MM-DD` or empty string.
    A non-empty `interviewTime` requires a non-empty `interviewDate` (error).
12. `interviewTime` and `eventTime` are `HH:mm` format or null/empty.

If any validation step fails, exit 1 with a specific message identifying the
failing check and the offending field or record. The current `data.json` is not
modified.

**`validate-data`**
```
jt.py validate-data [--data <path>] [--json]
```
Reads `data.json` once as bytes and runs the **identical** `validate_bytes()`
12-check validation used by `restore` step 2, without modifying the file.
Reports all problems found, not just the first.

Because `validate-data` does not acquire the data lock, it reads one consistent
snapshot — either the complete old file or the complete new file — due to the
atomic rename semantics of all writers. Its result reflects the state of the file
at the moment of the single read; a concurrent write that completes after the read
will not be reflected. This is the expected behavior for a diagnostic command and
does not require a lock.

**Errors** (structural problems that would prevent correct operation or that
`restore` would reject): duplicate IDs, broken application references (check 7:
an orphaned Kanban card, or a timeline/notification entry for a missing application
with `deletedApplication` false or an id that was never issued), invalid enum
values, invalid or unparseable timestamps, `_meta` counters below their required
minimum, missing required top-level keys, missing required fields in records, an
`interviewTime` stored without an `interviewDate`. A file with any error cannot be
safely restored to or operated on.

**Warnings** (non-blocking conditions that do not prevent operation): past
interview dates, `interviewDate` set without `interviewTime`, and
`deletedApplication: true` on a timeline or notification entry whose application
still exists (inconsistent flag; indicates a partially-deleted state).
Historical timeline and notification entries for genuinely deleted applications
(`deletedApplication: true`, application absent, id previously issued) are **not**
warnings or errors; human output may show them as a single informational count
line and they never affect `valid` or the exit code.

`validate-data` and `restore` must agree: a file that `validate-data` reports as
error-free must pass `restore` validation. A file that `restore` would reject must
be reported as an error (not a warning) by `validate-data`. There is one
authoritative set of 12 checks implemented by one `validate_bytes()` function;
both commands call it.

Output (human-readable):
```
Validating data.json...
  ✅ JSON parseable
  ✅ Schema version: 1 (supported)
  ✅ All required top-level keys present
  ❌ applications[1].status: invalid value 'PENDING' (allowed: APPLIED, INTERVIEWING, OFFER, HIRED, REJECTED)
  ⚠  applications[0].interviewDate = '2026-12-01' is in the past
  ✅ No duplicate IDs
  ✅ All _meta counters > max(id) in each array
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
- `--interview-time` without `--interview-date` causes exit 2 (see the interview-time
  matrix below; a new record has no stored date, so a time without a date is
  meaningless).
- **DST nonexistent-time check.** When `--interview-time` is supplied together with
  `--interview-date`, the combined local date+time is validated against the saved
  timezone using the full round-trip check (§14). A nonexistent local time exits 2
  before any write occurs. This requires the saved timezone to be loadable; an
  unusable saved timezone → exit 1 (see §14 "Timezone error categories").
- Attachment paths are stored; files are never read (see §13).
- `--create-kanban-card` creates a linked Kanban card with auto-generated title
  (`<jobTitle> - <company>`, truncated to 200 chars). The application being created
  is authoritative: the card's status is `appToKanban[status]` (§6 "Linked-record
  creation"). `--status OFFER` → card `OFFER`; `--status HIRED` → card `HIRED`;
  `--status INTERVIEWING` → card `INTERVIEWING`. Application and card are created in
  one atomic write; no existing record is modified.
- Timeline events created per §7 trigger table.
- Writes `NEW_JOB` notification.
- Acquires lock, reads current data, writes atomically.

**Interview-time validation matrix (authoritative; applies to `create-app`,
`update-app`, and `patch-app`)**

A non-empty interview time requires an *effective* interview date: the date that
will be stored after the command completes. The DST nonexistent-time check then
verifies the resulting local date+time is valid in the saved timezone.

| Operation | Stored interview date | New `--interview-date` supplied | `--interview-time` supplied | Result |
|---|---|---|---|---|
| `create-app` | N/A (new record) | No | Yes | **Reject (exit 2)** |
| `create-app` | N/A | Yes | Yes | Allow; then run DST nonexistent-time check on the date+time pair |
| `update-app` (PUT) | ignored (PUT resets omitted fields) | No | Yes | **Reject (exit 2)** |
| `update-app` (PUT) | ignored | Yes | Yes | Allow; then run DST nonexistent-time check |
| `patch-app` | Yes (non-empty) | No | Yes | **Allow** (time-only update; stored date retained); run DST nonexistent-time check using the stored date + supplied time |
| `patch-app` | No (empty) | No | Yes | **Reject (exit 2)** |
| `patch-app` | No (empty) | Yes | Yes | Allow; then run DST nonexistent-time check |
| `patch-app` | any | `""` (clear) | Yes (non-empty) | **Reject (exit 2)** — cannot set a time while clearing the date |
| `patch-app` | any | `""` (clear) | No | Allow; clears both date and time |

**DST check ordering for `patch-app` (state-dependent):**
1. Load the record inside the lock.
2. Determine the effective interview date: supplied `--interview-date` if provided,
   else the stored `interviewDate`.
3. If `--interview-time` is supplied: verify the effective date is non-empty (exit 2
   if not). Then run the DST nonexistent-time round-trip check (§14) using the
   effective date + supplied time + saved timezone (exit 2 on nonexistent time; exit
   1 on unusable saved timezone). The date check runs first so the error message is
   accurate ("no interview date" vs. "time does not exist in that timezone").
4. Apply all mutations; write atomically.

`create-app` and `update-app` can run the DST check from their arguments alone,
before acquiring the lock. `patch-app` runs it inside the lock after loading the
record. All rejections are exit 2 (rejected user action); only an unusable saved
timezone is exit 1.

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
Exit 1 if not found. If the file at `resume` or `coverLetter` is a local path and
does not exist on disk, a warning is printed to stderr (does not affect exit
code). See §13.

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
- Omitting `--interview-date` clears the interview date and time. Supplying
  `--interview-time` without `--interview-date` exits 2 (matrix above). To
  clear the interview date in a PUT update, omit `--interview-date` entirely;
  passing `--interview-date ""` to `update-app` exits 2 (empty string is not a
  valid date for PUT, which resets omitted fields to their defaults rather than
  accepting explicit empty strings).
- When `--interview-date` and `--interview-time` are both supplied, the DST
  nonexistent-time check runs before any write (§14).
- Timeline events created per §7 (by comparing previous state to new state).
- A status change is **application-originated**: the linked card is synchronized
  per §6 in the same atomic write.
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
- `--interview-time` alone is allowed **if the application already has a stored
  non-empty `interviewDate`**; otherwise exit 2 (matrix above).
- `--interview-date ""` clears both `interviewDate` and `interviewTime`.
- Timeline events created per §7 (by comparing previous state to new state).
- A status change is **application-originated** (§6): the linked card is updated
  in the same atomic write, only if the status actually changed.
- A non-empty `--interview-time` triggers the DST nonexistent-time check (§14)
  with the effective date and saved timezone; check ordering per the DST check
  ordering for `patch-app` above. An unusable saved timezone → exit 1.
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
- **Status inheritance (§6).** With `--application-id A` the existing application
  is authoritative. Without `--status`, the new card's status is
  `appToKanban[A.status]` (application `OFFER` → card `OFFER`; application `HIRED`
  → card `HIRED`; application `INTERVIEWING` → card `INTERVIEWING`). An explicit
  `--status K` is accepted only if `kanbanToApp[K] == A.status` (e.g. `PHONE_SCREEN`
  for an `INTERVIEWING` application); otherwise **exit 2**, nothing written, message
  names the application's status and the allowed card statuses.
- **Creation never modifies the existing application** except to set its
  `kanbanCardId`. Specifically: `status`, `notes`, interview fields, and `updatedAt`
  stay byte-identical. Setting `kanbanCardId` is link bookkeeping and does not update
  `A.updatedAt` (see §5 schema note). No timeline event and no notification is
  written (`NEW_JOB` was already written when the application was created).
- Because it writes to an existing application record, `create-job
  --application-id` runs backup rotation (§12); standalone `create-job` does not.
  The card and the application's `kanbanCardId` are set in one atomic write.
- Writes `NEW_JOB` notification for standalone cards only.
- `--status` for a standalone card defaults to `APPLIED`.
- `--date` defaults to today's UTC date if omitted.

**`get-job`**
```
jt.py get-job --id <int> [--json]
```
Exit 1 if not found. Output includes the derived `interviewScheduled`,
`interviewDate`, `interviewTime` fields exactly as defined in §16 (including the
unlinked-card case).

**`list-jobs`**
```
jt.py list-jobs [--status <KanbanStatus>] [--json]
```
Returns all Kanban cards, optionally filtered by exact status.
Each card in the output includes the derived `interviewScheduled`,
`interviewDate`, and `interviewTime` fields. They come from the linked
application; for a card with no linked application they have the fixed values
`false` / `null` / `null`. See §16 for the exact rules and display format.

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
- Status change is **Kanban-originated**: the card keeps exactly the supplied
  status and the application is synchronized once, with no reverse sync (§6 origin
  rule); timeline via §7 rules. Both records are written in one atomic write.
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
- Status change is **Kanban-originated** (§6 origin rule): card keeps the supplied
  status; application mapped once; no reverse sync; one atomic write.
- Automatic backup rotation before write.

**`move-job`**
```
jt.py move-job --id <int> --status <KanbanStatus> [--json]
```
Equivalent to `patch-job --status` for the status field only. Kanban-originated:
the card is set to exactly the requested status and the linked application is
synchronized per the §6 mapping and origin rule. Example: `move-job --id 1 --status
PHONE_SCREEN` → card `PHONE_SCREEN`, application `INTERVIEWING`; the card is
not rewritten afterwards. Both records change in one locked atomic write.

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
  eventDate + normalizedEventTime) causes **exit 2** with a clear message
  (rejected user action; §8 exit-code convention).
- `--event-date` defaults to today's UTC date if omitted.
- Exit 1 if `--application-id` does not exist.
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
- `--timezone` is **command-line input** and follows the §14 error categories:
  - Invalid identifier (unknown name, malformed key, > 64 chars, empty) while the
    timezone database is working → **exit 2**; value not stored.
  - Timezone database unavailable (not even `UTC`/`Etc/UTC` loads via `zoneinfo`,
    or `zoneinfo` missing) so the value cannot be verified → **exit 1**; value not
    stored; message explains the database problem (Windows: `pip install tzdata`).
  - `UTC` is always accepted without consulting `zoneinfo`.
  - Never silently store an unverified or invalid timezone string.
- `set-preferences` only loads a timezone for the value being set. If the
  **saved** timezone is unusable, `--language` and `--timezone UTC` still succeed
  (this is the documented recovery path).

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
- **`--output` path rules:** `--output` must be an absolute path (a leading `~`
  may be expanded); relative paths, `..` components (checked via `PurePosixPath`
  and `PureWindowsPath` per §13 Layer 1), and UNC paths are rejected with exit 2.
  Its parent directory must already exist and be writable; the command does not
  create it. The output extension must match the selected format (`.md` for `md`,
  `.txt` for `txt`, case-insensitive). The output must not identify `data.json`,
  its lock file, or an automatic backup (compare normalized absolute paths and use
  `os.path.samefile` as a secondary check only when the output file already exists;
  the normalized absolute-path string comparison is the primary check and covers
  the case of a not-yet-existing output). Invalid output form/extension exits 2;
  missing/unwritable output parent or write failure exits 1.
- The export is written atomically to the requested output path using a temporary
  file followed by flush, fsync, close, and `os.replace`. The output file is
  created with mode `0600` (owner read/write only), consistent with other output
  files produced by this skill. The source `data.json` is read once; no data-file
  lock is required because data writers use atomic replacement and readers therefore
  see a complete old or new snapshot.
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
  appear in `check-reminders` hour-based output unless `interviewDate` itself falls
  within `within_hours // 24` calendar days of today in the user's timezone (the
  range is day-granular for date-only interviews). The exact boundaries are
  tabulated in §14 ("Date-only reminder boundaries"); past dates are never included.
- An unusable saved timezone → exit 1; never a silent UTC fallback (§14).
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
notification. Exit 1 if notification not found. If the notification is already
marked read, the command is idempotent: exit 0 without modifying `readAt`.

---

## 9. Agent Interaction Workflows

### First-time setup

```
Agent: "Let me initialize your job tracker. I suggest this absolute location:
        /home/alice/job-search/job-tracker-data/data.json — OK, or do you prefer another?"
User: "That's fine."
Agent runs: jt.py init --data /home/alice/job-search/job-tracker-data/data.json
Agent: "Done. Data file created at /home/alice/job-search/job-tracker-data/data.json
        (permissions: 0600). I will pass exactly this path to every job tracking
        command. In a later session, if I do not know the path, I will ask you —
        I will not create a new file."
```

The path is always absolute and always passed explicitly (`--data` or
`JT_DATA_FILE`); see the data path contract in §8.

### Session start (recommended pattern — documented in SKILL.md)

At the start of every session involving job tracking, the agent runs:
```
Agent runs: jt.py check-reminders --data /home/alice/job-search/job-tracker-data/data.json --json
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
#   Kanban-originated: the card STAYS at PHONE_SCREEN (no reverse sync).
#   Both records written in one atomic write. NO timeline event (no interview date).

# 3. Phone screen date provided
jt.py patch-app --id 1 --interview-date 2026-12-18 --interview-time 10:00 --json
# → DST check: 2026-12-18 10:00 in the saved timezone is validated before write.
#   Timeline: INTERVIEW_SCHEDULED for 2026-12-18 10:00.

# 4. Repeat same date — idempotent, no duplicate
jt.py patch-app --id 1 --interview-date 2026-12-18 --interview-time 10:00 --json
# → Duplicate check: event exists for 2026-12-18 / 10:00. No new event.

# 5. Reschedule to new date
jt.py patch-app --id 1 --interview-date 2026-12-20 --interview-time 14:00 --json
# → New event: INTERVIEW_SCHEDULED for 2026-12-20 14:00.
#   Old event for 2026-12-18 remains as history.

# 5b. Time-only change (stored date 2026-12-20 is retained)
jt.py patch-app --id 1 --interview-time 15:30 --json
# → Allowed: application already has an interview date.
#   DST check: 2026-12-20 15:30 validated in the saved timezone.
#   New event: INTERVIEW_SCHEDULED for 2026-12-20 15:30.

# 6. Offer received
jt.py patch-app --id 1 --status OFFER --json
# → App: INTERVIEWING → OFFER (application-originated). Kanban PHONE_SCREEN → OFFER
#   in the same atomic write. Timeline: OFFER_RECEIVED.

# 7. Offer accepted
jt.py patch-app --id 1 --status HIRED --json
# → App: OFFER → HIRED. Kanban synced to HIRED.
#   Timeline: OFFER_ACCEPTED.
```

### Before bulk operations

```
Agent: "I'm about to update several records. Creating a backup first."
Agent runs: jt.py backup \
  --data /home/alice/job-search/job-tracker-data/data.json \
  --output /home/alice/job-search/data.backup.2026-12-15.json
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
| Application patch (PATCH) | `PATCH /api/applications/{id}` | Same preserve semantics; time-only patch allowed when a date is stored | ✅ Equivalent |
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
| Status sync App→Kanban | Direct mapping | Direct mapping including HIRED; only when the application status actually changes | ✅ Equivalent |
| **Sync origin / no reverse sync** | Not explicit | Kanban-originated changes never reverse-sync; `PHONE_SCREEN` card stays `PHONE_SCREEN` while application is `INTERVIEWING`; both records in one atomic write (§6) | ✅ **Clarified** |
| **Linked-record creation status** | Not explicit | Existing record authoritative; deterministic inheritance; creation never modifies existing status (§6) |  ✅ **Added** |
| **Data file location** | Server database | Mandatory absolute path; no default; no silent fallback (§8) | ⚠️ Reimplemented |
| Interview scheduling | `interviewDate`/`interviewTime` on AppUser | Same fields | ✅ Equivalent |
| **INTERVIEWING status ≠ scheduled interview** | Spring Boot created event fallback | No event without date | ✅ **Corrected** |
| Upcoming-interview filter | CLI-side, user's timezone | Identical logic, `zoneinfo` | ✅ Equivalent |
| **Timeline — no false INTERVIEW_SCHEDULED** | Backend created events on status | Only on explicit date | ✅ **Corrected** |
| Timeline duplicate prevention | Not explicitly documented | Explicit identity key | ✅ **Added** |
| Timeline view | `GET /api/timeline` grouped | `timeline` command | ✅ Equivalent |
| Timeline — deleted application events | Cascade-deleted | Retained with `[Application deleted]` label | ✅ **Improved** |
| Manual milestones | `POST /api/applications/{id}/events` | `add-milestone` command (INTERVIEW_COMPLETED only) | ✅ Equivalent (restricted) |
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
| Restore/validate agreement | Not present | One shared `validate_bytes()`; restore writes the exact validated bytes | ✅ **Added** |
| **DST nonexistent-time write guard** | Not present | Phase 1: `create-app`/`update-app`/`patch-app` reject nonexistent local interview times before writing | ✅ **Added (v5.2)** |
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

Every command that mutates `data.json` acquires an exclusive lock on
`data.json.lock` before checking or reading `data.json`. The lock is held through
the complete read-modify-write cycle. The data file is checked/re-read after
acquiring the lock (not before), ensuring the in-memory state reflects any writes
made by other processes while this one was waiting. `init` (including
`--confirm-overwrite`) is included: it creates the parent directory first, then
locks, then checks existence and creates or overwrites. The manual `backup`
command also acquires this lock because it writes a backup snapshot and must not
race with a writer or automatic backup rotation.

**Exception — `restore`:** `restore` reads and validates its *source* file before
taking the lock (§8, steps 1–2), then writes those exact validated bytes under the
lock (steps 3–5). It never re-reads the source after validation, so no change to
the source can alter what is written. Its target (`data.json`) is not parsed at
all; it is only backed up as raw bytes inside the lock.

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

Sequence for every lock-taking operation:
1. For `init` only, create missing parent directories (mode 0700); do not create
   `data.json` yet. For other commands, require the configured parent directory.
2. Open `data.json.lock` with `O_CREAT | O_WRONLY` (mode 0600; creates if absent).
3. Acquire `LOCK_EX` with retry loop until timeout.
4. On timeout: close fd, exit 1 with message naming the lock file.
5. After acquiring: clean only stale, app-owned data temp files as defined in §12.
6. For ordinary mutations, load `data.json`, apply the mutation, rotate backups
   when required, and atomically write `data.json`. For `init`, check existence
   under the lock; if overwriting, rotate backups before the atomic write. For
   `backup`, read once, validate those bytes, and atomically write the same bytes
   to the requested output path; do not mutate `data.json`.
7. Release lock (`LOCK_UN`), close fd (in a `finally` block).

(`restore` follows the same lock handling but substitutes its own steps 4–7 as
specified in §8.)

**Linked-record operations.** Commands that change an application and its Kanban
card together (`create-app --create-kanban-card`, `create-job --application-id`,
`move-job`, `update-job`, `patch-job`, `patch-app`, `update-app`, `delete-app`,
`delete-job`) perform both mutations in memory between steps 4 and 6 above and
write once in step 7. There is no intermediate on-disk state in which only one of
the two records has changed, and a failure before step 7 changes neither.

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

Commands that only read `data.json` and do not modify it (`list-apps`, `get-app`,
`stats`, `timeline`, `check-reminders`, `list-notifications`, `validate-data`,
`get-preferences`, `get-job`, `list-jobs`) do not acquire the lock. `export-timeline`
reads `data.json` once and writes a separate export file; it does not modify the data
file and does not acquire the data lock. `backup` writes a separate backup file but
**does** acquire the lock to obtain a consistent, validated snapshot. No stale-temp
cleanup runs on commands that do not acquire the lock.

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
- `create-job --application-id` (it modifies an existing application's `kanbanCardId`)
- `add-milestone`
- `set-preferences`
- `init --confirm-overwrite` when `data.json` already exists — backs up the
  existing file before the explicitly confirmed replacement; first-time `init`
  with no existing file does not need a backup.
- `restore` — backs up the **current** `data.json` (as raw bytes, inside
  the lock, using the §12 rotation mechanism) before replacing it, so a failed
  or unwanted restore can itself be undone. If no current `data.json` exists, this
  step is skipped.

**Why `create-app` and standalone `create-job` are excluded:**
Creating a new record adds to the file; it does not modify or delete existing
records (`create-job --application-id` is not excluded: it sets `kanbanCardId` on an
existing application). If a create operation fails mid-way, the previous state (which lacked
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

**`init` backup rule:**
First-time `init` is excluded because no existing data file exists. An
`init --confirm-overwrite` against an existing file is **not** excluded: it runs
the automatic backup rotation under the lock before replacement. If rotation fails,
the overwrite is aborted and the existing `data.json` remains byte-identical.

**Backup failure aborts the write:** If the backup rotation fails at any step
(e.g. disk full, permission error), the mutation is aborted and the original
`data.json` is left unchanged. The user is told which step failed and that their
data was not modified. Rotation steps that already completed are **not** rolled
back (see "Rotation semantics" below).

### Backup naming and rotation

```
Before write (a step is skipped if its source file does not exist):
  1. os.replace(data.json.bak.2, data.json.bak.3)   atomic rename; the oldest backup is dropped
  2. os.replace(data.json.bak.1, data.json.bak.2)   atomic rename
  3. Open `data.json` once as raw bytes while holding the lock. Create a temp file
     in the same directory named `.data.json.bak.1.<pid>.<random>.tmp` with
     `mkstemp`; write those exact bytes, flush, fsync best-effort, close, then
     `os.replace(temp, data.json.bak.1)`. Source metadata is not preserved.

Then write the new data.json atomically (next section).
```

All rotation steps happen inside the exclusive lock.

This same mechanism is used by `restore` step 4 to back up the current
`data.json` before replacing it. Because the source is read into memory in
`restore` step 1, `--from data.json.bak.1` is safe even though the rotation in
step 4 overwrites `.bak.1`.

#### Rotation semantics — partial rotation is accepted, not repaired

Rotation as a whole is **not atomic and is not recoverable** in V1. The design
guarantees only the following:

1. **`data.json` is never modified until every rotation step has succeeded**, and
   is only ever replaced through the atomic write below. A failed rotation
   therefore leaves `data.json` byte-identical, aborts the command with exit 1,
   releases the lock, and names the failing step.
2. **Each step is individually atomic**, so a process failure at a step boundary
   never leaves a half-written backup: every existing `.bak.N` is a complete earlier
   version of `data.json`. (Behaviour after an operating-system crash or power loss
   is best-effort: `fsync` is attempted but not guaranteed on every platform.)
3. **Completed steps are not rolled back.** Failure after step 1 leaves `.bak.3`
   = the former `.bak.2` and no `.bak.2`; failure after step 2 leaves `.bak.1`
   missing while `.bak.2`/`.bak.3` hold the two previous versions. A failed run may
   therefore have dropped the oldest backup and left a **gap** in the sequence.
4. **Gaps are tolerated and converge by themselves.** Missing sources are skipped,
   so the next successful mutation rebuilds the sequence. There is no repair
   command and `validate-data` does not inspect backups.

Not claimed: that three backups exist at every moment; that a failed mutation
preserves the previous backup set unchanged; any cross-file transaction between
`data.json` and its backups. The recovery workflow below tolerates missing
`.bak.N` files (try `.bak.1`, then `.bak.2`, then `.bak.3`).

`restore` uses the same rotation (§8 step 4) with the same semantics.

### Atomic write sequence

```
1. Create a temp file in the same directory as data.json using
   `mkstemp(prefix=".data.json.<pid>.", suffix=".tmp")`; `<pid>` is the current
   process ID and the random middle component is supplied by `mkstemp`.
2. Write the bytes to the temp file. Normal commands serialize their data to
   bytes first (json, indent=2, ensure_ascii=False, UTF-8). `restore` passes the
   already-validated bytes through unchanged (no re-serialization).
3. flush() — flush Python buffer to OS
4. fsync() — flush OS buffer to disk (best-effort; not available on all platforms)
5. close temp file
6. os.replace(tmp_path, data_path)  — atomic rename
```

If any step fails:
- Try to delete the temp file.
- Raise the error.
- The original `data.json` is never touched.

Stale data temp files are cleaned only **after acquiring the exclusive
`data.json.lock`**, and only when they match the exact app-owned pattern
`.data.json.<pid>.<random>.tmp` or
`.data.json.bak.1.<pid>.<random>.tmp` in the data directory and are older than
60 seconds.
The cleanup emits a warning to stderr. Because every writer holds the same lock
for its entire temp-file lifetime, a lock holder cannot have its active temp file
deleted by another conforming process. Unrelated `*.tmp` files and temp files for
other outputs are never deleted. Read-only commands do not perform cleanup; if no
lock-taking command runs, stale files may remain until the next one.

### Corrupted-file detection

On every load, `jt.py` performs:
1. File read — `FileNotFoundError` → exit 1 with init instructions.
2. `json.loads` — `JSONDecodeError` → exit 1 with line number, message, and
   recovery command. The corrupted file is never overwritten.
3. Schema-version check — `version` field missing, not an integer, a boolean,
   zero, negative, or any value other than `1` → exit 1 with a specific message.
   This applies during normal load (not just restore). The same logic is used in
   both `load` and the restore validation (`validate_bytes`) so the two commands
   always agree.

If the data file is corrupted, the error message always includes:
- The specific problem (line number for JSON errors).
- The path to the most recent automatic backup.
- The exact `restore` command to run.

### Restore validation

`restore` validates the in-memory bytes of the backup file through all checks
listed in §8 (`restore` command specification) **before** taking the lock, and
writes those same bytes after the lock is acquired and the current file has been
backed up. If any check fails, exit 1 with a specific message; the current
`data.json` is not touched. The restore source is read exactly once; see §8 for
the complete seven-step sequence.

### Manual backup and restore commands

```bash
# Manual backup before a risky operation
jt.py backup --output /home/alice/job-search/data.backup.2026-12-15.json

# Inspect backup before restoring
jt.py validate-data --data /home/alice/job-search/data.backup.2026-12-15.json

# Restore
jt.py restore --from /home/alice/job-search/data.backup.2026-12-15.json \
  --data /home/alice/job-search/job-tracker-data/data.json --yes
```

### Recovery workflow (documented verbatim in SKILL.md)

```
If data.json appears corrupted:
1. Run: jt.py validate-data --data /home/alice/job-search/job-tracker-data/data.json
   to see the specific problem.

2. Check automatic backups:
   jt.py validate-data --data /home/alice/job-search/job-tracker-data/data.json.bak.1

3. If the backup is valid:
   jt.py restore --from /home/alice/job-search/job-tracker-data/data.json.bak.1 \
     --data /home/alice/job-search/job-tracker-data/data.json --yes

4. Verify the restored data:
   jt.py list-apps --data /home/alice/job-search/job-tracker-data/data.json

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

This same function is used by the `--data` path validator, `--output` path
validator, and `--from` path validator in addition to attachment paths, ensuring
consistent traversal prevention throughout.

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

**Note:** The Layer 4 extension allowlist applies only to attachment paths
(`--resume`, `--cover-letter`, `--image-url`). The `--data`, `--output`, and
`--from` path validators do not apply this extension check; they enforce the
absolute-path and traversal rules only.

**Layer 5 — Length:**
≤ 512 characters.

### Missing-file warning

When `get-app` returns a record and the stored resume or cover-letter path does
not exist on disk, a warning is printed to stderr:
```
Warning: resume file not found: /home/alice/docs/resume-2026.pdf
         The path is recorded in your data but the file cannot be found.
```
This does not affect the exit code. (`list-apps` does not perform this check, to
avoid one filesystem access per row.)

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

Two situations are kept strictly apart because they have different exit codes:

- **(A) Command-line input** — a timezone identifier typed by the user/agent
  (`set-preferences --timezone <id>`). A bad value is a rejected user action.
- **(B) Saved/configured timezone** — `preferences.timezone` already stored in
  `data.json` (possibly hand-edited, or valid when stored but unloadable now because
  the runtime has no timezone database). A failure here is a runtime failure.

Resolution of the saved timezone (`load_user_tz(prefs)`, used by every command that
needs a local date or local time):

```
1. preferences.timezone is "" or "UTC"  → UTC (datetime.timezone.utc);
   zoneinfo is not consulted.
2. Otherwise zoneinfo.ZoneInfo(value) → use it.
3. If zoneinfo cannot be imported, or ZoneInfo(value) raises ZoneInfoNotFoundError,
   ValueError (malformed key) or OSError → CliRuntimeError, exit 1:
     "Configured timezone 'Africa/Addis_Ababa' cannot be loaded.
      The system IANA timezone database may be unavailable, or the saved value is invalid.
      Run: jt.py set-preferences --timezone UTC
      to use UTC until the timezone database is restored."
   (If `zoneinfo` itself cannot be imported, the message says Python 3.10+ is
   required.)
```

The system **never silently falls back to UTC** when a saved timezone is invalid or
unavailable, and never stores an unverified timezone. Silent fallback would
compute wrong dates (e.g. wrong day for upcoming-interview filtering), which is
worse than a visible error.

Validation of command-line input (`validate_tz_argument(value)`, used only by
`set-preferences --timezone`):

```python
def validate_tz_argument(value: str) -> None:
    if value == "UTC":
        return                                   # always accepted
    if not value or len(value) > 64:
        raise CliValidationError("Invalid timezone identifier.")        # exit 2
    try:
        import zoneinfo
    except ImportError:
        raise CliRuntimeError("Python 3.10+ with zoneinfo is required.")  # exit 1
    try:
        zoneinfo.ZoneInfo(value)
    except (zoneinfo.ZoneInfoNotFoundError, ValueError):
        # Distinguish "no such zone" from "no database": probe a known-good key.
        try:
            zoneinfo.ZoneInfo("Etc/UTC")
        except (zoneinfo.ZoneInfoNotFoundError, ValueError, OSError):
            raise CliRuntimeError(
                "The IANA timezone database is unavailable; the timezone cannot "
                "be verified. On Windows: pip install tzdata")           # exit 1
        raise CliValidationError(
            f"Timezone '{value}' is not a valid IANA identifier.")      # exit 2
    except OSError:
        raise CliRuntimeError("The IANA timezone database could not be read.")  # exit 1
```

#### Timezone error categories (authoritative exit codes)

| Situation | Exit code |
|---|---:|
| Invalid timezone identifier supplied to `set-preferences --timezone` (database working) | **2** |
| `set-preferences --timezone <id>` when the runtime timezone database is unavailable (cannot verify) | **1** |
| Saved timezone cannot load because the runtime timezone database is unavailable | **1** |
| `list-apps --upcoming-interviews` encounters an unusable saved timezone | **1** |
| `check-reminders` encounters an unusable saved timezone | **1** |
| Writing a non-empty `--interview-time` (`create-app`, `update-app`, `patch-app`) when the saved timezone is unusable (required for the DST nonexistent-time check) | **1** |
| Any other command that needs the saved timezone (`stats` weekly activity) and finds it unusable | **1** |
| Commands that do not need a timezone (`set-preferences --language`, `set-preferences --timezone UTC`, `get-preferences`, `validate-data`, `backup`, `restore`, date-only writes) | unaffected |

All exit-1 cases keep an actionable message and never fall back to UTC. `TZ-08`
tests an **invalid saved/configured timezone** (a value already in `data.json`), not
invalid command-line input; invalid command-line input is `PR-04` (exit 2).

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

A local time is nonexistent if it falls in a gap (clocks spring forward, or a
calendar transition skips it). The algorithm uses a round-trip validation that
compares the **full local date and time**, not just the time of day:

```python
naive = datetime.datetime.fromisoformat(f"{interview_date}T{interview_time}")
local_dt = naive.replace(tzinfo=tz)                       # fold=0: pre-transition offset
utc_dt = local_dt.astimezone(datetime.timezone.utc)
roundtrip = utc_dt.astimezone(tz)
if roundtrip.replace(tzinfo=None) != naive:               # date AND time compared
    raise CliValidationError(
        "The specified local interview time does not exist."
    )                                                      # exit 2
```

Why the whole `datetime` is compared: a time-of-day-only comparison
(`roundtrip.time() != naive.time()`) misses gaps that shift the **date** but leave
the time of day unchanged. Example: `Pacific/Apia` skipped 2011-12-30 entirely;
`2011-12-30 10:00` with `fold=0` uses the pre-transition offset (UTC−10 = 20:00Z),
which converts back to `2011-12-31 10:00` (UTC+14) — same time of day, different
date. Only the full comparison rejects it (test TZ-20).

The error output keeps the fixed first line from the exception and appends detail:
```
Error: The specified local interview time does not exist.
       02:30 on 2026-03-08 does not exist in America/New_York
       (clocks spring forward from 02:00 to 03:00 that day). Use a time before
       02:00 or at/after 03:00.
```

Example: `2026-03-08 02:30` in `America/New_York`. Clocks skip from 02:00 EST to
03:00 EDT. `replace(tzinfo=...)` with `fold=0` applies the pre-transition offset
(EST, UTC−5), giving 07:30 UTC, which converts back to 03:30 EDT.
`2026-03-08T03:30 != 2026-03-08T02:30` → exit 2. Boundaries: `02:00` is
nonexistent (→ exit 2); `01:59` and `03:00` exist (accepted).

**Preserved behaviour.**
- Ambiguous (fall-back) times are **not** rejected by this check: with `fold=0` the
  round trip returns the same naive value, so they pass and are then handled by the
  ambiguous-time policy below (first occurrence, `fold=0`, warning on stderr).
- The fold-selection policy is unchanged: always `fold=0`; no `--fold` flag.
- Duration calculations remain UTC-based (next sections); this check only decides
  whether a stored/entered local time is acceptable.
- The check runs when a non-empty `--interview-time` is written (`create-app`,
  `update-app`, `patch-app`). It is part of Phase 1 deliverables and applies from
  the moment `create-app`, `update-app`, and `patch-app` are implemented. Reminder
  calculations do not re-validate stored times: they use `fold=0` and UTC
  arithmetic, so a later timezone change cannot make `check-reminders` fail on
  stored values. Date-only interviews are never checked.

#### Detecting ambiguous local times (fall-back duplicates)

A local time is ambiguous if the same local date and clock time map to two
different UTC instants. This commonly occurs when clocks move backward, but the
policy is expressed in terms of occurrence order rather than assuming that every
historical timezone transition is a conventional DST change. The script detects
this using the `fold` attribute:

```
1. Parse the user's date + time as a naive datetime.
2. Create two candidates:
     dt_first = naive.replace(tzinfo=tz)              # fold=0, first occurrence
     dt_second = naive.replace(tzinfo=tz, fold=1)     # fold=1, second occurrence
3. If dt_first.utcoffset() != dt_second.utcoffset():
     → the time is ambiguous.
```

**Policy for ambiguous times:** The script does **not** exit with an error.
Instead, it always uses `fold=0` (the first chronological occurrence) and prints
a warning to stderr:

```
Warning: 01:30 on 2026-11-01 is ambiguous in America/New_York.
         Using the first occurrence (fold=0).
         To use the second occurrence, reschedule with an explicitly non-ambiguous time.
```

V1 does not support a `--fold` override flag. `fold=0` is the fixed policy for
all ambiguous local times. If a user needs the second occurrence, they should
schedule the interview at a non-ambiguous time outside the repeated interval. This is documented in `LIMITATIONS.md`.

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

#### Date-only reminder boundaries

The date-only branch is **unchanged**:

```python
return 0 <= days_ahead <= (within_hours // 24)
```

`days_ahead` is the interview date minus today's date in the user's configured
timezone (§14 "Upcoming-interview filtering"). Integer division makes the window
**day-granular**: the hour value is not interpreted as an hour window for date-only
interviews. With today = `D`:

| within_hours | `within_hours // 24` | Date-only interview dates included |
|---|---:|---|
| 1 | 0 | `D` only (today) |
| 23 | 0 | `D` only (today) |
| 24 | 1 | `D` and `D+1` (today and tomorrow) |
| 48 | 2 | `D`, `D+1`, `D+2` (today through two days ahead) |

Further notes:
- `47 // 24 = 1`: `within_hours` 47 behaves like 24 (`D`, `D+1`); `72` reaches `D+3`.
- Past dates (`days_ahead < 0`, e.g. yesterday) are **never** included, for any
  `within_hours`.
- Today's date-only interview is included even late in the day (no time ⇒ whole
  day). Conversely, with `within_hours < 24` tomorrow's date-only interview is not
  shown even if tomorrow starts in under `within_hours` hours; this is intentional
  and documented in SKILL.md.
- `days_ahead` uses "today" in the **saved timezone**, so near midnight UTC the
  included dates differ by user (test NT-17).
- Interviews **with** a time use the exact UTC delta branch, not this rule.
- Tests: NT-12–NT-17 (§21), TZ-07, TZ-13.

**Worked DST example (TZ-17).** Timezone `America/New_York`; now =
`2026-10-31T17:00Z` (13:00 EDT); interview `2026-11-01 11:00`. Clocks fall back
at 06:00 UTC on 2026-11-01, so 11:00 that day is EST (UTC−5) = `16:00Z`. The true
delta is **23 hours**. Naive wall-clock subtraction (13:00 Oct 31 → 11:00 Nov 1)
would give 22 hours, which is wrong by the extra hour of the fall-back night.
Converting both instants to UTC yields the correct 23 hours, so the interview is
included at `--within-hours 24`.

**`Africa/Addis_Ababa`** is UTC+3 year-round (no DST). The ambiguous/nonexistent
time checks will never trigger for this timezone; they add no overhead beyond the
offset lookup.

### Upcoming-interview filtering

```python
def resolve_today_in_tz(prefs: dict) -> datetime.date:
    """
    Returns today's date in the user's saved timezone.
    Fails closed: raises CliRuntimeError (exit 1) if the saved timezone cannot be
    loaded, rather than silently falling back to UTC. Shares load_user_tz() with
    check-reminders and every other command that needs the saved timezone.
    """
    tz = load_user_tz(prefs)          # applies the 3-step resolution above; exit 1 on failure
    return datetime.datetime.now(tz=tz).date()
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

All instants below were recomputed for v4. DST facts for 2026 (America/New_York):
spring-forward at 2026-03-08 02:00 EST (07:00Z); fall-back at 2026-11-01 02:00 EDT
(06:00Z). Before 06:00Z on 2026-11-01 the offset is UTC−4 (EDT); from 06:00Z it is
UTC−5 (EST).

| ID | Scenario | Timezone | UTC now | interviewDate | interviewTime | Expected |
|---|---|---|---|---|---|---|
| TZ-01 | UTC user, interview today | UTC | 2026-12-14T22:00Z | 2026-12-14 | — | Included in upcoming |
| TZ-02 | EAT user, interview yesterday in EAT (22:00Z = 01:00 on 12-15 EAT) | Africa/Nairobi | 2026-12-14T22:00Z | 2026-12-14 | — | Excluded (yesterday in EAT) |
| TZ-03 | EAT user, interview today in EAT | Africa/Nairobi | 2026-12-14T22:00Z | 2026-12-15 | — | Included |
| TZ-04 | Addis Ababa (UTC+3), date boundary | Africa/Addis_Ababa | 2026-12-14T21:00Z | 2026-12-14 | — | Excluded (21:00Z = 00:00 EAT, already the 15th) |
| TZ-05 | DST end, US/Eastern (05:30Z = 01:30 EDT, still the 1st locally) | America/New_York | 2026-11-01T05:30Z | 2026-11-01 | — | Included |
| TZ-06 | DST end, hour-based reminder; interview is on EST (UTC−5): 2026-11-02 11:00 EST = 16:00Z; now 12:00Z; delta = 28 h | America/New_York | 2026-11-01T12:00Z | 2026-11-02 | 11:00 | Delta exactly 28 h. Excluded at `--within-hours 24`; included at `--within-hours 48`. (Wrongly using EDT would give 27 h.) |
| TZ-07 | Date-only interview, 2 days away (`days_ahead` = 2) | UTC | 2026-12-15T12:00Z | 2026-12-17 | — | Excluded from check-reminders --within-hours 24 (`24 // 24 = 1`); included with --within-hours 48 (`48 // 24 = 2`) |
| TZ-08 | **Invalid saved/configured timezone** (value `Invalid/Zone` already present in `data.json`, or timezone database unavailable) — **not** command-line input | Invalid/Zone | — | 2026-12-15 | — | Exit 1 with an actionable message naming the saved value and the `set-preferences --timezone UTC` recovery; no UTC fallback. Exercised through both `list-apps --upcoming-interviews` (SF-11/TZ-11) and `check-reminders` (NT-06) |
| TZ-09 | Missing timezone (empty string) | "" | 2026-12-15T00:00Z | 2026-12-15 | — | Uses UTC |
| TZ-10 | Nonexistent DST time (full local date+time round trip: `2026-03-08T03:30 != 2026-03-08T02:30`) | America/New_York | — | 2026-03-08 | 02:30 | Exit 2, "The specified local interview time does not exist." |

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

See §21, sections AP (application CRUD), TL (timeline), ST (statistics), and NT
(notifications) for deletion test cases.

---

## 16. Kanban Presentation Requirements

### The status/schedule distinction

An application's `status` being `INTERVIEWING` means it is in an interview
process. It does not mean an interview is scheduled. These are independent facts:

- `status = INTERVIEWING` and `interviewDate = ""` → in interview process, no date set
- `status = INTERVIEWING` and `interviewDate = "2026-12-22"` → in interview process, interview scheduled

The Kanban board and all display output must make this distinction visible.

### Derived interview fields (single authoritative definition)

Kanban cards do not store interview data. For `list-jobs` and `get-job`, the
fields `interviewScheduled`, `interviewDate`, and `interviewTime` are derived at
output time, using one representation everywhere (JSON output, human output,
examples, and tests):

| Card state | `interviewScheduled` | `interviewDate` | `interviewTime` |
|---|---|---|---|
| Linked application with non-empty `interviewDate` and non-empty `interviewTime` | `true` | `"YYYY-MM-DD"` | `"HH:mm"` |
| Linked application with non-empty `interviewDate`, no time | `true` | `"YYYY-MM-DD"` | `null` |
| Linked application with empty `interviewDate` | `false` | `null` | `null` |
| **Unlinked card** (`applicationId` is `null`) | `false` | `null` | `null` |

Rules:
- Stored `""` is always emitted as `null` in these derived fields.
- For an unlinked card, no application is invented and no interview information
  is inferred; the three fields have exactly the values in the last row.
- `interviewScheduled` is `true` if and only if the linked application's
  `interviewDate` is non-empty.

### CLI display format

For `list-jobs` and `get-job` (human-readable, non-JSON), the `Schedule:` line is:

- `Interview scheduled: <date>` plus ` at <time>` when a time exists — when
  `interviewScheduled` is `true`.
- `Interview not scheduled` — when the card is linked, its status is
  `INTERVIEWING` or `PHONE_SCREEN`, and `interviewScheduled` is `false`.
- `—` — for all other linked cards with no interview.
- `— (no linked application)` — for an unlinked card, with `Linked  : none`.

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

Card #5: Referral chat
  Status  : INTERVIEWING
  Schedule: — (no linked application)
  Linked  : none
```

For `list-jobs --json` and `get-job --json`, every card carries the three derived
fields. Linked card with a scheduled interview:
```json
{
  "id": 2,
  "title": "Software Engineer Intern — OpenAI",
  "status": "INTERVIEWING",
  "applicationId": 4,
  "interviewScheduled": true,
  "interviewDate": "2026-12-22",
  "interviewTime": "10:00"
}
```

Unlinked card (no linked application):
```json
{
  "id": 5,
  "title": "Referral chat",
  "status": "INTERVIEWING",
  "applicationId": null,
  "interviewScheduled": false,
  "interviewDate": null,
  "interviewTime": null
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

Validation happens in two stages:

1. **Stateless validation** (argument formats, lengths, enums, paths, `--yes`,
   create-app/update-app interview-time rule, DST check for `create-app` and
   `update-app` since they can determine the effective date from arguments alone)
   runs **before** the data file is read or the lock is acquired. If it fails,
   the file is never touched.
2. **State-dependent validation** (record exists, patch-app time-only check
   against the stored `interviewDate`, DST check for `patch-app` time-only case,
   duplicate milestone, kanban link conflicts, `create-job --application-id`
   explicit-status consistency) must see the current data, so it runs **inside the
   lock, after load and before any write**. Failure there exits 2 (rejected user
   action) or 1 (record not found, per §8) and nothing is written.

| Input | Rule | Error |
|---|---|---|
| `--company`, `--job-title` | Non-blank, ≤ 150 chars | Exit 2 |
| `--title` (kanban) | Non-blank, ≤ 200 chars | Exit 2 |
| `--description` | ≤ 50,000 chars | Exit 2 |
| `--notes` | ≤ 20,000 chars | Exit 2 |
| `--app-link` | `http://` or `https://`; ≤ 1,024; no credentials in URL (`@` before host) | Exit 2 |
| `--status` (app) | `APPLIED\|INTERVIEWING\|OFFER\|HIRED\|REJECTED` | Exit 2 |
| `--status` (kanban) | `APPLIED\|PHONE_SCREEN\|INTERVIEWING\|OFFER\|REJECTED\|HIRED` | Exit 2 |
| `--interview-date`, `--date` | `datetime.date.fromisoformat(val)` must succeed (`--interview-date ""` is allowed on `patch-app` only, to clear) | Exit 2 |
| `--interview-time` (effective date required) | A non-empty time requires an *effective* interview date. `create-app` / `update-app`: `--interview-date` must be supplied in the same command. `patch-app`: either `--interview-date` is supplied, or the application already has a stored non-empty `interviewDate` (checked inside the lock); `--interview-date ""` together with a non-empty time is rejected. Full matrix in §8. | Exit 2 |
| `--interview-time` (DST check) | A non-empty time must not represent a nonexistent local time in the saved timezone (§14 round-trip check). `create-app`/`update-app`: checked stateless. `patch-app` time-only case: checked inside the lock after determining effective date. Unusable saved timezone → exit 1. | Exit 2 (nonexistent time) / Exit 1 (unusable timezone) |
| `--interview-time` | `HH:mm`; `datetime.time.fromisoformat(val)` must succeed | Exit 2 |
| `--resume`, `--cover-letter` | ≤ 512; path safety checks (§13 Layer 1–2); extension allowlist (§13 Layer 4) | Exit 2 |
| `--image-url` | ≤ 512; path safety (§13 Layer 1–2) or `http(s)://` URL | Exit 2 |
| `--timezone` (set-preferences) | `UTC`, or must load via `zoneinfo`; ≤ 64 chars. Invalid identifier → exit 2; timezone database unavailable → exit 1 (§14) | Exit 2 (invalid) / Exit 1 (database unavailable) |
| `--language` | `en` or `es` | Exit 2 |
| `--id` | Positive integer | Exit 2 |
| `--application-id` | Positive integer | Exit 2 |
| `--event-type` (add-milestone) | Only `INTERVIEW_COMPLETED`; other known types prohibited | Exit 2 |
| duplicate milestone | Same identity key already in timeline | Exit 2 |
| `--page` | Non-negative integer | Exit 2 |
| `--size` | Integer 1–100 | Exit 2 |
| `--within-hours` | Positive integer | Exit 2 |
| `--data` / `JT_DATA_FILE` | Must be supplied (no default); leading `~`/`~/` expanded; must be **absolute** after expansion; no `..` components (checked via `PurePosixPath` and `PureWindowsPath`); no `~user`, no `$VAR`; not supplied before the subcommand | Exit 2 |
| Configured data path unavailable | Parent directory missing (**except `init`**, which creates parent directories with mode `0700`), data file missing, permission denied, path is a directory. Never falls back to another path (§8) | Exit 1 |
| `--output` path | No `..` components; parent directory writable | Exit 2 |
| `--from` path (restore) | No `..` components (§13 Layer 1); leading `~` expanded; must exist and be readable (read once; §8) | Exit 2 (traversal) / Exit 1 (unreadable/missing) |
| `--yes` (restore, delete-app, delete-job) | Must be present | Exit 2 |

**No URL fetching.** `appLink` and `imageUrl` URLs are stored as strings, never
fetched. No `urllib`, `http.client`, or `socket` calls for external hosts.

**No code execution from data.** `json.loads` only. No `eval`, `exec`, `pickle`,
`yaml.load`, or any dynamic import using data from the file.

**File permissions.** `data.json` is created with mode `0600` (owner read/write
only). The `.lock` file is created with mode `0600`.

**Invalid input never partially modifies the file.** Both validation stages
complete before the first byte of the new data is written. If either fails, the
data file is never touched.

---

## 18. Error Handling

### Error categories and format

```
Error: <short, specific description>
  <optional detail — what exactly went wrong>
  <optional recovery instruction>
```

Exit codes follow the authoritative convention in §8.

| Situation | Exit | Example message |
|---|---|---|
| Invalid status value | 2 | `Error: Invalid status 'PENDING'. Allowed: APPLIED, INTERVIEWING, OFFER, HIRED, REJECTED.` |
| Interview time without effective date | 2 | `Error: --interview-time requires an interview date. Application #1 has no interview date; supply --interview-date.` |
| `update-app --interview-date ""` | 2 | `Error: To clear the interview date in a PUT update, omit --interview-date entirely. Supplying "" is not valid for update-app.` |
| Record not found | 1 | `Error: Application #99 not found in data.json.` |
| Corrupt JSON | 1 | `Error: data.json is not valid JSON (line 42, col 8): Expecting ',' delimiter. Original preserved. Restore: jt.py restore --from data.json.bak.1 --data data.json --yes` |
| Restore source fails validation | 1 | `Error: restore source failed validation (check 7: timeline[3].applicationId 9 has no matching application). data.json was not modified.` |
| Lock timeout | 1 | `Error: Could not acquire lock on data.json.lock after 10s. Another agent session may be running. Wait and retry, or investigate which process holds the lock.` |
| Locking unavailable | 1 | `Error: File locking is not supported on this platform. Safe concurrent access cannot be guaranteed. Ensure only one agent session uses data.json at a time.` |
| Invalid timezone (command-line input to `set-preferences`) | 2 | `Error: Timezone 'Invalid/Zone' is not a valid IANA identifier. Use a name such as 'Africa/Addis_Ababa', or run: jt.py set-preferences --timezone UTC` |
| Timezone database unavailable when setting a timezone | 1 | `Error: The IANA timezone database is unavailable; the timezone cannot be verified. On Windows, install tzdata: pip install tzdata. Use --timezone UTC in the meantime.` |
| Saved timezone unusable (upcoming-interview filter, `check-reminders`, `stats`, interview-time write) | 1 | `Error: Configured timezone 'Africa/Addis_Ababa' cannot be loaded (IANA database not found or saved value invalid). Run: jt.py set-preferences --timezone UTC. On Windows, install tzdata: pip install tzdata` |
| Nonexistent local time | 2 | `Error: The specified local interview time does not exist. 02:30 on 2026-03-08 does not exist in America/New_York (clocks spring forward from 02:00 to 03:00). Use a time before 02:00 or at/after 03:00.` |
| No data path configured | 2 | `Error: No data file path configured. Pass --data <absolute path> or set JT_DATA_FILE. Ask the user for the path; do not guess.` |
| Data path not absolute / malformed | 2 | `Error: Data path 'data.json' is not absolute. Use an absolute path such as /home/alice/job-search/job-tracker-data/data.json.` |
| `--data` supplied before the subcommand | 2 | `Error: '--data' must appear after the subcommand. Usage: jt.py <subcommand> --data <absolute-path> [other flags]. Run 'jt.py --help' for a list of subcommands.` |
| Configured data path unavailable | 1 | `Error: Cannot use data file '/home/alice/job-search/job-tracker-data/data.json': parent directory does not exist. No other file was used. If this is a new setup run init; otherwise locate the path you used before.` |
| Linked-card status conflicts with application | 2 | `Error: --status OFFER is inconsistent with application #4 (status INTERVIEWING). Allowed card statuses: PHONE_SCREEN, INTERVIEWING. Nothing was written.` |
| Prohibited milestone type | 2 | `Error: Event type OFFER_ACCEPTED cannot be added manually. To record an accepted offer, use: patch-app --status HIRED` |
| Duplicate milestone | 2 | `Error: An INTERVIEW_COMPLETED event already exists for application #1 on 2026-12-22 at 10:00. Use a different date/time to record a separate event.` |

### `--json` error format

When `--json` is passed, all errors go to stderr as JSON (not stdout):
```json
{"error": true, "code": 2, "message": "Invalid status 'PENDING'. Allowed: ..."}
```
stdout remains empty on error so it can be safely piped.

### Stale temp-file cleanup

If a previous run left an app-owned data or automatic-backup temp file after a
crash, the next **lock-taking** invocation cleans it only after acquiring
`data.json.lock`. Cleanup is limited to the exact patterns
`.data.json.<pid>.<random>.tmp` and
`.data.json.bak.1.<pid>.<random>.tmp`, older than 60 seconds, in the data directory.
Unrelated `.tmp` files and recent matching files are retained. Read-only commands
do not perform cleanup. Example warning:
```
Warning: Cleaned up stale Job Tracker temp file: .data.json.1234.abcd.tmp
```

---

## 19. Agensi Runtime Persistence — Proof-of-Concept Requirement

### Current status

> **Phase 0 result: NOT YET RUN. Phase 1 is BLOCKED.**
> Local JSON persistence in the Agensi execution environment is **unverified**.
> This plan does not claim that persistence is guaranteed. Replace this status
> line with "persistence confirmed" or "blocked" (with date and evidence) only
> after the experiment below has actually been run in the Agensi environment.

### The unverified assumption

The standalone architecture assumes the buyer's AI agent can:
1. Run a Python script from a temporary file and pass a `--data` **absolute path**
   to a persistent local file, using the identical path string every session.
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
import json, os, sys, pathlib, datetime

if len(sys.argv) < 3 or not os.path.isabs(sys.argv[1]):
    sys.exit("usage: poc_persist.py <ABSOLUTE_PATH> init|read|write [value]")
path = pathlib.Path(sys.argv[1])
mode = sys.argv[2]

if mode == "init":
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    path.write_text(json.dumps({"created": now, "value": "initial"}), encoding="utf-8")
    print(f"Created: {path}")

elif mode == "write":
    data = json.loads(path.read_text(encoding="utf-8"))
    data["value"] = sys.argv[3] if len(sys.argv) > 3 else "modified"
    path.write_text(json.dumps(data), encoding="utf-8")
    print(f"Written: {path}")

else:  # read
    print(json.dumps(json.loads(path.read_text(encoding="utf-8")), indent=2))
```

**The path under test.** `<ABS_POC_PATH>` is a literal absolute path the buyer chooses
under the §8 data path contract (for example
`/home/alice/job-search/poc/poc_data.json`). It is typed or supplied **identically**
in every session as the same string — never recomputed from `~`, the working
directory, or the home directory. (The real skill will pass the buyer's real data
path the same way.)

**Three-session test sequence (all three sessions genuinely separate — close and
reopen the agent between them):**

```
Session 1:
  python3 poc_persist.py <ABS_POC_PATH> init
  python3 poc_persist.py <ABS_POC_PATH> read
  → Confirm output includes "value": "initial"; record the "created" timestamp.
  End session.

Session 2:
  python3 poc_persist.py <ABS_POC_PATH> read
  → File not found: architecture is BLOCKED.
  → Found: confirm "created" equals the Session 1 value (same file, not a re-created one).
  python3 poc_persist.py <ABS_POC_PATH> write "session2-modified"
  End session.

Session 3:
  python3 poc_persist.py <ABS_POC_PATH> read
  → Confirm "value": "session2-modified" and the same "created" value.
  → If it shows "initial": write persistence is BLOCKED.
```

**Path consistency test.** In each session, also run:
```python
import os; from pathlib import Path
P = "<ABS_POC_PATH>"
print(Path(P).resolve(), "| cwd:", os.getcwd(), "| home:", Path.home())
```
The resolved path must be **identical in all three sessions**. `cwd` and `home` are
recorded as evidence only: they may legitimately differ between sessions, which is
exactly why the skill never relies on relative paths or `~`.

**Carry-mechanism record.** In Sessions 2 and 3, record how the agent obtained the
path string (environment variable such as `JT_DATA_FILE`, buyer-supplied agent
instruction, or the agent had to ask the buyer). This evidence resolves §22 open
assumption 2 and decides what SKILL.md says about path setup.

**Delete `poc_persist.py` and the POC data file after the experiment completes.**

This experiment is the **sole source** of the results for tests **AG-04** and
**AG-05** (§21). They are established here, recorded in §19, and are **not**
re-run in Phase 4 (see §23).

### Results classification

| Outcome | Action |
|---|---|
| All three sessions succeed | Persistence confirmed. Proceed to Phase 1. |
| Session 2 fails (file not found) | Architecture blocked. Investigate cloud storage alternatives. |
| Session 2 succeeds but Session 3 shows stale value | Write persistence blocked. Investigate environment constraints. |
| `created` value differs in Session 2/3, or the file had to be re-created | Persistence **blocked**: the file did not persist (a new file at the same path is not persistence). |
| Path is inconsistent across sessions | **BLOCKED.** An inconsistent path is an unresolved persistence problem. The result remains BLOCKED until a genuinely successful three-session experiment is completed. To retry: identify the shared persistent path that all agent sessions resolve identically, and repeat the full three-session experiment using that exact literal absolute path string in every session. Only a successful three-session run — same file read and written across all three sessions with an unchanged `created` value and the same resolved absolute path — may change the result to **PERSISTENCE CONFIRMED**. Record the successful evidence and delete the disposable files. Phase 1 must not begin while the result is blocked. |

**Phase 1 must not begin until this experiment has been completed and its result
recorded. The result — confirmed or blocked — must be documented in this section
(replacing the "Current status" block above).**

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
| Manual milestones | Only `INTERVIEW_COMPLETED` | Other lifecycle events are created only via status/interview changes. |
| Timeline duplicate identity | Strict identity key (`applicationId + eventType + eventDate + normalizedEventTime`) prevents repeated entries for the same scheduled date/time, even after an intervening reschedule away and back (A → B → A). V1 does not record a second occurrence of the same identity; the original event remains the history entry. |
| Ambiguous DST interview times | V1 always uses fold=0 (first chronological occurrence); no `--fold` override. If the second occurrence is needed, the user must reschedule to a non-ambiguous time. |
| Persistence in Agensi | **Unverified** until Phase 0 passes (§19) | Product cannot be published until confirmed. |

### Platform limitations

| Issue | Affected platform | Mitigation |
|---|---|---|
| `fcntl` unavailable | Windows | `msvcrt.locking` used instead |
| IANA timezone database absent | Windows (some configurations) | Error message instructs `pip install tzdata`; write of `--interview-time` exits 1 when database unavailable |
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

Exit-code expectations in every table below follow the convention in §8.

Test hooks (all in-process, no live environment): an injectable clock (`now_utc`)
for every reminder/date test; an injectable `os.replace`/rotation-step failure for
atomicity tests; a stub that makes `zoneinfo.ZoneInfo` raise
`ZoneInfoNotFoundError` for every key to simulate an unavailable timezone database;
an injectable file-modification callback triggered after the first read (used by
DL-10b and DL-12b to verify that the bytes written are the bytes validated, not
a later re-read); and a temporary `HOME` for `~` expansion tests. Tests that
must not depend on the host's timezone database for expected results use the fixed
instants stated in the table.

**Test ownership.** AG-04 and AG-05 are **not** automated tests. They are results
recorded from the Phase 0 three-session experiment (§19) and belong to Phase 0
only; they are never re-run in Phase 4.

### Data layer and storage (DL)

| ID | Test |
|---|---|
| DL-01 | `init` creates `data.json` with all required top-level keys and correct defaults |
| DL-02 | `init` with existing file fails (exit 1); shows file size and modification time |
| DL-03 | `init --confirm-overwrite` replaces existing file under the lock; the previous file is first preserved in `.bak.1` using the §12 rotation mechanism and the new file is valid |
| DL-03b | `init` without overwrite confirmation leaves an existing file and all backups byte-identical; it checks existence only after acquiring the lock |
| DL-03c | If backup rotation fails during `init --confirm-overwrite`, exit 1 and the existing `data.json` remains byte-identical |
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
| DL-09b | **Partial rotation (§12).** Inject an `OSError` at each of the 3 rotation steps in turn: exit 1; `data.json` byte-identical to before; lock released; no temp files left; step named in the message; every remaining `.bak.N` is byte-identical to an earlier complete version; no rollback of completed steps is attempted |
| DL-09c | After a failed rotation leaves a gap (e.g. `.bak.1` missing), the next successful mutation succeeds (missing sources skipped) and `.bak.1` equals the pre-mutation `data.json`; no repair command is needed |
| DL-09d | `restore` uses the same rotation: a failure injected at each step exits 1 with `data.json` unchanged and the lock released |
| DL-10 | `backup --output` acquires the data lock, reads one byte snapshot, validates it, writes those exact bytes atomically to output (mode 0600), and `validate-data` on output passes; output bytes equal the source snapshot |
| DL-10b | If a test hook changes/replaces the source after the backup read (via the injectable file-modification callback), the output still contains exactly the single snapshot read by the command; source is opened once |
| DL-11 | `restore` without `--yes` exits 2 (before any file is read) |
| DL-12 | `restore` with valid backup atomically replaces data.json |
| DL-12b | **TOCTOU:** `restore` where the source file is modified after validation (via the injectable file-modification callback triggered between steps 1 and 5) still writes exactly the originally validated bytes (`data.json` bytes == bytes read in step 1), and the source path is opened exactly once |
| DL-12c | `restore --from data.json.bak.1` (source is the file the rotation overwrites in step 4) succeeds and writes the validated content |
| DL-12d | `restore` succeeds when the current `data.json` is corrupt or missing (current file is backed up raw using the §12 rotation mechanism, not parsed; skipped if missing) |
| DL-13 | `restore` with corrupt backup exits 1; data.json not modified; lock never acquired |
| DL-13b | `restore` where backup rotation of the current file fails exits 1; `data.json` unchanged; lock released |
| DL-13c | `restore` where the final `os.replace` fails: temp file cleaned up, lock released, exit 1, `data.json` is the complete previous file, `.bak.1` holds it |
| DL-14 | `restore` with backup failing ref-integrity check exits 1 with specific message |
| DL-14b | `restore` with `"version": 2` in backup exits 1 with unsupported-version message |
| DL-14c | `restore` with `"version": true` in backup exits 1 (boolean rejected) |
| DL-14d | `restore` with `"version": -1` in backup exits 1 |
| DL-14e | `restore` with a backup containing `interviewTime` but empty `interviewDate` exits 1 |
| DL-15 | Under the exclusive lock, stale files matching only `.data.json.<pid>.<random>.tmp` or `.data.json.bak.1.<pid>.<random>.tmp` and older than 60s are removed with a warning; recent matching files and unrelated `*.tmp` files remain; read-only commands do not clean them |
| DL-16 | `validate-data` on clean file exits 0 with no errors |
| DL-16b | `validate-data` on file with `"version": 2` reports error (unsupported version) |
| DL-16c | `validate-data` on file with `"version": true` reports error (boolean rejected) |
| DL-17 | `validate-data` on file with duplicate IDs reports all duplicates |
| DL-18 | `validate-data` on file with broken applicationId reference (deletedApplication=false) reports **error** (not warning) |
| DL-18b | **Timeline history.** `timeline` entry whose application no longer exists, `deletedApplication: true`, `applicationId` < `_meta.nextApplicationId` → no error (not even a warning); `validate-data` exits 0 and `restore` accepts the file |
| DL-18c | **Notification history.** Same for a `notifications` entry (e.g. `INTERVIEW_REMINDER_24H` for a deleted application) → no error; `validate-data` exits 0 and `restore` accepts the file |
| DL-18d | `notifications` entry referencing a missing application with `deletedApplication: false` → **error** |
| DL-18e | `kanban` card whose `applicationId` references a missing application → **error** (cards have no `deletedApplication` flag; `delete-app` removes them) |
| DL-18f | `timeline`/`notifications` entry with `deletedApplication: true` and an `applicationId` ≥ `_meta.nextApplicationId` (never issued) → **error** |
| DL-18g | `deletedApplication: true` on an entry whose application still exists → **warning** only; `validate-data` exits 0; `restore` accepts |
| DL-18h | Integration: a file produced by a real `delete-app --yes` (timeline + notifications flagged) passes `validate-data` with no errors and is accepted by `restore` byte-for-byte |
| DL-19 | `validate-data` on file with invalid status enum reports error |
| DL-20 | `validate-data` on file with nextApplicationId less than or equal to max id reports error |
| DL-21 | Agreement: for every fixture file used in DL-13/14/16–20 and DL-18b–h, `validate-data` reports an error if and only if `restore` rejects it (shared `validate_bytes`) |

### Concurrent access (CA)

| ID | Test |
|---|---|
| CA-01 | Two subprocesses write simultaneously; both succeed; combined result has both records |
| CA-02 | Subprocess holds lock; second process times out after 10s with exit 1 and message |
| CA-03 | Subprocess crashes while holding lock; OS releases lock; next process succeeds |
| CA-04 | Reader subprocess reads during writer's rename; reader gets complete old or new file |
| CA-05 | Locking stubbed as unavailable; write exits 1 with unsupported-platform error |
| CA-06 | Rename fails during save; temp file cleaned up; original unchanged |
| CA-07 | `init` and `init --confirm-overwrite` use the same exclusive lock: a subprocess holding the lock causes init to wait and then time out with exit 1; no file is created or replaced before lock acquisition |
| CA-08 | `backup --output` waits for an active writer and produces a validated, complete snapshot serialized before or after that writer; it never copies bytes from a separate, later read |

### Application CRUD (AP)

| ID | Test |
|---|---|
| AP-01 | `create-app` minimum flags creates valid record with correct defaults |
| AP-02 | `create-app` all flags round-trips via `get-app` |
| AP-03 | `create-app --create-kanban-card` creates linked kanban entry with correct title |
| AP-04 | `create-app --interview-time 10:00` without `--interview-date` exits 2 (create-app rule) |
| AP-05 | Second `create-app` increments ID; IDs do not reset after deletion |
| AP-06 | `update-app` (PUT) resets omitted optional fields to `""` |
| AP-07 | `update-app` (PUT) omitting `--status` resets to `APPLIED` |
| AP-08 | `update-app` (PUT) omitting `--interview-date` clears the interview date (and time) |
| AP-08b | `update-app --interview-date ""` exits 2 with message directing user to omit `--interview-date` instead |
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
| AP-19 | `create-app --resume /valid/path/resume.pdf` stores path; `get-app` warns on stderr if file absent |
| AP-20 | `create-app --resume /valid/path/resume.exe` exits 2 (bad extension) |
| AP-21 | `create-app --status HIRED` creates record and `OFFER_ACCEPTED` timeline event |
| AP-22 | `patch-app --status HIRED` on OFFER record creates `OFFER_ACCEPTED` event |
| AP-23 | `patch-app --status HIRED` on already-HIRED record does not create duplicate event |
| AP-24 | `patch-app --interview-time 15:30` on an application that already has `interviewDate` **succeeds** (exit 0); stored date unchanged; time updated; DST check runs with the stored date + supplied time |
| AP-25 | `patch-app --interview-time 15:30` on an application with empty `interviewDate` exits 2; file unchanged. Also `patch-app --interview-date "" --interview-time 15:30` exits 2 |
| AP-26 | `patch-app --interview-date 2026-12-22 --interview-time 15:30` on an application with no stored date succeeds; DST check runs for the supplied date+time pair |
| AP-27 | `update-app ... --interview-time 15:30` without `--interview-date` exits 2 (PUT ignores stored date) |
| AP-28 | `patch-app --interview-date ""` clears both `interviewDate` and `interviewTime`; no timeline event |
| AP-29 | **Application-originated sync.** App `APPLIED` + card `APPLIED`; `patch-app --status INTERVIEWING` → app `INTERVIEWING` and card `INTERVIEWING`; exactly one `os.replace` (one atomic write) |
| AP-30 | **No-op does not rewrite card.** App `INTERVIEWING` + card `PHONE_SCREEN`; `patch-app --status INTERVIEWING` → card stays `PHONE_SCREEN`; no timeline event |
| AP-31 | App `INTERVIEWING` + card `PHONE_SCREEN`; `patch-app --status OFFER` → app `OFFER`, card `OFFER`, exactly one `OFFER_RECEIVED` |
| AP-32 | `create-app --status INTERVIEWING --create-kanban-card` → card `INTERVIEWING` (never `PHONE_SCREEN`); no `INTERVIEW_SCHEDULED` event |
| AP-33 | `create-app --status OFFER --create-kanban-card` → application `OFFER`, card `OFFER`; exactly one `OFFER_RECEIVED` and one `NEW_JOB` notification |
| AP-34 | `create-app --status HIRED --create-kanban-card` → application `HIRED`, card `HIRED`; exactly one `OFFER_ACCEPTED`, no `OFFER_RECEIVED`; one `NEW_JOB` notification |
| AP-35 | `create-app --create-kanban-card` with default status → card `APPLIED`; with `--status REJECTED` → card `REJECTED` and one `APPLICATION_REJECTED` |
| AP-36 | `create-app --create-kanban-card` leaves every pre-existing application, card, timeline entry, and notification byte-identical (records are only appended); one atomic write; new card's `applicationId` and new app's `kanbanCardId` set together |
| AP-37 | **Atomicity.** `os.replace` failure injected during `patch-app --status` on an application with a linked card → exit 1; neither the application nor the card changed on disk |
| AP-38 | `create-app --interview-date 2026-03-08 --interview-time 02:30` with timezone `America/New_York` exits 2 (nonexistent local time); no record created |
| AP-39 | `patch-app --interview-date 2026-03-08 --interview-time 02:30` with timezone `America/New_York` exits 2; file unchanged |
| AP-40 | `patch-app --interview-time 02:30` where stored date is `2026-03-08` and timezone is `America/New_York` exits 2 (nonexistent time-only patch); file unchanged |
| AP-41 | `create-app --interview-date 2026-03-08 --interview-time 10:00` with timezone `America/New_York` succeeds (time exists after spring-forward) |
| AP-42 | `create-app --interview-time 02:30 --interview-date 2026-03-08` with unusable saved timezone exits 1; no record created |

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
| KB-04 | `move-job --status PHONE_SCREEN` with a linked app (`APPLIED`/`APPLIED`): read back from `data.json`, the **application status is `INTERVIEWING` and the Kanban card status is `PHONE_SCREEN`** (both verified) |
| KB-04b | **No reverse overwrite.** After KB-04 the card is still `PHONE_SCREEN` (not rewritten to `INTERVIEWING`); `apply_status_change` is invoked once with origin `kanban` and the Application → Kanban branch is never entered for that command |
| KB-04c | `move-job --status PHONE_SCREEN` when the application is already `INTERVIEWING` (card `INTERVIEWING`): card becomes `PHONE_SCREEN`; application `status` and its `updatedAt` unchanged; no timeline event |
| KB-04d | `move-job --status INTERVIEWING` on a `PHONE_SCREEN` card (app `INTERVIEWING`): card `INTERVIEWING`; application unchanged; no timeline event |
| KB-04e | `update-job --status PHONE_SCREEN` and `patch-job --status PHONE_SCREEN` give the same resulting statuses as KB-04 (origin `kanban`) |
| KB-04f | **Atomicity.** `move-job --status PHONE_SCREEN`: success performs exactly one `os.replace`; with an injected `os.replace` failure neither card nor application changed on disk |
| KB-04g | Sequence: `move-job PHONE_SCREEN`, then `patch-app --status INTERVIEWING` (no change) → card stays `PHONE_SCREEN`; then `patch-app --status OFFER` → card and application both `OFFER` (application-originated sync) |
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
| KB-15 | `list-jobs` INTERVIEWING card with scheduled interview shows `interviewScheduled: true` with the application's date/time |
| KB-16 | `list-jobs` INTERVIEWING card without interview date shows `interviewScheduled: false`, `interviewDate: null`, `interviewTime: null` |
| KB-17 | `list-jobs --json` and `get-job --json` for an **unlinked** card (`applicationId: null`) emit `interviewScheduled: false`, `interviewDate: null`, `interviewTime: null`; no application is invented; nothing is written to `data.json` |
| KB-18 | `list-jobs` human output for an unlinked card shows `Schedule: — (no linked application)` and `Linked  : none` |
| KB-19 | `create-job --application-id A` where `A` is `OFFER` (no `--status`): card `OFFER`; application unchanged except `kanbanCardId` (`status`, `notes`, interview fields, `updatedAt` byte-identical); no timeline event; no notification |
| KB-20 | Same for `A` = `HIRED`: card `HIRED`; application stays `HIRED`; timeline length unchanged (no new `OFFER_ACCEPTED`) |
| KB-21 | Same for `A` = `INTERVIEWING`: card `INTERVIEWING` (not `PHONE_SCREEN`); application unchanged |
| KB-22 | `create-job --application-id A --status PHONE_SCREEN` with `A` = `INTERVIEWING`: accepted; card `PHONE_SCREEN`; application still `INTERVIEWING`, otherwise unchanged |
| KB-23 | Inconsistent explicit status (`A` `INTERVIEWING` with `--status OFFER`; `A` `OFFER` with `--status APPLIED`; `A` `HIRED` with `--status OFFER`): exit 2; `data.json` byte-identical; application status never overwritten |
| KB-24 | `create-job --application-id A --notes "x"`: card notes `x`; application `notes` unchanged |
| KB-25 | `create-job --application-id A` performs backup rotation (`.bak.1` created from the pre-write file); standalone `create-job` does not |
| KB-26 | `create-job --application-id A` where `A` is `REJECTED`: card `REJECTED`; application unchanged |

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
| TL-09b | Time-only patch (`patch-app --interview-time`, stored date unchanged): new `INTERVIEW_SCHEDULED` event created; old event preserved |
| TL-10 | `patch-app --interview-date ""` clears date and time; NO timeline event created |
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
| TL-24 | `add-milestone` duplicate (same identity key) exits **2** with specific message; no event added |
| TL-25 | `export-timeline --format md` writes valid Markdown (output file mode 0600) |
| TL-26 | `export-timeline --output /path/../traversal` exits 2 |
| TL-27 | `export-timeline` includes deleted-application events with label |
| TL-28 | Schedule interview A, reschedule to B, then back to A: no third auto event is created because A's identity key already exists; the original A event remains in history |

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
| NT-11b | `mark-notification-read --id 1` on an already-read notification is idempotent: exits 0; `readAt` unchanged |
| NT-12 | Date-only boundary, `--within-hours 1`: with today `D`, interview on `D` included; `D+1` excluded |
| NT-13 | `--within-hours 23`: `D` included only; `D+1` excluded (even when injected clock is 23:30 local) |
| NT-14 | `--within-hours 24`: `D` and `D+1` included; `D+2` excluded |
| NT-15 | `--within-hours 48`: `D`, `D+1`, `D+2` included; `D+3` excluded |
| NT-16 | Past dates (yesterday, one week ago) are excluded for `--within-hours` 1, 23, 24, 48, and 168; a past interview with a time is excluded too |
| NT-17 | Day boundary uses the saved timezone: clock `2026-12-14T22:00Z`, interview `2026-12-15`, `--within-hours 1` → included for `Africa/Addis_Ababa` (local today = 12-15), excluded for `UTC` (local today = 12-14) |

### Preferences (PR)

| ID | Test |
|---|---|
| PR-01 | `get-preferences` returns default `en` / `UTC` after `init` |
| PR-02 | `set-preferences --language es` persists; returned by `get-preferences` |
| PR-03 | `set-preferences --timezone Africa/Addis_Ababa` persists correctly |
| PR-04 | `set-preferences --timezone Invalid/Zone` exits 2; preference unchanged |
| PR-05 | `set-preferences` without any flag exits 2 |
| PR-06 | Saved timezone unusable (hand-edited `Invalid/Zone`): `set-preferences --timezone UTC` succeeds (exit 0), stores `UTC`; `check-reminders` then works |
| PR-07 | Saved timezone unusable: `set-preferences --language es` succeeds; the unusable timezone value is left untouched (never silently rewritten to UTC) |
| PR-08 | Timezone database unavailable (stub): `set-preferences --timezone America/New_York` exits **1**, value not stored; `--timezone UTC` still succeeds |
| PR-09 | Database working: `--timezone Invalid/Zone`, `--timezone ""`, and a 65-character value each exit **2**, value not stored (invalid input = 2; contrast PR-08) |

### Timezone and reminders (TZ)

TZ-01 through TZ-09 are rows of the §14 timezone test table (with the
corrected TZ-04 and TZ-06 values; TZ-07, TZ-08 as clarified in v5). TZ-10 is
also from the §14 table but is assigned to **Phase 1** (nonexistent local
interview time — required when `create-app`/`update-app`/`patch-app` are
implemented; see §23 Phase 1 deliverables). The following are additional Phase 3
tests (TZ-11 onward):

| ID | Test |
|---|---|
| TZ-11 | `list-apps --upcoming-interviews` with invalid timezone exits 1 (not silently UTC) |
| TZ-12 | `check-reminders` correctly computes delta for Africa/Addis_Ababa using UTC arithmetic |
| TZ-13 | `check-reminders` date-only interview included with day-range check |
| TZ-14 | Nonexistent DST time `02:30` on spring-forward date detected via the full local date+time round trip (`roundtrip.replace(tzinfo=None) != naive`); exits 2 |
| TZ-15 | `stats` weekly activity correct for Africa/Addis_Ababa user at UTC midnight boundary |
| TZ-16 | Ambiguous DST time `01:30` on fall-back date (2026-11-01, America/New_York): warning printed; first occurrence (fold=0) used; command succeeds; no `--fold` flag exists |
| TZ-17 | Reminder across DST fall-back: America/New_York, now `2026-10-31T17:00Z`, interview `2026-11-01 11:00` (= 16:00Z, EST). Delta computed in UTC is exactly 23 h (naive wall-clock subtraction would give 22 h); included at `--within-hours 24` |
| TZ-18 | Round-trip validation: `01:30` on non-DST date passes (not ambiguous) |
| TZ-19 | Round-trip validation: `03:00` on spring-forward date (2026-03-08) passes (not in gap) |
| TZ-20 | **Date-shifting gap.** `Pacific/Apia`, `2011-12-30 10:00` exits 2 (the day was skipped; round trip returns `2011-12-31 10:00`, same time of day, different date). A time-of-day-only comparison would wrongly accept it |
| TZ-21 | Gap boundaries on `America/New_York` 2026-03-08: `01:59` accepted; `02:00` and `02:59` exit 2; `03:00` accepted |
| TZ-22 | In human-readable mode (without `--json`), rejection shape: exit 2, first stderr line is exactly `Error: The specified local interview time does not exist.`, `data.json` byte-identical |
| TZ-23 | Fold policy preserved: ambiguous `2026-11-01 01:30` (America/New_York) is **not** rejected by the round-trip check; stderr contains `Warning: 01:30 on 2026-11-01 is ambiguous in America/New_York.` followed by `Using the first occurrence (fold=0).`; UTC instant `05:30Z` |
| TZ-24 | UTC arithmetic unaffected: interview `2026-11-01 01:30` (= `05:30Z`), clock `2026-11-01T04:00Z` → delta 1.5 h; excluded at `--within-hours 1`, included at `--within-hours 2` |
| TZ-25 | `stats` with an unusable saved timezone exits 1 (not silently UTC) |
| TZ-26 | Writing a non-empty `--interview-time` with an unusable saved timezone exits 1, file unchanged; a date-only write still succeeds |
| TZ-27 | The two causes of an unusable saved timezone — hand-edited invalid value, and database unavailable (stub) — both give exit 1, an empty stdout, the same actionable message, and no UTC-based result, for `list-apps --upcoming-interviews` and `check-reminders` |

### Data path (DP)

| ID | Test |
|---|---|
| DP-01 | Neither `--data` nor `JT_DATA_FILE` supplied: exit 2 with the "no data file path configured" message; nothing is created in the working directory, its `job-tracker-data/`, or the temp directory |
| DP-02 | Relative `--data` (`data.json`, `./job-tracker-data/data.json`) exits 2; no file created |
| DP-03 | Relative `JT_DATA_FILE` exits 2; no file created |
| DP-04 | Precedence: `--data` wins over `JT_DATA_FILE`; only the `--data` file is touched |
| DP-05 | With `HOME` set to a temp dir, `--data ~/jt/data.json` resolves to `<tmp>/jt/data.json`; `init` prints the absolute resolved path and `--json` emits `dataPath` |
| DP-06 | `~otheruser/data.json`, `$HOME/data.json` (unexpanded variable), and an empty string each exit 2 |
| DP-07 | The same absolute path used from two different working directories addresses the same file (data written from cwd A is read from cwd B) |
| DP-08 | Non-`init` command, absolute path, file missing: exit 1; message names the exact path, states no other file was used, includes the "run `init` only for a new setup" warning; no file or directory created anywhere (before/after snapshots of cwd, parent, temp dir) |
| DP-09 | Mutating non-`init` command with a missing parent directory: exit 1; parent not created |
| DP-10 | `init` creates missing parent directories (mode `0700`) and `data.json` (mode `0600`) |
| DP-11 | `init` where a parent component is a regular file: exit 1; no file created at any other location |
| DP-12 | Configured path is a directory (and, where the OS allows, an unreadable file): exit 1, message names the path |
| DP-13 | Lock file, temp files, and `.bak.N` files are created only in the directory of the configured `data.json` |
| DP-14 | **Attachment path validator** (§13 Layer 1) tested with Windows-style paths via `PureWindowsPath` semantics: `C:\Users\alice\resume.pdf` accepted by `_has_traversal`; `C:\Users\..\etc\passwd` rejected; `C:data.json` (drive-relative) accepted by `_has_traversal` but separate length/extension checks apply. Note: this test validates the §13 attachment path validator, not the `--data` path validator; the `--data` validator on Linux would reject any Windows drive-letter path as non-absolute regardless. |

### Input validation (IV)

| ID | Test |
|---|---|
| IV-01 | `--company ""` exits 2 |
| IV-02 | `--company` 151-char string exits 2 |
| IV-03 | `--app-link "ftp://example.com"` exits 2 |
| IV-04 | `--interview-date 2026-13-01` exits 2 |
| IV-05 | `--interview-time 25:00` exits 2 |
| IV-06 | `create-app --interview-time 10:00` without `--interview-date` exits 2 (create-app rule; the patch-app time-only case is covered by AP-24/AP-25) |
| IV-07 | `--status PENDING` exits 2 for both app and kanban |
| IV-08 | `--data /path/../traversal` exits 2 |
| IV-09 | Invalid operation never partially modifies data.json (includes rejected time-only patch-app inside the lock) |
| IV-10 | `--status HIRED` valid for both app and kanban |

### Security and paths (SEC)

| ID | Test |
|---|---|
| SEC-01 | `--resume /home/user/../etc/passwd` rejected (POSIX traversal detected by `PurePosixPath`) |
| SEC-02 | `--resume C:\Users\..\etc\passwd` rejected (Windows traversal detected by `PureWindowsPath` even on Linux) |
| SEC-03 | `--image-url //server/share/file.png` rejected (UNC path) |
| SEC-04 | `--resume C:\Users\alice\resume.pdf` accepted (valid Windows drive-letter path; traversal check passes) |
| SEC-05 | `data.json` created with mode 0600 |
| SEC-06 | `data.json.lock` created with mode 0600 |
| SEC-07 | AST scan of production `jt.py` rejects calls to `eval`, `exec`, `__import__`, `importlib.import_module`, `os.system`, any `subprocess` API, and any `pickle` API (including imported aliases); test code may use `subprocess` for process-level tests |

### Agensi compatibility (AG)

| ID | Test | Type |
|---|---|---|
| AG-01 | `jt.py --help` exits 0 when run from temp file | Local execution |
| AG-02 | `jt.py create-app ...` succeeds from temp file with `--data` set to an absolute persistent path, from a working directory other than the data directory | Local execution |
| AG-03 | Data file exists after script process exits | Local execution |
| AG-04 | Data written at the configured absolute path in session 1 is present, unchanged (same `created` value), at the identical resolved path in session 2 in the Agensi environment | **Phase 0 experiment result only (§19); recorded, not an automated test, not re-run in Phase 4** |
| AG-05 | Write in session 2 is visible in session 3 at the same absolute path in the Agensi environment | **Phase 0 experiment result only (§19); recorded, not an automated test, not re-run in Phase 4** |
| AG-06 | `JT_DATA_FILE` env var accepted and used | Local execution |
| AG-07 | Every packaged Python script (`scripts/*.py` in the ZIP) is ≤ 20,480 bytes. Build fails if any script exceeds this hard delivery limit. | Build verification |
| AG-08 | AST-based import allowlist confirms no non-stdlib or sibling imports in production `jt.py` | Static analysis |

---

## 22. Agensi Packaging and Compatibility Checklist

| Requirement | Design decision | Status |
|---|---|---|
| One ZIP package | `job-tracker-standalone/` zipped | Verify at build time |
| Valid SKILL.md frontmatter | `name`, `description`, `summary`, `version`, `tags`, `keywords`, `use_cases` | Phase 5 |
| Text files only | No images, PDFs, JARs, `.class`, `.so`, `.dll`, `.exe` | ✅ Enforced by design |
| Scripts self-contained | All constants inline; no sibling imports at runtime | ✅ Enforced by design |
| Each packaged `.py` script ≤ 20,480 bytes (hard limit) | Development target: ≤ 18 KB. Measured at build time for every `.py` file in the ZIP. Build must fail if any file exceeds 20,480 bytes. | Verify at build time (AG-07) |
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
| SKILL.md documents file persistence assumption | Required in SKILL.md text; must state persistence is only as reliable as Agensi's filesystem, per the Phase 0 result | Phase 5 |
| SKILL.md does not describe reminders as automatic | Required | Phase 5 |
| SKILL.md documents absolute data path setup | Required: no default path; absolute path chosen once with the buyer and passed on every command; ask the buyer if unknown; never run `init` to recover from a missing file (§8 data path contract) | Phase 5 |
| SKILL.md reports the Phase 0 AG-04/AG-05 result | Required: states the recorded Phase 0 outcome; no unqualified persistence claim | Phase 5 |
| Filesystem persistence across Agensi sessions | **Unverified** — Phase 0 (§19) not yet run | ❌ Open / blocking |

### Open assumptions requiring verification

1. **Filesystem persistence across Agensi sessions.** This is the primary product
   risk. See §19 for the proof-of-concept test that must pass before Phase 1.
   Until it passes, no document may claim persistence is guaranteed.
2. **How the absolute data path is carried across Agensi sessions.** Confirm the
   agent can pass `--data` or environment variables (`JT_DATA_FILE`) when running
   the script from a temporary file, and record (Phase 0 carry-mechanism record,
   §19) how it retains the identical path string between genuinely separate
   sessions (environment variable, buyer-supplied instruction, or asking the buyer).
3. **Python in `Requires:`.** Confirm whether Python 3.10+ must be listed under
   `Requires:` as a standard runtime dependency.
4. **Windows `tzdata`.** If buyers may be on Windows without `tzdata`, the
   `Requires:` section may need to list it as conditional.
5. **Script size limit — resolved.** The 20,480-byte (20 KB) limit is a **hard delivery limit**, not a recommendation. This is now reflected in §4, §22, AG-07, Phase 4 deliverables, Phase 4 acceptance criteria, and §25. No further verification is required.

---

## 23. Implementation Phases

**Phase 0 must be completed before Phase 1 begins. Phase 1 is blocked until
the Agensi persistence experiment (§19) produces a "persistence confirmed" result.**
Listing the phases below is a plan, not authorization to implement them.

Test-group assignment (every defined test belongs to exactly one phase; Phase 4
re-runs **all automated tests of Phases 1–3**. AG-04 and AG-05 are recorded Phase 0
experiment results, not automated tests, and are never re-run):

| Test group | Defined IDs | Phase |
|---|---|---|
| AG-04, AG-05 | AG-04–05 (recorded experiment results) | 0 only |
| DL | DL-01–21 (including lettered variants DL-03b–c, DL-06b–f, DL-09b–d, DL-10b, DL-12b–d, DL-13b–c, DL-14b–e, DL-16b–c, DL-18b–h) | 1 |
| CA | CA-01–08 | 1 |
| AP | AP-01–42 (including AP-08b, lettered variants AP-24–28) | 1 |
| NT-01 | NT-01 (create-app `NEW_JOB` notification — Phase 1 deliverable) | 1 |
| TL-28 | TL-28 (A→B→A rescheduling duplicate prevention — tests Phase 1 identity-key) | 1 |
| DP | DP-01–14 | 1 |
| IV | IV-01–10 | 1 |
| SEC | SEC-01–07 | 1 |
| AG-01–03, AG-06 | local execution | 1 |
| SF | SF-01–14 | 2 |
| KB | KB-01–26 (including lettered variants KB-04b–g) | 2 |
| TL | TL-01–27 (including TL-09b; TL-28 is in Phase 1; NT-01 is in Phase 1) | 3 |
| ST | ST-01–06 | 3 |
| NT | NT-02–17 (including NT-11b; NT-01 is in Phase 1) | 3 |
| PR | PR-01–09 | 3 |
| TZ | TZ-01–09, TZ-11–27 (TZ-10 is Phase 1) | 3 |
| AG-07 | Script-size verification: every packaged `.py` script ≤ 20,480 bytes | 4 |
| AG-08 | AST-based standard-library import allowlist for production `jt.py` | 4 |

### Phase 0 — Agensi persistence experiment

Deliverables:
- Write and run the disposable `poc_persist.py` script described in §19.
- Complete all three sessions in the actual Agensi environment.
- Use one literal absolute path string, identical in all three sessions (§19); never `~` or a relative path.
- Record the carry-mechanism evidence (how the agent obtained the path in Sessions 2 and 3).
- Document the result in §19: "persistence confirmed" or "blocked" (path-inconsistent counts as blocked).
- Delete `poc_persist.py` and `poc_data.json` after the experiment.
- If blocked: halt and investigate alternative architectures before proceeding.
- **Sole owner of AG-04 and AG-05.** They are established by this experiment and
  recorded in §19; they are not automated tests and are **not** re-run in Phase 4.
- Current status stays **NOT YET RUN**, and Phase 1 stays **BLOCKED**, until the
  experiment has genuinely been run and its result recorded in §19.

### Phase 1 — Core data layer and application CRUD

Deliverables:
- `scripts/jt.py`: argument parser, `--data`/`JT_DATA_FILE` resolution per the §8 data
  path contract (absolute path required, `~` expansion, no default, no fallback, exit
  2 vs exit 1 split), `load`/`save`/`rotate_backups` (§12 partial-rotation semantics),
  file locking (`fcntl` + `msvcrt`, fail-closed on unsupported platform),
  shared `validate_bytes()` (12 checks),
  `init` (with `--confirm-overwrite`), `backup`,
  `restore` (read source once → validate those bytes → lock → raw backup of current
  using §12 rotation mechanism → atomic write of the same validated bytes → unlock; §8),
  `validate-data`,
  `create-app`, `get-app`, `list-apps` (no filters yet), `update-app`, `patch-app`
  (including the create/update/patch interview-time matrix of §8),
  `delete-app` (with `deletedApplication` flag on timeline/notifications)
- **DST nonexistent-time validation (§14) is a Phase 1 deliverable.** `create-app`,
  `update-app`, and `patch-app` must reject nonexistent local interview times before
  writing. This requires `load_user_tz()` from §14 (the same function used by Phase 3
  reminder/filter commands). A minimal version — loading the saved timezone per the
  3-step resolution in §14 — must be implemented in Phase 1. An unusable saved
  timezone when writing `--interview-time` exits 1; a nonexistent local time exits 2.
  This prevents Phase 1 from storing invalid data that Phase 3 would catch too late.
  Tests AP-38–42 and TZ-10 (from the §14 table) must pass in Phase 1.
- `validate_bytes()` check 7 handles deleted-application history for timeline AND
  notifications (valid when flagged and previously issued; orphaned Kanban cards
  are errors), shared by `restore` and `validate-data`
- `create-app --create-kanban-card` with status inheritance (§6), and the shared
  `apply_status_change(data, origin, ...)` with the application-originated path
  (card synchronized only when the status changes; one atomic write); the
  Kanban-originated path is added in Phase 2
- Core §7 event creation and identity-key duplicate prevention for application
  create/update/patch (required by AP-13, AP-21–23, AP-28, TL-28) and `NEW_JOB`
  notification creation on `create-app`
- Attachment path-safety validation per §13 (required by AP-18–20, SEC-01–04)
- `scripts/test_jt.py`: DL-01–21 (with lettered variants including DL-03b–c and DL-10b),
  CA-01–08, AP-01–42 (including AP-08b), NT-01, TL-28, DP-01–14, IV-01–10, SEC-01–07,
  AG-01–03, AG-06

### Phase 2 — Search, filtering, Kanban, and status model

Deliverables:
- `list-apps` with all filters including timezone-aware `--upcoming-interviews`
  (fail-closed: exit 1 on an unusable saved timezone, never a silent UTC fallback)
- Full status model: APPLIED / INTERVIEWING / OFFER / HIRED / REJECTED on applications
- Kanban commands with corrected HIRED sync, the Kanban-originated path of
  `apply_status_change` (§6 origin rule: `PHONE_SCREEN` card stays `PHONE_SCREEN`,
  application `INTERVIEWING`, no reverse sync, one atomic write), and
  `create-job --application-id` status inheritance with the explicit-status
  consistency check (exit 2) and backup rotation (§6, §8)
- Kanban display distinguishing scheduled vs unscheduled interviews, with the §16
  derived fields (`interviewScheduled`, `interviewDate`, `interviewTime`) and the
  explicit `false` / `null` / `null` output for unlinked cards
- Tests: SF-01–14, KB-01–26 (including KB-04b–g)

### Phase 3 — Timeline, stats, notifications, preferences

Deliverables:
- Verification of the timeline event rules per §7: INTERVIEWING status alone never
  creates INTERVIEW_SCHEDULED; OFFER/HIRED/REJECTED transitions create their lifecycle
  events; explicit interview scheduling or rescheduling (including time-only changes)
  creates INTERVIEW_SCHEDULED; unrelated field changes create no events; Kanban-driven
  status changes flow through the same rules
- Duplicate-prevention strategy (identity key check) applied to `add-milestone`
- `add-milestone` command (INTERVIEW_COMPLETED only; duplicates exit 2)
- `timeline`, `export-timeline`
- `stats` with HIRED count and scheduled/unscheduled split
- `check-reminders` (on-demand; fail-closed on unusable saved timezone, exit 1) with
  the §14 date-only boundary table (`0 <= days_ahead <= within_hours // 24`, unchanged)
- Full DST ambiguous-time and timezone error category implementation (§14): the
  `load_user_tz` / `validate_tz_argument` functions (a minimal `load_user_tz` was
  introduced in Phase 1 for the interview-time write guard; Phase 3 completes the
  full implementation including `validate_tz_argument` for `set-preferences`); the
  ambiguous-time fold=0 policy and warning; the complete timezone exit-code categories.
- `list-notifications`, `mark-notification-read` (with idempotency for already-read)
- `get-preferences`, `set-preferences` (exit 2 for invalid identifiers, exit 1 when the
  database is unavailable; `--language` and `--timezone UTC` work even when the saved
  timezone is unusable)
- Tests: TL-01–27 (including TL-09b; TL-28 is Phase 1; NT-01 is Phase 1), ST-01–06,
  NT-02–17 (including NT-11b), PR-01–09, TZ-01–09, TZ-11–27
  (TZ-10 is Phase 1 — it tests the nonexistent-time rejection built in Phase 1)

### Phase 4 — Validation hardening, security, full test pass

Deliverables:
- Complete input validation for all commands per §17
- Path traversal protection per §13
- Hardening and re-run of the DST validation delivered in Phase 1 and Phase 3
  (AP-38–42, TZ-10, TZ-14, TZ-16, TZ-18–23, TZ-26)
- Tests: full re-run of every **automated** test of Phases 1–3 (DL, CA, AP, DP, SF,
  KB, TL, ST, NT, PR, TZ, IV, SEC, AG-01–03, AG-06), plus AG-07, AG-08.
  AG-04 and AG-05 are **not** re-run: they are Phase 0 recorded results. Phase 4
  only confirms (documentary check) that §19 still contains the recorded Phase 0
  result.
- Full test suite: all tests pass
- Size check: every packaged `.py` script ≤ 20,480 bytes (AG-07 — hard delivery limit)
- Static analysis: AST-based standard-library import allowlist and AST-based
  forbidden-call scan (no eval/exec/__import__/importlib.import_module/os.system/subprocess/pickle in production jt.py)

### Phase 5 — Documentation and Agensi packaging

Deliverables:
- `SKILL.md` with complete frontmatter; agent instructions including:
  - Session-start `check-reminders` guidance
  - Data path setup: absolute path chosen once with the buyer, passed on every
    command, ask the buyer if unknown, never `init` to recover (§8 contract)
  - Backup-before-bulk-operation guidance
  - Clear statement that reminders are on-demand only
  - Recovery workflow
  - Filesystem persistence assumption documented (qualified by the Phase 0 result)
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
- [ ] One literal absolute path string used in all three sessions (no `~`, no relative path)
- [ ] Path resolves to the same absolute path across all three sessions and the `created` value is unchanged in Sessions 2 and 3. If the path is inconsistent or the `created` value differs, the result is **BLOCKED** — not "in progress". The experiment must be corrected and repeated using the same literal absolute path in every session before the result can change to **PERSISTENCE CONFIRMED**. Phase 1 must not begin while the result is blocked.
- [ ] Carry-mechanism evidence recorded (environment variable / buyer instruction / asked the buyer)
- [ ] Result documented in §19: "persistence confirmed" or "blocked" (replacing the "NOT YET RUN" status)
- [ ] AG-04 and AG-05 recorded in §19 (they are owned by Phase 0 and are not re-run later)
- [ ] `poc_persist.py` and `poc_data.json` deleted after experiment

### Phase 1

- [ ] Phase 0 result is "persistence confirmed"
- [ ] `init` creates `data.json` with all required top-level keys
- [ ] `init` with existing file exits 1 (not silently overwritten)
- [ ] `init --confirm-overwrite` acquires the shared lock, rotates a backup of the existing file using the §12 rotation mechanism, then atomically replaces it; backup failure leaves the original byte-identical
- [ ] `create-app` with all flags, then `get-app`, returns all fields unchanged
- [ ] `create-app --interview-time` without `--interview-date` exits 2
- [ ] `create-app --interview-date 2026-03-08 --interview-time 02:30` with timezone `America/New_York` exits 2 (nonexistent local time); no record created (AP-38)
- [ ] `create-app --interview-time 02:30 --interview-date 2026-03-08` with unusable saved timezone exits 1 (AP-42)
- [ ] `patch-app --interview-time` alone succeeds when the application has a stored interview date (and passes the DST check), and exits 2 when it does not
- [ ] `patch-app --notes "new"` does not modify `description` or `company`
- [ ] `update-app` without `--description` sets `description` to `""`
- [ ] `update-app --interview-date ""` exits 2 with message directing user to omit `--interview-date` (AP-08b)
- [ ] `delete-app --yes` removes record and linked kanban; timeline/notifications get `deletedApplication: true`
- [ ] `delete-app` without `--yes` exits 2 with message explaining consequence
- [ ] After `delete-app`, the deleted ID is never assigned to a new application
- [ ] Corrupt `data.json` → exit 1 with recovery instructions; original preserved
- [ ] `restore` with invalid backup file → exit 1 with specific validation failure; original unchanged
- [ ] `restore` reads the source once, validates those bytes, and writes exactly those bytes (DL-12b passes); source modified after validation does not change what is written
- [ ] `restore` backs up the current file raw (using §12 rotation mechanism) inside the lock and works when the current file is corrupt or missing (DL-12d)
- [ ] `validate-data` on clean file exits 0; on file with errors exits 1 with all problems listed; agrees with `restore` (DL-21)
- [ ] Write with locking stubbed as unavailable → exit 1 (not silently skipped)
- [ ] No `--data` and no `JT_DATA_FILE` → exit 2; relative path → exit 2; unavailable path → exit 1; no default path and no fallback to any other file (DP-01–14)
- [ ] `~` expansion works only for a leading `~`/`~/`; result must be absolute (DP-05, DP-06)
- [ ] Backup-rotation failure at any step leaves `data.json` unchanged and the sequence self-heals (DL-09b–d); no stronger guarantee is claimed
- [ ] `validate-data` and `restore` accept timeline and notification history for deleted applications, and reject orphaned Kanban cards and unflagged orphans (DL-18b–h, DL-21)
- [ ] `create-app --create-kanban-card` inherits status (OFFER/HIRED/INTERVIEWING/REJECTED) and creates no extra events (AP-32–36)
- [ ] Application-originated sync updates the card in one atomic write and leaves a consistent `PHONE_SCREEN` card alone (AP-29–31, AP-37)
- [ ] NT-01: `create-app` creates `NEW_JOB` notification
- [ ] TL-28: A→B→A rescheduling creates no third event (identity-key duplicate prevention)
- [ ] DL-01–21 (with lettered variants including DL-03b–c and DL-10b), AP-01–42 (including AP-08b), DP-01–14, IV-01–10, SEC-01–07, CA-01–08, AG-01–03, AG-06 all pass

### Phase 2

- [ ] `list-apps --status HIRED` returns only HIRED applications
- [ ] `list-apps --upcoming-interviews` UTC user at UTC 22:00 includes today's interview
- [ ] `list-apps --upcoming-interviews` EAT user at UTC 22:00 excludes 2026-12-14
- [ ] `list-apps --upcoming-interviews` with invalid configured timezone exits 1 (not silently UTC)
- [ ] `move-job --status HIRED` on linked app sets app status to `HIRED` (not `OFFER`)
- [ ] `move-job --status PHONE_SCREEN` sets linked app status to `INTERVIEWING` **and** the card stays `PHONE_SCREEN` (KB-04, KB-04b); no reverse overwrite; one atomic write (KB-04f)
- [ ] Kanban-originated changes never reverse-synchronize; application-originated changes update the card (KB-04c–e, KB-04g)
- [ ] `create-job --application-id` inherits `OFFER`/`HIRED`/`INTERVIEWING`/`REJECTED` from the existing application, never modifies it except `kanbanCardId` (and does not update `A.updatedAt`), writes no event or notification, rejects inconsistent explicit `--status` with exit 2 (KB-19–26)
- [ ] INTERVIEWING card with no interview date shows `interviewScheduled: false`, `interviewDate: null`, `interviewTime: null`
- [ ] INTERVIEWING card with interview date shows `interviewScheduled: true` and the date/time
- [ ] Unlinked card shows `interviewScheduled: false`, `interviewDate: null`, `interviewTime: null` in JSON and `Schedule: — (no linked application)` in human output; nothing is stored in `data.json` for these fields
- [ ] SF-01–14, KB-01–26 (including KB-04b–g) all pass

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
- [ ] `check-reminders` with an unusable saved timezone exits 1 (not silently UTC); `list-apps --upcoming-interviews` and `stats` likewise (TZ-08, TZ-25, TZ-27)
- [ ] `set-preferences --timezone Invalid/Zone` exits 2; with the timezone database unavailable exits 1; `--language` and `--timezone UTC` still work when the saved timezone is unusable (PR-04, PR-06–09)
- [ ] `check-reminders` excludes date-only interviews from exact-hour arithmetic but includes them using the §14 date-granular boundary table
- [ ] Date-only boundaries: `--within-hours` 1 and 23 → today only; 24 → today and tomorrow; 48 → today through two days ahead; past dates excluded (NT-12–17)
- [ ] DST: TZ-06 delta is exactly 28 h; TZ-17 delta is exactly 23 h (UTC arithmetic); nonexistent time (full date+time comparison, including the date-shifting `Pacific/Apia` case) exits 2; ambiguous time warns and uses fold=0 (TZ-20–24)
- [ ] `mark-notification-read` sets read=true and readAt; already-read notification is idempotent (NT-11b)
- [ ] `add-milestone --event-type INTERVIEW_SCHEDULED` exits 2 with message directing user to `patch-app --interview-date`
- [ ] `add-milestone --event-type INTERVIEW_COMPLETED` succeeds
- [ ] `add-milestone --event-type OFFER_ACCEPTED` exits 2 with message directing user to `patch-app --status HIRED`
- [ ] Duplicate `add-milestone` exits 2 (TL-24)
- [ ] TL-01–27 (including TL-09b), ST-01–06, NT-02–17 (including NT-11b), PR-01–09, TZ-01–09, TZ-11–27 all pass
  (TZ-10 is Phase 1 and is not re-required here)

### Phase 4

- [ ] All automated tests pass (all groups: DL, CA, AP, DP, SF, KB, TL, ST, NT, PR, TZ, IV, SEC, AG); AG-04/AG-05 are not re-run — §19 still shows the recorded Phase 0 result
- [ ] `git diff --check` on `jt.py` exits 0
- [ ] `wc -c scripts/*.py` confirms every packaged Python script is ≤ 20,480 bytes (AG-07 — hard delivery limit; Phase 4 fails if any script exceeds this)
- [ ] AST-based import scan passes: production `jt.py` imports only standard-library
  modules and no sibling/third-party modules (AG-08)
- [ ] AST-based forbidden-call scan passes: no `eval`, `exec`, `__import__`,
  `importlib.import_module`, `os.system`, `subprocess`, or `pickle` calls in production
  `jt.py` (SEC-07); test code is exempt
- [ ] IV-01–10, SEC-01–07 all pass
- [ ] DST validation re-verified (AP-38–42, TZ-10, TZ-14, TZ-16, TZ-18–23, TZ-26)

### Phase 5

- [ ] `SKILL.md` has valid YAML frontmatter containing all seven required fields: `name`, `description`, `summary`, `version`, `tags`, `keywords`, and `use_cases` (matches §22 checklist)
- [ ] `SKILL.md` instructs agent to run `check-reminders` at session start
- [ ] `SKILL.md` describes reminders as on-demand checks, not automatic notifications
- [ ] `SKILL.md` documents filesystem persistence requirement, consistent with the recorded Phase 0 result (no unqualified persistence guarantee)
- [ ] `SKILL.md` documents absolute data path setup (no default; pass the identical absolute path every command; ask the buyer if unknown; never `init` to recover)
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
- [ ] All automated tests pass; every test group (DL, CA, AP, DP, SF, KB, TL, ST, NT, PR, TZ, IV, SEC, AG) is assigned to a phase (§23) and passes; AG-04/AG-05 are Phase 0 recorded results (not automated, not re-run)
- [ ] `git diff --check` exits 0
- [ ] AST import allowlist confirms production `jt.py` imports only standard-library modules
- [ ] AST forbidden-call scan confirms no `subprocess`, `os.system`, `eval`, `exec`,
  `__import__`, `importlib.import_module`, or `pickle` calls in production `jt.py`
  (test suite may use subprocess)
- [ ] No hardcoded paths, secrets, or usernames

**Functional verification (own agent session):**
- [ ] `init` → `create-app` → `list-apps` → `get-app` → `patch-app` → `delete-app`
- [ ] `move-job --status HIRED` → app shows HIRED (not OFFER)
- [ ] `move-job --status PHONE_SCREEN` → app `INTERVIEWING`, card stays `PHONE_SCREEN`
- [ ] `create-job --application-id` for an `OFFER` / `HIRED` application → card `OFFER` / `HIRED`; application unchanged except `kanbanCardId` (and `updatedAt` not changed)
- [ ] `create-app --status HIRED --create-kanban-card` → card `HIRED`, one `OFFER_ACCEPTED`
- [ ] Commands run with an absolute `--data` path from a different working directory work on the same file; no path → exit 2; relative path → exit 2
- [ ] `create-app --interview-date 2026-03-08 --interview-time 02:30` with `America/New_York` timezone → exit 2
- [ ] `create-app --interview-date 2026-12-22 --interview-time 10:00` with `America/New_York` timezone → succeeds
- [ ] `check-reminders --within-hours 1/23/24/48` include the date-only dates in the §14 table
- [ ] Invalid `set-preferences --timezone` → exit 2; unusable saved timezone in reminders/upcoming filter → exit 1
- [ ] `patch-app --status INTERVIEWING` → no INTERVIEW_SCHEDULED event
- [ ] `patch-app --interview-date 2026-12-22 --interview-time 10:00` → INTERVIEW_SCHEDULED event
- [ ] Repeat same date/time → no duplicate event
- [ ] `patch-app --interview-time 11:00` (stored date present) → allowed; new event; on an application with no date → exit 2
- [ ] Unlinked Kanban card → `interviewScheduled: false`, `interviewDate: null`, `interviewTime: null`
- [ ] `export-timeline --format md` output is readable Markdown including deleted-app label (output file mode 0600)
- [ ] `stats` shows all 5 status counts accurately from actual createdAt timestamps
- [ ] `check-reminders` returns correct upcoming interview with explicit time calculation
- [ ] `validate-data` on clean file exits 0
- [ ] Corrupt `data.json` → exit 1 → `restore` → working (restore writes exactly the validated bytes)
- [ ] `--upcoming-interviews` with `Africa/Addis_Ababa` timezone correct at UTC midnight boundary
- [ ] `mark-notification-read` persists correctly; calling again on already-read notification is idempotent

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
