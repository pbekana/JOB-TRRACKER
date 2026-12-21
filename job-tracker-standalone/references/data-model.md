# Data Model Documentation

**Job Tracker Standalone — JSON Schema v1**

Your data is stored as a JSON file with the following structure.

## Top-Level Structure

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

| Field | Type | Description |
|-------|------|-------------|
| `version` | integer | Schema version. Currently `1`. Reject files with `version > 1`. |
| `preferences` | object | User preferences (language, timezone). |
| `applications` | array | Job applications. |
| `kanban` | array | Kanban board cards. |
| `timeline` | array | Timeline events (read-only history). |
| `notifications` | array | Notifications. |
| `_meta` | object | Metadata: auto-increment counters and timestamps. |

---

## Preferences

```json
{
  "preferredLanguage": "en",
  "timezone": "UTC"
}
```

| Field | Type | Allowed Values | Default |
|-------|------|---|---|
| `preferredLanguage` | string | `"en"`, `"es"` | `"en"` |
| `timezone` | string | Any valid IANA ZoneId (e.g., `"America/New_York"`, `"Europe/London"`), ≤ 64 chars | `"UTC"` |

---

## Applications

```json
{
  "id": 1,
  "company": "Acme Corp",
  "jobTitle": "Backend Engineer",
  "description": "Microservices team, Spring Boot stack",
  "resume": "/path/to/resume.pdf",
  "coverLetter": "/path/to/acme-cover.pdf",
  "appLink": "https://jobs.acme.com/backend-123",
  "interviewDate": "2026-12-25",
  "interviewTime": "14:30",
  "notes": "Referred by Sarah. Salary negotiation expected.",
  "status": "INTERVIEWING",
  "kanbanCardId": 1,
  "createdAt": "2026-12-10T10:00:00Z",
  "updatedAt": "2026-12-15T09:30:00Z"
}
```

| Field | Type | Limit | Required | Notes |
|-------|------|-------|----------|-------|
| `id` | integer | auto-increment | auto | Never reused; never reset. |
| `company` | string | ≤ 150, non-blank | yes | Company hiring. |
| `jobTitle` | string | ≤ 150, non-blank | yes | Job title. |
| `description` | string | ≤ 50,000 | no | Job description, posting details, or notes about the role. |
| `resume` | string | ≤ 512 | no | Path to resume file (absolute or relative to data dir). Never validated to exist. |
| `coverLetter` | string | ≤ 512 | no | Path to cover letter file. Never validated to exist. |
| `appLink` | string | ≤ 1,024 | no | Link to job posting. Must start with `http://` or `https://`. |
| `interviewDate` | string | `YYYY-MM-DD` or `""` | no | Interview date. Empty string means no date set. |
| `interviewTime` | string | `HH:mm` 24h or `""` | no | Interview time. Empty string means no time set. **Invariant:** if non-empty, requires non-empty `interviewDate`. |
| `notes` | string | ≤ 20,000 | no | Personal notes (salary, follow-up details, etc.). |
| `status` | enum | `APPLIED \| INTERVIEWING \| OFFER \| HIRED \| REJECTED` | no | Application status. Default: `APPLIED` on creation. |
| `kanbanCardId` | integer or null | — | auto | ID of linked Kanban card, if any. Auto-set by `create-app --create-kanban-card` or `create-job --application-id`. |
| `createdAt` | ISO 8601 UTC | — | auto | Timestamp of creation (UTC). Set at creation; never changed. |
| `updatedAt` | ISO 8601 UTC | — | auto | Timestamp of last update (UTC). Updated whenever any field (except `createdAt`) is changed. **Link bookkeeping note:** setting `kanbanCardId` does NOT update `updatedAt`. |

### Status Transitions

No enforced transitions; any status can move to any other. However, typical flow:

```
APPLIED → INTERVIEWING → OFFER → HIRED
                     ↓
                  REJECTED
```

---

## Kanban Cards

```json
{
  "id": 1,
  "title": "Backend Engineer - Acme Corp",
  "date": "2026-12-10",
  "notes": "Added to pipeline. Phone screen completed.",
  "imageUrl": "/path/to/logo.png",
  "status": "INTERVIEWING",
  "applicationId": 1,
  "createdAt": "2026-12-10T10:00:00Z",
  "updatedAt": "2026-12-15T09:30:00Z"
}
```

| Field | Type | Limit | Required | Notes |
|-------|------|-------|----------|-------|
| `id` | integer | auto-increment | auto | Never reused. |
| `title` | string | ≤ 200, non-blank | yes | Card title. Auto-derived from linked app if not provided. |
| `date` | string | `YYYY-MM-DD` | no | Card date (e.g., date added to pipeline). Default: today's date. |
| `notes` | string | ≤ 20,000 | no | Kanban-specific notes (stage details, recruiter feedback, etc.). |
| `imageUrl` | string | ≤ 512 | no | Path to company logo or image. Can be a path or `http(s)://` URL. No `..` allowed in paths. Default: `/images/default-company.png`. |
| `status` | enum | `APPLIED \| PHONE_SCREEN \| INTERVIEWING \| OFFER \| REJECTED \| HIRED` | no | Kanban stage. Default: `APPLIED` on creation. |
| `applicationId` | integer or null | — | no | ID of linked application, if any. Auto-set by linking operations. |
| `createdAt` | ISO 8601 UTC | — | auto | Creation timestamp (UTC). |
| `updatedAt` | ISO 8601 UTC | — | auto | Last update timestamp (UTC). |

### Output Fields (Derived)

When listing or retrieving Kanban cards, the output may include derived fields computed at request time:

| Field | Type | Derived From |
|-------|------|---|
| `interviewScheduled` | boolean | Linked application's `interviewDate` ≠ `""` |
| `interviewDate` | string or null | Linked application's `interviewDate` |
| `interviewTime` | string or null | Linked application's `interviewTime` |

These fields are **never stored** in `data.json`. They are computed at output time for convenience.

---

## Timeline Events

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

| Field | Type | Allowed Values | Notes |
|-------|------|---|---|
| `id` | integer | auto-increment | Never reused. |
| `applicationId` | integer | — | ID of the application this event belongs to. NOT nulled when application is deleted. |
| `deletedApplication` | boolean | `true` or `false` | Set to `true` when the referenced application is deleted. Preserves history. |
| `eventType` | enum | `APPLICATION_SUBMITTED`, `INTERVIEW_SCHEDULED`, `INTERVIEW_COMPLETED`, `OFFER_RECEIVED`, `OFFER_ACCEPTED`, `APPLICATION_REJECTED` | Type of event. |
| `source` | enum | `"auto"`, `"manual"` | `"auto"` for system-generated; `"manual"` for user-created. |
| `title` | string | ≤ 200 | Event title. |
| `description` | string | ≤ 1,000 | Event details. |
| `eventDate` | string | `YYYY-MM-DD` or `""` | Date of the event (may differ from `occurredAt`). |
| `eventTime` | string or null | `HH:mm` or `null` | Time of the event. |
| `occurredAt` | ISO 8601 UTC | — | Timestamp when the event was recorded (UTC). |

### Event Creation Rules

Events are created automatically by user actions:

| Action | Event Type | Condition |
|--------|-----------|-----------|
| `create-app` | `APPLICATION_SUBMITTED` | Always |
| `create-app --interview-date <date>` | `INTERVIEW_SCHEDULED` | Only if date is non-empty |
| `create-app --status OFFER` | `OFFER_RECEIVED` | Only if status is OFFER at creation |
| `create-app --status HIRED` | `OFFER_ACCEPTED` | Only if status is HIRED at creation |
| `patch-app --status OFFER` | `OFFER_RECEIVED` | Only if status changes TO OFFER |
| `patch-app --status HIRED` | `OFFER_ACCEPTED` | Only if status changes TO HIRED |
| `patch-app --status REJECTED` | `APPLICATION_REJECTED` | Only if status changes TO REJECTED |

---

## Notifications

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

| Field | Type | Allowed Values | Notes |
|-------|------|---|---|
| `id` | integer | auto-increment | Never reused. |
| `type` | enum | `NEW_JOB`, `INTERVIEW_REMINDER_24H` | Notification type. |
| `applicationId` | integer | — | ID of the application. NOT nulled on deletion. |
| `deletedApplication` | boolean | — | Set to `true` when the app is deleted. |
| `kanbanCardId` | integer or null | — | Reserved for future use. |
| `title` | string | — | Notification title (usually job title). |
| `company` | string | — | Company name. |
| `message` | string | — | Notification message. |
| `createdAt` | ISO 8601 UTC | — | When the notification was created. |
| `read` | boolean | `true` or `false` | Whether the notification has been read. |
| `readAt` | ISO 8601 UTC or null | — | When the notification was marked as read. `null` if unread. |

### Notification Types

- `NEW_JOB`: Created when a new application is added.
- `INTERVIEW_REMINDER_24H`: Created when an interview date is 24 hours away (manual check only; not automatic).

---

## Metadata

```json
{
  "nextApplicationId": 2,
  "nextKanbanId": 2,
  "nextTimelineId": 3,
  "nextNotificationId": 2,
  "createdAt": "2026-12-10T10:00:00Z",
  "updatedAt": "2026-12-15T09:30:00Z"
}
```

| Field | Type | Notes |
|-------|------|-------|
| `nextApplicationId` | integer | Auto-increment counter for applications. Only increases. |
| `nextKanbanId` | integer | Auto-increment counter for Kanban cards. Only increases. |
| `nextTimelineId` | integer | Auto-increment counter for timeline events. Only increases. |
| `nextNotificationId` | integer | Auto-increment counter for notifications. Only increases. |
| `createdAt` | ISO 8601 UTC | Creation timestamp of the data file. |
| `updatedAt` | ISO 8601 UTC | Last update to the entire file. |

**Invariant:** Counters never reset and never reuse IDs, even after deletion.

---

## Validation Rules

### Field Length Limits

| Field | Max Length | Error Message |
|-------|-----------|---|
| `company` | 150 | "company: max 150 chars" |
| `jobTitle` | 150 | "jobTitle: max 150 chars" |
| `title` (Kanban) | 200 | "title: max 200 chars" |
| `description` | 50,000 | "description: max 50000 chars" |
| `resume` | 512 | "resume: max 512 chars" |
| `coverLetter` | 512 | "coverLetter: max 512 chars" |
| `appLink` | 1,024 | "appLink: max 1024 chars" |
| `imageUrl` | 512 | "imageUrl: max 512 chars" |
| `notes` (App) | 20,000 | "notes: max 20000 chars" |
| `notes` (Kanban) | 20,000 | "notes: max 20000 chars" |
| `timezone` | 64 | "timezone: max 64 chars" |

### Format Validation

| Field | Format | Example |
|-------|--------|---------|
| `interviewDate` | `YYYY-MM-DD` | `2026-12-25` |
| `interviewTime` | `HH:mm` 24h | `14:30` |
| `appLink` | URL | `https://jobs.acme.com/123` |

---

## Example Data File

```json
{
  "version": 1,
  "preferences": {
    "preferredLanguage": "en",
    "timezone": "America/New_York"
  },
  "applications": [
    {
      "id": 1,
      "company": "Acme Corp",
      "jobTitle": "Senior Backend Engineer",
      "description": "Microservices, Spring Boot, Kubernetes",
      "resume": "/home/user/resumes/resume-2026.pdf",
      "coverLetter": "",
      "appLink": "https://jobs.acme.com/backend-123",
      "interviewDate": "2026-12-25",
      "interviewTime": "14:30",
      "notes": "Referred by Sarah. Final round coming up.",
      "status": "INTERVIEWING",
      "kanbanCardId": 1,
      "createdAt": "2026-12-10T15:00:00Z",
      "updatedAt": "2026-12-20T10:00:00Z"
    }
  ],
  "kanban": [
    {
      "id": 1,
      "title": "Senior Backend Engineer - Acme",
      "date": "2026-12-10",
      "notes": "Phone screen: passed. Final loop scheduled.",
      "imageUrl": "/home/user/logos/acme.png",
      "status": "INTERVIEWING",
      "applicationId": 1,
      "createdAt": "2026-12-10T15:00:00Z",
      "updatedAt": "2026-12-20T10:00:00Z"
    }
  ],
  "timeline": [
    {
      "id": 1,
      "applicationId": 1,
      "deletedApplication": false,
      "eventType": "APPLICATION_SUBMITTED",
      "source": "auto",
      "title": "Application Submitted",
      "description": "Applied for Senior Backend Engineer at Acme Corp",
      "eventDate": "2026-12-10",
      "eventTime": null,
      "occurredAt": "2026-12-10T15:00:00Z"
    },
    {
      "id": 2,
      "applicationId": 1,
      "deletedApplication": false,
      "eventType": "INTERVIEW_SCHEDULED",
      "source": "auto",
      "title": "Interview Scheduled",
      "description": "Final loop interview scheduled",
      "eventDate": "2026-12-25",
      "eventTime": "14:30",
      "occurredAt": "2026-12-15T09:00:00Z"
    }
  ],
  "notifications": [
    {
      "id": 1,
      "type": "NEW_JOB",
      "applicationId": 1,
      "deletedApplication": false,
      "kanbanCardId": null,
      "title": "Senior Backend Engineer",
      "company": "Acme Corp",
      "message": "New application: Senior Backend Engineer at Acme Corp",
      "createdAt": "2026-12-10T15:00:00Z",
      "read": true,
      "readAt": "2026-12-10T16:00:00Z"
    }
  ],
  "_meta": {
    "nextApplicationId": 2,
    "nextKanbanId": 2,
    "nextTimelineId": 3,
    "nextNotificationId": 2,
    "createdAt": "2026-12-10T14:00:00Z",
    "updatedAt": "2026-12-20T10:00:00Z"
  }
}
```

---

## JSON Schema (Draft-07)

A complete JSON Schema (Draft-07) is available in `schemas/data.schema.json`.

Validate your `data.json` against the schema:

```bash
# Using `ajv` (npm install ajv-cli):
ajv validate -s schemas/data.schema.json -d data.json

# Or use the skill's built-in validator:
python3 jt.py --data data.json validate-data
```

---

**Last updated:** 21 December 2026  
**Version:** 1 (Phase 1)
