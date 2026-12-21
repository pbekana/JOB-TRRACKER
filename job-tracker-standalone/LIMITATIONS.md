# Job Tracker Standalone — Limitations

**Phase 1 Implementation**

This document describes design trade-offs, known limitations, and features intentionally excluded from the standalone implementation.

## Limitations This Skill Has

### 1. No Background Interview Reminders

**What it means:** The skill does not automatically send you notifications at 24 hours before an interview, 1 hour before, or at interview time.

**What IS implemented:** An on-demand `check-reminders` command that detects upcoming interviews when you run it.

**Workaround:** Manually run `check-reminders` periodically to see upcoming interviews and decide to follow up. Set a recurring calendar reminder or cron job to run the command.

**Why:** Background reminders require a continuously running process that the Agensi model does not support. Each agent invocation is independent and time-limited.

### 2. No PDF Export

**What it means:** You cannot generate a formatted PDF report of your application timeline or status breakdown.

**Available:** Markdown export of timeline events (future phase).

**Why:** PDF generation requires Java (OpenPDF) or heavyweight libraries. The standalone skill uses Python stdlib only, and PDF libraries exceed the 20 KB size limit for Agensi-packaged scripts.

### 3. Single-User Model

**What it means:** The data file is not multi-user-aware. If two users access the same `data.json` file simultaneously from different machines, writes may conflict or data may be lost.

**Workaround:** Each user maintains their own data file at a unique path. Share read-only exports if needed, but do not share the same `data.json` file for simultaneous writes.

**Why:** Multi-user concurrency at the filesystem level requires distributed consensus, locking protocols, or a database — none of which fit the "zero backend" design.

### 4. File Locking Depends on Filesystem

**What it means:** File locking works on modern filesystems (ext4, NTFS, APFS) but may not work reliably on network shares, some cloud-synced folders (Dropbox, OneDrive), or exotic filesystems.

**Workaround:** Keep your data file on a local, modern filesystem (not Dropbox, iCloud, or SMB shares). Test on your system before relying on concurrent updates.

**Why:** Network filesystems often do not implement POSIX locking consistently.

### 5. Persistence Not Guaranteed Indefinitely

**What it means:** This skill works because Agensi's workspace persists for some duration. There is no guarantee your data file will exist forever — Agensi may clean up old workspaces, your machine may crash, or the file may be accidentally deleted.

**Phase 0 Evidence:** The Phase 0 test proved persistence across three consecutive sessions. It did NOT prove indefinite retention.

**Workaround:** Treat your `data.json` file like any other important file: back it up regularly (e.g., `cp data.json data.json.backup-$(date +%Y%m%d).json`). Store backups separately from your workspace.

**Why:** Persistence guarantees depend on external factors (Agensi retention policy, system reliability, user action) beyond the skill's control.

### 6. No Automatic Data Migration

**What it means:** If a future version of this skill uses a new schema (e.g., `version: 2`), older `data.json` files (version 1) will be rejected and not automatically migrated.

**Workaround:** Manually export your data to a standard format (CSV, JSON) and re-import into a newer version. The skill provides `validate-data` and `list-apps --json` to aid manual export.

**Why:** Auto-migration is error-prone and difficult to test across all possible data states. Manual migration gives you visibility and control.

### 7. No Encryption

**What it means:** Your `data.json` file is a plain-text JSON file. Anyone with read access to your filesystem can see all application details, notes, interview times, and paths to your resume.

**Workaround:** Protect your data file at the filesystem level:
  - File permissions: `chmod 600 data.json` (readable by owner only)
  - Filesystem encryption: Use LUKS, BitLocker, or FileVault
  - Directory permissions: `chmod 700` on the parent directory

**Why:** Encryption adds complexity and runtime overhead. The file already supports directory-level permissions (created with `0600`).

### 8. No Sensitive Data Validation

**What it means:** The skill does not check for passwords, API keys, or tokens in the `--notes` field. If you accidentally paste a secret there, it will be stored in plain text in your data file.

**Workaround:** Review notes before saving. Never paste secrets into application or job notes fields.

**Why:** Validating what constitutes a "secret" is brittle and unreliable. Prevention is simpler: be careful.

## Features Intentionally Out of Scope

### Not Included: Magic-Byte Upload Validation

The skill does not verify file types when recording paths to `--resume` or `--cover-letter`. It records whatever path you provide without checking if the file exists or is a valid PDF/DOCX.

**Workaround:** Verify files exist before providing paths: `ls -la /path/to/resume.pdf`.

### Not Included: Real-Time Notifications

Notifications are stored in the data file but not displayed in real time (no desktop notifications, no Slack/email integration).

### Not Included: Timezone DST Validation (Phase 1)

The skill stores timezone-aware dates in UTC but does not validate that an `interviewDate + interviewTime` combo exists in the saved timezone (i.e., no DST "gap" checking). This is deferred to Phase 2.

### Not Included: Automatic Kanban ↔ Application Sync

Changes to a Kanban card's status do NOT automatically update the linked application status (or vice versa) across separate skill invocations. Status is synced within a single command execution (e.g., moving a card updates the app in one write), but reads from the data file are "as-is" without active sync.

**Workaround:** Manually update the application status or use `patch-job` to move a card, which will trigger the sync.

## Design Trade-Offs

### Why No Backend Server?

Agensi's terms prohibit skills from depending on a continuously running server owned by the skill creator. This skill stores data locally to remain Agensi-compliant.

### Why Single File?

A single `data.json` simplifies deployment, testing, and backup. Multiple files would increase complexity and risk misalignment (e.g., timeline.json out of sync with apps.json).

### Why File Locking Instead of Write Conflict Detection?

Conflict detection requires timestamps, versioning, or operational transforms — complex and error-prone. File locking is simpler, more robust, and standard on modern filesystems.

### Why Max 20 KB?

Agensi packages scripts as temporary files. Large scripts slow distribution and execution. The 20 KB limit forces clean, focused implementations and prevents bloat.

### Why Absolute Data Paths Only?

Relative paths are fragile: they depend on the working directory at execution time. Absolute paths are explicit, reproducible, and prevent accidental data loss from typos like `--data ./data.json` when you meant `/home/user/jt/data.json`.

## Workarounds and Best Practices

### Prevent Accidental Deletion

Always use `--yes` on `delete-app` and `delete-job`. Without it, the commands refuse to run. Example:

```bash
# This fails:
python3 jt.py --data /path/data.json delete-app --id 1

# This succeeds:
python3 jt.py --data /path/data.json delete-app --id 1 --yes
```

### Backup Your Data

Create manual backups frequently:

```bash
# Daily backup
cp /path/data.json /path/data.json.backup-$(date +%Y%m%d).json

# Or use cron (every day at 2 AM):
# 0 2 * * * cp /home/user/jt/data.json /home/user/jt/backups/data.json.backup-$(date +\%Y\%m\%d).json
```

### Monitor File Size

If your data file grows very large (1000+ applications), operations may slow down. Consider archiving old applications to a separate file or exporting to CSV for external analysis.

### Validate Regularly

Run validation to catch corruption or inconsistencies:

```bash
python3 jt.py --data /path/data.json validate-data
```

### Avoid Concurrent Edits

Do not run two `jt.py` commands on the same `data.json` file simultaneously from different processes. File locking prevents most corruption, but it's still safer to serialize access.

```bash
# UNSAFE - runs in parallel:
python3 jt.py --data /path/data.json create-app ... &
python3 jt.py --data /path/data.json list-apps &

# SAFE - runs sequentially:
python3 jt.py --data /path/data.json create-app ...
python3 jt.py --data /path/data.json list-apps
```

## Comparison with the Backend Version

The backend (`job-tracker/`) includes features not in the standalone:

| Feature | Backend | Standalone |
|---------|---------|-----------|
| Multi-user support | ✓ | ✗ |
| REST API | ✓ | ✗ |
| MySQL persistence | ✓ | ✗ |
| PDF export | ✓ | ✗ |
| Background reminders | ✓ | ✗ |
| Email notifications | ✓ | ✗ |
| Linked Kanban images | ✓ (via upload) | ✗ (paths only) |
| Docker deployment | ✓ | ✗ |

## Future Phases

Future versions may address some limitations:

- **Phase 2:** DST validation, Markdown timeline export
- **Phase 3:** Optional cloud backup integration
- **Phase 4:** Optional encryption layer
- **Phase 5+:** Depends on user feedback and Agensi capabilities

## Questions?

For issues, feature requests, or clarifications, refer to:
- [SKILL.md](./SKILL.md) — Full CLI reference
- [references/data-model.md](./references/data-model.md) — JSON schema
- [references/security-and-limits.md](./references/security-and-limits.md) — Input validation rules

---

**Last updated:** 21 December 2026  
**Phase:** 1 (Core CRUD + Kanban sync)
