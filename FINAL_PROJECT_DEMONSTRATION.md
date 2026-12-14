# Job Tracker — Final Project Demonstration Guide

## A. Project Overview
Job Tracker is a multi-user web application and companion automation toolkit designed to organize every stage of a job search in one workspace.

- **Problem solved:** Job seekers often scatter applications, interview schedules, company research, uploaded resumes/cover letters, and follow-up milestones across spreadsheets and calendar reminders. Job Tracker centralizes application records, Kanban stage tracking, chronological activity timelines, PDF reporting, persistent interview/job notifications, and English/Spanish localization under per-user JWT authentication.
- **Intended users:** Individual job seekers managing active applications and interview pipelines across desktop and mobile browsers (with an optional standalone Agent Skill CLI `job-tracker/` for AI-assisted terminal workflows).

---

## B. Technology Stack
- **Backend:** Java 25 (compiled/tested with OpenJDK 27 targeting Java 25), Spring Boot 3.5.6 (`spring-boot-starter-web`, `spring-boot-starter-thymeleaf`, `spring-boot-starter-data-jpa`, `spring-boot-starter-security`, `spring-boot-starter-validation`)
- **Authentication & Security:** JWT (`io.jsonwebtoken:jjwt` 0.12.6) via `Authorization: Bearer` header and HttpOnly `JT_AUTH` cookie, BCrypt password hashing (`BCryptPasswordEncoder`), optional Google Identity Services token verification, strict per-user entity ownership enforcement (`403 Forbidden`), and `open-in-view=false` transaction boundaries
- **Database & Migrations:** MariaDB / MySQL with HikariCP connection pooling and Flyway (`V1__baseline_schema.sql`, `V2__security_relationships_and_columns.sql`, `V3__timeline_notifications_preferences.sql`)
- **PDF Generation:** OpenPDF (`com.github.librepdf:openpdf:2.0.3`)
- **Frontend:** Thymeleaf server-rendered templates, vanilla ES6+ JavaScript, centralized localization engine (`static/js/i18n.js`), responsive CSS (`static/css/common.css` + per-page stylesheets), Server-Sent Events (`EventSource`), and persistent dark-mode toggle
- **Testing & Companion CLI:** JUnit 5, Spring MockMvc, Mockito, Node.js translation/asset verification (`src/test/frontend/test_i18n_and_assets.js`), and Python 3.10+ standard-library CLI + `unittest` suite (`job-tracker/scripts/`)

---

## C. Main Features
1. **Dashboard (`/`):** Displays total applications, stage breakdown counts (`Applied`, `Interviewing`, `Offer`, `Rejected`), a timezone-aware weekly activity bar chart (`weeklyActivity` Monday–Sunday), and quick actions to add or view applications.
2. **Job Application Management (`/Applications`, `/api/applications`):** Supports creating, editing (`PUT`/`PATCH`), filtering, sorting, paginating, and deleting owned applications, uploading resumes/cover letters (`/uploads/...`), recording interview dates and `HH:mm` times, optionally auto-creating a linked Kanban card, and viewing the inline application activity timeline immediately after saving.
3. **Kanban Board (`/Companies`, `/api/jobs`):** Organizes cards across six stages (`APPLIED`, `PHONE_SCREEN`, `INTERVIEWING`, `OFFER`, `REJECTED`, `HIRED`) with drag-and-drop status movement synced back to linked applications, an **Update** modal on every card, live `blob:` image preview before saving, persistent device image upload (`/api/images/upload`), image replacement/removal (`/images/default-company.png`), and in-place single-card refresh without reloading the page.
4. **Application Activity Timeline (`/Timeline`, `/api/timeline`):** Automatically records real lifecycle events (`Application Submitted`, `Interview Scheduled`, `Interview Completed`, `Offer Received`, `Offer Accepted`, `Application Rejected`) as grouped vertical connected timelines with distinct SVG icons, explicit milestone buttons, and live keyword search across company, job title, status, and formatted English/Spanish dates.
5. **Standalone Timeline PDF Export (`/api/timeline/export/pdf`):** Separate **Export PDF** button on `/Timeline` generating an OpenPDF report (`job-tracker-timeline.pdf`) scoped strictly to the authenticated user's data and active search/language selection.
6. **Notifications & Scheduled Interview Reminders (`/api/notifications`, `/api/notifications/stream`):**
   - Deduplicated `NEW_JOB` notifications stored in MySQL (`notifications` table with unique `(user_id, dedup_key)` constraint), delivered in real time via SSE (`notification` / `new-job`) and recovered on page load or tab focus via REST polling.
   - Scheduled `InterviewReminderScheduler` (`ApplicationReadyEvent` startup recovery + `@Scheduled` 60-second scan) generating timezone-aware `~24h`, `<= 1h`, and starting-now reminders while skipping cancelled/`REJECTED` or deleted applications and clearing stale unread reminders when interviews are rescheduled or rejected.
7. **English & Spanish Localization + Preferences (`/Settings`, `/api/auth/preferences`):** Centralized `282`-key `en`/`es` translation dictionary (`i18n.js`) updating navigation, forms, buttons, modals, placeholders, statuses, notifications, empty states, and `Intl.DateTimeFormat` dates dynamically across every page, plus `MessageSource`-backed Spanish API/validation errors (`Accept-Language: es`) and database persistence of `preferredLanguage` and `timezone`.

---

## D. Live Demonstration Sequence

1. **Start the Application and Log In (`/Login`)**
   - *Action:* Start the Spring Boot server (`./mvnw spring-boot:run` or `java -jar target/job-tracker-0.0.1-SNAPSHOT.jar`), open `http://localhost:8080/Login`, and sign in or register an account.
   - *Observe:* The signed-in session banner displays the account email, account management tools unlock, and a bottom-right toast confirms authentication without overlapping the header or card controls.

2. **Introduce the Dashboard (`/`)**
   - *Action:* Navigate to `Dashboard`.
   - *Observe:* Clean responsive navigation bar (`Dashboard`, `Applications`, `Companies`, `Timeline`, `Settings`, notification bell, language toggle, profile menu), personalized greeting, total count, 4 stage counters, and weekly activity bar chart.

3. **Create a Job Application (`/Applications`)**
   - *Action:* Enter a company name, job title, status (`Interviewing`), future interview date and time (`HH:mm`), notes, check **Also create a linked Kanban card**, and click **Save Application**.
   - *Observe:* Save confirmation and real-time SSE `New Job` toast appear at bottom-right; the notification bell badge increments; the application appears in **Saved Applications**.

4. **Show Its Inline Activity Timeline (`/Applications`)**
   - *Action:* Scroll slightly below the form on **Applications** right after saving.
   - *Observe:* The **Application Activity Timeline** card automatically renders real persisted events (`Application Submitted` with today's date and `Interview Scheduled` with the scheduled date/time), with an **Open full Timeline** link.

5. **Update an Application Through the Kanban Board (`/Companies`)**
   - *Action:* Open `Companies` and drag the linked card across columns OR click **Update** on the card, change its title/notes/stage (e.g., to `Offer`), and save.
   - *Observe:* The affected card updates and moves to the target column in-place without reloading the page, and linked application status + timeline milestones stay synchronized in the database.

6. **Upload, Preview, Replace, and Remove a Company Image (`/Companies`)**
   - *Action:* Click **Update** on a Kanban card, choose an image file from disk (`PNG`/`JPG`/`GIF`/`WebP`), verify the live preview before saving, save and refresh the page; repeat to replace the image or click **Remove Image** and save.
   - *Observe:* Instant `blob:` preview prior to upload, persistent `/uploads/...` thumbnail surviving page reloads, and clean fallback to `/images/default-company.png` when removed.

7. **Demonstrate Notification Behavior (Header Bell & Drawer)**
   - *Action:* Click the header bell icon (`#jt-notif-btn`), inspect unread `New Job` notifications (`title`, `company`, added date, `View details` link), click **Mark read** or **Mark all read** while keeping the drawer open.
   - *Observe:* Unread count badge decrements immediately, read state persists across page refreshes, and confirmation toasts appear at the bottom-right without obscuring drawer controls.

8. **Show Interview Reminders & Scheduling (`/Applications` + Notification Drawer)**
   - *Action:* Review an application with an upcoming scheduled interview time; show in **Settings** how timezone selection controls reminder evaluation (`24h`, `1h`, starting now) and explain how the backend scheduler (`InterviewReminderScheduler`) recovers reminders even if the browser was closed.
   - *Observe:* Reminders show event title, company, localized scheduled date/time, and remaining time (`In ~24h` / `In X min` / `Starting now`), and are automatically cleared if the application is marked `Rejected` or rescheduled.

9. **Open Timeline and Search Activities (`/Timeline`)**
   - *Action:* Click **Timeline** in the top navigation bar, click `+ Interview Completed` on an interviewing application, then type a company name, role, or month/date in **Search by company, job title, or date**.
   - *Observe:* Clean vertical connected timeline matching the reference layout with distinct icons per event type, chronological dates, and live search filtering without fabricated history.

10. **Export Timeline as PDF (`/Timeline`)**
    - *Action:* Click the standalone **Export PDF** button at the top-right of the Timeline page.
    - *Observe:* `GET /api/timeline/export/pdf` downloads `job-tracker-timeline.pdf` containing the authenticated user's filtered timeline groups, event descriptions, and localized dates, while the bottom-right confirmation toast leaves the button unobstructed.

11. **Change Language to Spanish (`/Settings` & Header Toggle)**
    - *Action:* Open `Settings`, select **Spanish (`es`)** under Display Language and choose a timezone (or click **Use Browser Timezone**), then click **Save Settings**; visit `Dashboard`, `Applications`, `Companies`, `Timeline`, and open `Notificaciones`.
    - *Observe:* All navigation items, headings, form labels, placeholders, stage badges, empty states, notification entries, and `Intl.DateTimeFormat` dates update into Spanish (including localized backend validation messages).

12. **Verify Preference Persistence Across Refresh and Re-Login**
    - *Action:* Refresh the browser page (`F5`), then open the profile menu -> **Cerrar sesión** (Logout) and sign back in on `/Login`.
    - *Observe:* `/api/auth/login` returns `preferredLanguage: "es"` and the saved timezone; the interface remains in Spanish automatically across sessions and viewports (`1280×800`, `768×1024`, `375×812`).

---

## E. Testing Summary
- **Backend & SSR Automated Suite (`./mvnw test` against `job_app_test`):** `23/23` passed (`0` failures, `0` errors, `0` skipped) covering unit tests, auth/JWT/BCrypt/ownership, application CRUD/pagination/upload security, SSE/HikariCP pool stability, Timeline tracking/search/OpenPDF parsing, Kanban `PUT`/`PATCH` + image URL validation, New Job & timezone-aware reminder scheduling/dedup/cancellation, English/Spanish preference persistence & localized validation errors, and Thymeleaf SSR + static asset rendering across all routes.
- **Frontend Translation & Asset Suite (`node src/test/frontend/test_i18n_and_assets.js`):** Passed (`282` keys verified with 100% parity between `en` and `es`, `11` HTML templates checked for valid keys and static asset references, plus Node syntax checks across all JS files).
- **Standalone Agent Skill CLI Tests (`job-tracker/scripts/test_job_tracker_cli.py`):** `15/15` passed.
- **Database Migration (`job_app`):** Backed up pre-V3 database, applied Flyway `V3__timeline_notifications_preferences.sql` cleanly (`v2 -> v3`, `success = 1`), and verified preservation of existing users (`3`), applications (`3`), Kanban cards (`3`), and image metadata (`4`).
- **Live Browser Verification:** Verified on Desktop (`1280×800`), Tablet (`768×1024`), and Mobile (`375×812`) with `0` console errors, `0` horizontal document overflow, and bottom-positioned toasts clear of both the open notification drawer and **Export PDF** button.

---

## F. Known Limitations
1. **Free-text User Content & Pre-existing Notification Body:** UI labels, event titles, status pills, dates, PDF headings, and API validation errors localize to Spanish, whereas user-entered company names/notes and historical notification `message` strings saved in English remain in their stored text; localized display formatting uses structured `NotificationResponse` fields (`title`, `company`, `scheduledDate`, `scheduledTime`, `type`) in the UI.
2. **Legacy Unowned Database Rows:** Pre-V2 database rows with `user_id = NULL` are intentionally excluded from user-scoped REST queries and V3 timeline backfill to uphold multi-user ownership isolation.
3. **Tablet Notification Drawer Width Overlay:** On narrower viewports (`768px` and `375px`), opening the top-right Notification drawer intentionally overlays page content beneath the header (such as the Timeline **Export PDF** button while the drawer stays open) until dismissed; bottom-aligned toasts never overlap drawer controls.
4. **Cloud Sync & Email/Visibility Toggles:** The Cloud Sync switch on `/Login` and Email Notifications / Profile Visibility settings on `/Settings` remain UI/localStorage-level controls; persistence to MySQL covers `preferredLanguage`, `timezone`, applications, Kanban cards, uploaded files, timeline activities, and notifications.
5. **Default Interview Time Fallback:** When an application has an `interviewDate` without a specific `interviewTime`, `InterviewReminderScheduler` defaults to `09:00` in the user's configured timezone.
