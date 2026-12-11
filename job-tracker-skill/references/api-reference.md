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
- **`GET /api/auth/me`** — Authenticated. Returns `UserResponse` (`id`, `email`, `authProvider`, `role`, `createdAt`). Password fields are never serialized.
- **`PUT /api/auth/password`** / **`DELETE /api/auth/account`** — Authenticated account self-service endpoints (intentionally excluded from the AI skill CLI).

---

## 2. Applications (`AppUserController`)

All endpoints require authentication and enforce `owner.id == currentUser.id` (`403 Forbidden` on cross-user ID access, `404 Not Found` if missing).

### `GET /api/applications`
Returns a paginated `PageResponse<ApplicationResponse>` scoped to the signed-in user.

- **Query parameters:** `company`, `jobTitle`, `status` (`APPLIED|INTERVIEWING|OFFER|REJECTED`), `interviewDate` (`YYYY-MM-DD`), `keyword`, `page` (default `0`), `size` (default `20`, max `100`), `sort` (`id|company|jobTitle|status|interviewDate|createdAt|updatedAt[,asc|desc]`).
- **Response (`200 OK`):** `content`, `page`, `size`, `totalElements`, `totalPages`, `first`, `last`.

### `GET /api/applications/{id}`
Returns a single `ApplicationResponse` (`id`, `company`, `jobTitle`, `description`, `resume`, `coverLetter`, `appLink`, `interviewDate`, `notes`, `status`, `kanbanCardId`, `kanbanStatus`, `createdAt`, `updatedAt`).

### `POST /api/applications`
Creates an `AppUser` record (and optionally a linked `1:1` `CompUser` Kanban card when `createKanbanCard: true`), plus broadcasts a user-scoped SSE `new-job` event. Returns `201 Created`.

### `PUT /api/applications/{id}` & `PATCH /api/applications/{id}`
Full replacement (`PUT`) or partial update (`PATCH`) of owned `AppUser` fields. Updating `status` automatically syncs any linked `CompUser` Kanban card status.

### `DELETE /api/applications/{id}`
Deletes the owned `AppUser` record and cascades deletion cleanly to any linked `CompUser` card (`204 No Content`).

---

## 3. Kanban Job Cards (`CompController`) & `AppUser` Relationship

`AppUser` (detailed job application) and `CompUser` (Kanban tracking card) have an optional `1:1` JPA relationship (`CompUser.application` -> `AppUser.kanbanCard`):
- Applications can exist without Kanban cards, and Kanban cards can exist standalone (`applicationId == null`).
- **`GET /api/jobs`** (optional `?status=...`) — Lists user's `JobCardResponse` records (`id`, `title`, `date`, `notes`, `imageUrl`, `status`, `applicationId`, `company`, `jobTitle`, `createdAt`, `updatedAt`).
- **`POST /api/jobs`** — Creates a Kanban card (`201 Created`), optionally linked to an owned `applicationId` (`409 Conflict` if that application already has a card).
- **`PATCH /api/jobs/{id}/status`** — Moves card across `APPLIED`, `PHONE_SCREEN`, `INTERVIEWING`, `OFFER`, `REJECTED`, `HIRED`. If linked to an `AppUser`, syncs `AppUser.status` (`PHONE_SCREEN` -> `INTERVIEWING`, `HIRED` -> `OFFER`).
- **`DELETE /api/jobs/{id}`** — Deletes only the Kanban card and unlinks any associated `AppUser` (`204 No Content`).

---

## 4. Dashboard Statistics

- **`GET /api/stats`** (`DashboardRestController`) — User-scoped `{"total", "applied", "interviewing", "offer", "rejected"}`.
- **`GET /api/dashboard`** (`DashboardController`) — User-scoped `{"totalApplications", "stages": {"applied", "interviewing", "offer", "rejected"}}`.

---

## 5. File & Image Uploads & Protected Downloads

- **`GET /api/uploads/config`** — Returns `maxDocumentBytes` (default 10 MB), `maxImageBytes` (default 5 MB), `allowedDocumentExtensions` (`pdf`, `doc`, `docx`, `txt`, `rtf`), and `allowedImageExtensions` (`png`, `jpg`, `jpeg`, `gif`, `webp`).
- **`POST /api/uploads`** — Multipart `resume` / `coverLetter` documents; validates extension + magic bytes + size (`413 Payload Too Large` if exceeded); stores UUID filenames. Returns `{"resumePath", "coverLetterPath"}`.
- **`POST /api/images/upload`** — Multipart `file` image upload (`413` if oversized, `400` if invalid content/extension). Returns `FileUploadResponse`.
- **`DELETE /api/images/{id}`** — Deletes owned file metadata and disk file (`204 No Content`).
- **`GET /uploads/{fileName}`** / **`GET /api/uploads/{fileName}`** — Authenticated, owner-verified download with `X-Content-Type-Options: nosniff`.

---

## 6. Notifications (`NotificationController`)

- **`GET /api/notifications/stream`** — Authenticated SSE stream scoped per `userId`.

---

## 7. Non-Existent Endpoints

- No `Company` entity or `/api/companies` endpoint.
- No backend `/api/timeline` endpoint (`/Timeline` UI uses static client-side sample data).
- No `weeklyActivity` field in `GET /api/dashboard`.
- Legacy `/user/{email}` endpoints have been removed.
