# Sample JOB-TRRACKER Agent Workflows

## 1. Authenticate Safely

```bash
# Option A: Sign in interactively (stores 0600 token in ~/.job-tracker/token)
python3 scripts/job_tracker_cli.py login --email user@example.com

# Option B: Use a pre-exported bearer token in environment
export JOB_TRACKER_TOKEN="<your-jwt>"
python3 scripts/job_tracker_cli.py whoami
```

## 2. Check User-Scoped Funnel Stats

```bash
python3 scripts/job_tracker_cli.py stats
python3 scripts/job_tracker_cli.py stats --source dashboard --json
```

## 3. Create, Search, Update & Delete Applications

```bash
# Create application with document upload + linked Kanban card
python3 scripts/job_tracker_cli.py create-app \
  --company "Acme Corp" \
  --job-title "Backend Engineer" \
  --description "Spring Boot and MySQL services" \
  --app-link "https://jobs.example.com/acme/backend" \
  --status APPLIED \
  --interview-date 2026-12-22 \
  --resume ./resume.pdf \
  --create-kanban-card

# Server-side search, filter, sort, and paginate
python3 scripts/job_tracker_cli.py list-apps \
  --status INTERVIEWING \
  --keyword "spring" \
  --page 0 \
  --size 10 \
  --sort company,asc

# Partial update via PATCH (syncs linked Kanban card)
python3 scripts/job_tracker_cli.py patch-app --id 1 --status INTERVIEWING --notes "Phone screen scheduled"

# Full update via PUT
python3 scripts/job_tracker_cli.py update-app \
  --id 1 \
  --company "Acme Corp" \
  --job-title "Senior Backend Engineer" \
  --status OFFER

# Delete application (cascades linked Kanban card; requires explicit user confirmation)
python3 scripts/job_tracker_cli.py delete-app --id 1 --yes
```

## 4. Manage Linked or Standalone Kanban Cards

```bash
# Link a new Kanban card to existing application #2
python3 scripts/job_tracker_cli.py create-job --application-id 2 --notes "Added to board"

# List cards or filter by status
python3 scripts/job_tracker_cli.py list-jobs --status APPLIED

# Move card (syncs linked AppUser status)
python3 scripts/job_tracker_cli.py move-job --id 1 --status PHONE_SCREEN

# Delete Kanban card (keeps AppUser record intact; requires explicit user confirmation)
python3 scripts/job_tracker_cli.py delete-job --id 1 --yes
```
