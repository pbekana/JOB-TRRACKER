# JOB-TRRACKER REST API Reference

Verified endpoints implemented in the JOB-TRRACKER Spring Boot backend
(`com.job_tracker.job.tracker`).

- **Default Base URL:** `http://localhost:8080` (configurable via `JOB_TRACKER_URL`)
- **Authentication:** JWT (`Authorization: Bearer <token>` or `HttpOnly` cookie `jt_token`)

---

## 1. Authentication & User Session (`LoginController`)

- **`POST /api/auth/register`** (alias `POST /signup`) — Public. Request: `{"email", "password"}` (password >= 8 chars). Returns `201 Created` `AuthResponse` (`token`, `tokenType`, `expiresInMs`, `user` without password) or `409 Conflict` on duplicate email.
- **`POST /api/auth/login`** (alias `POST /login`) — Public. Request: `{"email", "password"}`. Returns `200 OK` `AuthResponse` or `401 Unauthorized`.
- **`POST /api/auth/google`** (alias `POST /google-login`) — Public. Request: `{"idToken"}` (verified server-side against Google `tokeninfo` and `app.google.client-id`).
- **`POST /api/auth/logout`** — Clears `jt_token` cookie.
- **`GET /api/auth/me`** — Authenticated. Returns `UserResponse` (`id`, `email`, `authProvider`, `role`, `preferredLanguage`, `timezone`, `createdAt`). Password fields are never serialized.
- **`PUT /api/auth/preferences`** / **`PATCH /api/auth/preferences`** — Authenticated. Request `UserPreferencesRequest` (`preferredLanguage`: `en`|`es`, `timezone`: IANA `ZoneId` string max 64 chars). Returns updated `UserResponse`. Note: UI appearance/notification toggles (`darkMode`, `emailNotif`, `profileVisibility`) live in browser `localStorage` only and have no backend API.
- **`PUT /api/auth/password`** / **`DELETE /api/auth/account`** — Authenticated account self-service endpoints (intentionally excluded from the AI skill CLI).

---

## 2. Applications (`AppUserController`)

All endpoints require authentication and enforce `owner.id == currentUser.id` (`403 Forbidden` on cross-user ID access, `404 Not Found` if missing).

### `GET /api/applications`
Returns a paginated `PageResponse<ApplicationResponse>` scoped to the signed-in user.

- **Query parameters:** `company`, `jobTitle`, `status` (`APPLIED|INTERVIEWING|OFFER|REJECTED`), `interviewDate` (`YYYY-MM-DD`), `keyword`, `page` (default `0`), `size` (default `20`, max `100`), `sort` (`id|company|jobTitle|status|interviewDate|createdAt|updatedAt[,asc|desc]`).
- **Response (`200 OK`):** `content`, `page`, `size`, `totalElements`, `totalPages`, `first`, `last`.

### `GET /api/applications/{id}`
Returns a single `ApplicationResponse` (`id`, `company`, `jobTitle`, `description`, `resume`, `coverLetter`, `appLink`, `interviewDate`, `interviewTime`, `notes`, `status`, `kanbanCardId`, `kanbanStatus`, `createdAt`, `updatedAt`).

### `POST /api/applications`
Creates an `AppUser` record (and optionally a linked `1:1` `CompUser` Kanban card when `createKanbanCard: true`), records an `APPLICATION_SUBMITTED` (and `INTERVIEW_SCHEDULED` / status) timeline event, and creates/emits a user-scoped `NEW_JOB` notification. Returns `201 Created`.

### `PUT /api/applications/{id}` & `PATCH /api/applications/{id}`
Full replacement (`PUT`) or partial update (`PATCH`) of owned `AppUser` fields (including optional `interviewTime` in `HH:mm` format). Updating `status` or interview details automatically syncs linked Kanban card status, appends timeline events, and clears unread reminders if moved to `REJECTED`.

### `DELETE /api/applications/{id}`
Deletes the owned `AppUser` record and cascades deletion cleanly to any linked `CompUser` card (`204 No Content`).

---

## 3. Kanban Job Cards (`CompController`) & `AppUser` Relationship

`AppUser` (detailed job application) and `CompUser` (Kanban tracking card) have an optional `1:1` JPA relationship (`CompUser.application` -> `AppUser.kanbanCard`):
- Applications can exist without Kanban cards, and Kanban cards can exist standalone (`applicationId == null`).
- **`GET /api/jobs`** (optional `?status=...`) — Lists user's `JobCardResponse` records (`id`, `title`, `date`, `notes`, `imageUrl`, `status`, `applicationId`, `company`, `jobTitle`, `createdAt`, `updatedAt`).
- **`POST /api/jobs`** — Creates a Kanban card (`201 Created`), optionally linked to an owned `applicationId` (`409 Conflict` if that application already has a card). Standalone cards (`applicationId == null`) also emit a `NEW_JOB` notification.
- **`PUT /api/jobs/{id}`** & **`PATCH /api/jobs/{id}`** — Full replacement (`PUT`) or partial update (`PATCH`) of an owned Kanban card (`JobCardUpdateRequest`: `title`, `date`, `notes`, `imageUrl`, `status`). Updating `status` syncs any linked `AppUser` status and records timeline activity. Passing blank `imageUrl` resets it to `/images/default-company.png`.
- **`PATCH /api/jobs/{id}/status`** — Moves card across `APPLIED`, `PHONE_SCREEN`, `INTERVIEWING`, `OFFER`, `REJECTED`, `HIRED`. If linked to an `AppUser`, syncs `AppUser.status` (`PHONE_SCREEN` -> `INTERVIEWING`, `HIRED` -> `OFFER`).
- **`DELETE /api/jobs/{id}`** — Deletes only the Kanban card and unlinks any associated `AppUser` (`204 No Content`).

---

## 4. Dashboard Statistics

- **`GET /api/stats`** (`DashboardRestController`) — User-scoped `{"total", "applied", "interviewing", "offer", "rejected"}`.
- **`GET /api/dashboard`** (`DashboardController`) — User-scoped `{"totalApplications", "stages": {"applied", "interviewing", "offer", "rejected"}, "weeklyActivity": {"mon", "tue", "wed", "thu", "fri", "sat", "sun"}}`. `weeklyActivity` counts applications created Mon–Sun of the current week in the user's configured `timezone`.

---

## 5. File & Image Uploads & Protected Downloads

- **`GET /api/uploads/config`** — Returns `maxDocumentBytes` (default 10 MB), `maxImageBytes` (default 5 MB), `allowedDocumentExtensions` (`pdf`, `doc`, `docx`, `txt`, `rtf`), and `allowedImageExtensions` (`png`, `jpg`, `jpeg`, `gif`, `webp`).
- **`POST /api/uploads`** — Multipart `resume` / `coverLetter` documents; validates extension + magic bytes + size (`413 Payload Too Large` if exceeded); stores UUID filenames. Returns `{"resumePath", "coverLetterPath"}`.
- **`POST /api/images/upload`** — Multipart `file` image upload (`413` if oversized, `400` if invalid content/extension). Returns `FileUploadResponse`.
- **`DELETE /api/images/{id}`** — Deletes owned file metadata and disk file (`204 No Content`).
- **`GET /uploads/{fileName}`** / **`GET /api/uploads/{fileName}`** — Authenticated, owner-verified download with `X-Content-Type-Options: nosniff`.

---

## 6. Notifications (`NotificationController`)

- **`GET /api/notifications`** (optional `?unreadOnly=false|true`) — Authenticated. Returns `NotificationListResponse` (`unreadCount`, `notifications`), scoped to the signed-in user. Returns all unread items when `unreadOnly=true`, or the top 50 most recent items when `unreadOnly=false`. Covers `NEW_JOB`, `INTERVIEW_REMINDER_24H`, `INTERVIEW_REMINDER_1H`, and `INTERVIEW_REMINDER_NOW`.
- **`PATCH /api/notifications/{id}/read`** — Authenticated. Marks an owned notification as read (`403` on cross-user IDs). *(Not exposed as a CLI command; CLI notification support is read-only.)*
- **`POST /api/notifications/read-all`** — Authenticated. Marks all unread notifications for the signed-in user as read, returning `{"markedRead": <int>}`. *(Not exposed as a CLI command.)*
- **`GET /api/notifications/stream`** — Authenticated SSE stream scoped per `userId`.

---

## 7. Application Timeline & PDF Export (`TimelineController`)

- **`GET /api/timeline`** (optional `?q=...`, `?applicationId=...`) — Authenticated. Returns unpaginated `List<ApplicationTimelineGroupResponse>` (`applicationId`, `company`, `jobTitle`, `status`, `interviewDate`, `interviewTime`, `createdAt`, `events` of `TimelineEventResponse`), filtered by company, job title, event date, or owned application ID.
- **`POST /api/applications/{id}/events`** — Authenticated. Appends a milestone (`APPLICATION_SUBMITTED`, `INTERVIEW_SCHEDULED`, `INTERVIEW_COMPLETED`, `OFFER_RECEIVED`, `OFFER_ACCEPTED`, `APPLICATION_REJECTED`) to an owned application (`201 Created`, `409 Conflict` if duplicate milestone). *(Not exposed as a standalone CLI command; status milestones are created automatically via `create-app`/`update-app`/`patch-app`/`update-job`/`move-job`.)*
- **`GET /api/timeline/export/pdf`** (optional `?q=...`, `?applicationId=...`, `?lang=en|es` + `Accept-Language`) — Authenticated. Generates and downloads a localized OpenPDF document (`application/pdf`, `X-Content-Type-Options: nosniff`, `Cache-Control: no-store`, attachment `job-tracker-timeline.pdf`).

---

## 8. Non-Existent & Legacy Removed Endpoints

- No `Company` entity or `/api/companies` endpoint.
- No backend API for browser-local UI toggles (`darkMode`, `emailNotif`, `profileVisibility`, Cloud Sync).
- Legacy `/user/{email}` endpoints have been removed.
