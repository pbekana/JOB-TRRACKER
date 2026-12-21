#!/usr/bin/env python3
"""
Job Tracker Standalone - Phase 1 Implementation
Standalone Python CLI for managing job applications with JSON persistence.
"""
import sys
import os
import json
import argparse
import tempfile
import shutil
import datetime
import time
from pathlib import Path

# Try to import locking libraries (platform-specific)
try:
    import fcntl
    HAS_FCNTL = True
except ImportError:
    HAS_FCNTL = False

try:
    import msvcrt
    HAS_MSVCRT = True
except ImportError:
    HAS_MSVCRT = False

# Constants
SCHEMA_VERSION = 1
MAX_BACKUPS = 3
FIELD_LIMITS = {
    "company": 150,
    "jobTitle": 150,
    "description": 50000,
    "resume": 512,
    "coverLetter": 512,
    "appLink": 1024,
    "notes": 20000,
    "title": 200,
    "imageUrl": 512,
    "eventTitle": 200,
    "eventDescription": 1000,
    "timezone": 64,
}

APP_STATUSES = ["APPLIED", "INTERVIEWING", "OFFER", "HIRED", "REJECTED"]
KANBAN_STATUSES = ["APPLIED", "PHONE_SCREEN", "INTERVIEWING", "OFFER", "REJECTED", "HIRED"]
EVENT_TYPES = ["APPLICATION_SUBMITTED", "INTERVIEW_SCHEDULED", "INTERVIEW_COMPLETED", 
               "OFFER_RECEIVED", "OFFER_ACCEPTED", "APPLICATION_REJECTED"]
NOTIFICATION_TYPES = ["NEW_JOB", "INTERVIEW_REMINDER_24H"]

# Mapping for Kanban to Application status
KANBAN_TO_APP_STATUS = {
    "APPLIED": "APPLIED",
    "PHONE_SCREEN": "INTERVIEWING",
    "INTERVIEWING": "INTERVIEWING",
    "OFFER": "OFFER",
    "REJECTED": "REJECTED",
    "HIRED": "HIRED",
}

# Mapping for Application to Kanban status
APP_TO_KANBAN_STATUS = {
    "APPLIED": "APPLIED",
    "INTERVIEWING": "INTERVIEWING",
    "OFFER": "OFFER",
    "HIRED": "HIRED",
    "REJECTED": "REJECTED",
}


def empty_data():
    """Create an empty data structure."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    return {
        "version": SCHEMA_VERSION,
        "preferences": {
            "preferredLanguage": "en",
            "timezone": "UTC",
        },
        "applications": [],
        "kanban": [],
        "timeline": [],
        "notifications": [],
        "_meta": {
            "nextApplicationId": 1,
            "nextKanbanId": 1,
            "nextTimelineId": 1,
            "nextNotificationId": 1,
            "createdAt": now,
            "updatedAt": now,
        },
    }


class FileLock:
    """Cross-platform file locking."""
    
    def __init__(self, path):
        self.path = path
        self.f = None
    
    def acquire(self):
        """Acquire lock."""
        try:
            self.f = open(self.path, 'w')
            if HAS_FCNTL:
                fcntl.flock(self.f.fileno(), fcntl.LOCK_EX)
            elif HAS_MSVCRT:
                msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                raise RuntimeError("File locking not available on this platform")
        except Exception as e:
            if self.f:
                self.f.close()
                self.f = None
            raise
    
    def release(self):
        """Release lock."""
        if self.f:
            try:
                if HAS_FCNTL:
                    fcntl.flock(self.f.fileno(), fcntl.LOCK_UN)
                elif HAS_MSVCRT:
                    msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
            except:
                pass
            finally:
                self.f.close()
                self.f = None
    
    def __enter__(self):
        self.acquire()
        return self
    
    def __exit__(self, *args):
        self.release()


def resolve_data_path(arg_path, env_var):
    """Resolve and validate data file path."""
    path = arg_path or os.environ.get(env_var, "")
    
    if not path:
        err_exit("Error: --data or JT_DATA_FILE environment variable required", 2)
    
    # Expand ~ but only as home directory
    if path.startswith("~"):
        path = os.path.expanduser(path)
    
    # Must be absolute
    if not os.path.isabs(path):
        err_exit(f"Error: data path must be absolute: {path}", 2)
    
    # No .. allowed
    if ".." in Path(path).parts:
        err_exit(f"Error: .. not allowed in path: {path}", 2)
    
    return os.path.abspath(path)


def err_exit(msg, code=1):
    """Print error and exit."""
    print(msg, file=sys.stderr)
    sys.exit(code)


def load_data(path):
    """Load and validate JSON data file."""
    if not os.path.exists(path):
        err_exit(f"Error: file not found: {path}", 1)
    
    try:
        with open(path, 'r') as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        err_exit(f"Error: invalid JSON: {e}", 1)
    except Exception as e:
        err_exit(f"Error: cannot read file: {e}", 1)
    
    if data.get("version") != SCHEMA_VERSION:
        err_exit(f"Error: unsupported schema version: {data.get('version')}", 2)
    
    return data


def save_data(path, data):
    """Atomically save data with fsync."""
    try:
        dir_path = os.path.dirname(path) or '.'
        
        # Write to temp file
        with tempfile.NamedTemporaryFile(
            mode='w',
            dir=dir_path,
            delete=False,
            prefix='.jt-',
            suffix='.tmp'
        ) as tmp:
            json.dump(data, tmp, indent=2)
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp_path = tmp.name
        
        # Atomic rename
        os.replace(tmp_path, path)
        
        # Sync directory
        try:
            dir_fd = os.open(dir_path, os.O_RDONLY)
            os.fsync(dir_fd)
            os.close(dir_fd)
        except:
            pass
    except Exception as e:
        err_exit(f"Error: failed to save data: {e}", 1)


def rotate_backups(path, max_backups=MAX_BACKUPS):
    """Rotate backup files, keeping max_backups copies."""
    dir_path = os.path.dirname(path) or '.'
    basename = os.path.basename(path)
    
    # Rotate existing backups
    for i in range(max_backups, 0, -1):
        old_name = f"{basename}.bak.{i}"
        old_path = os.path.join(dir_path, old_name)
        
        if i == max_backups and os.path.exists(old_path):
            try:
                os.unlink(old_path)
            except:
                pass
        elif os.path.exists(old_path):
            new_name = f"{basename}.bak.{i + 1}"
            new_path = os.path.join(dir_path, new_name)
            try:
                os.replace(old_path, new_path)
            except:
                pass
    
    # Create backup
    try:
        backup_path = os.path.join(dir_path, f"{basename}.bak.1")
        shutil.copy2(path, backup_path)
        os.chmod(backup_path, 0o600)
    except:
        pass


def validate_input(company, job_title, **kwargs):
    """Validate input fields."""
    errors = []
    
    if not company or len(company) > FIELD_LIMITS["company"]:
        errors.append(f"company: max {FIELD_LIMITS['company']} chars")
    
    if not job_title or len(job_title) > FIELD_LIMITS["jobTitle"]:
        errors.append(f"jobTitle: max {FIELD_LIMITS['jobTitle']} chars")
    
    for field, limit_key in [
        ("description", "description"),
        ("resume", "resume"),
        ("coverLetter", "coverLetter"),
        ("appLink", "appLink"),
    ]:
        value = kwargs.get(field, "")
        if value and len(value) > FIELD_LIMITS.get(limit_key, 10000):
            errors.append(f"{field}: max {FIELD_LIMITS[limit_key]} chars")
    
    app_link = kwargs.get("appLink", "")
    if app_link and not (app_link.startswith("http://") or app_link.startswith("https://")):
        errors.append("appLink: must start with http:// or https://")
    
    # Date validation
    interview_date = kwargs.get("interviewDate", "")
    if interview_date:
        try:
            datetime.datetime.strptime(interview_date, "%Y-%m-%d")
        except ValueError:
            errors.append("interviewDate: format YYYY-MM-DD")
    
    # Time validation
    interview_time = kwargs.get("interviewTime", "")
    if interview_time:
        try:
            datetime.datetime.strptime(interview_time, "%H:%M")
        except ValueError:
            errors.append("interviewTime: format HH:mm")
    
    # Time requires date
    if interview_time and not interview_date:
        errors.append("interviewTime: requires interviewDate")
    
    return errors


def cmd_init(data_path):
    """Initialize data file."""
    if os.path.exists(data_path):
        err_exit(f"Error: file already exists: {data_path}", 1)
    
    # Create directory if needed
    dir_path = os.path.dirname(data_path)
    if dir_path:
        os.makedirs(dir_path, exist_ok=True)
    
    # Create initial data
    with FileLock(data_path + ".lock"):
        save_data(data_path, empty_data())
    
    # Create lock file
    try:
        Path(data_path + ".lock").touch(mode=0o600, exist_ok=True)
    except:
        pass
    
    print(f"Initialized: {data_path}")


def cmd_create_app(data_path, company, job_title, **kwargs):
    """Create application."""
    # Validate
    errors = validate_input(company, job_title, **kwargs)
    if errors:
        err_exit(f"Error: {'; '.join(errors)}", 2)
    
    with FileLock(data_path + ".lock"):
        data = load_data(data_path)
        rotate_backups(data_path)
        
        # Create application
        app_id = data["_meta"]["nextApplicationId"]
        now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
        
        status = kwargs.get("status", "APPLIED")
        if status not in APP_STATUSES:
            err_exit(f"Error: invalid status: {status}", 2)
        
        app = {
            "id": app_id,
            "company": company,
            "jobTitle": job_title,
            "description": kwargs.get("description", ""),
            "resume": kwargs.get("resume", ""),
            "coverLetter": kwargs.get("coverLetter", ""),
            "appLink": kwargs.get("appLink", ""),
            "interviewDate": kwargs.get("interviewDate", ""),
            "interviewTime": kwargs.get("interviewTime", ""),
            "notes": kwargs.get("notes", ""),
            "status": status,
            "kanbanCardId": None,
            "createdAt": now,
            "updatedAt": now,
        }
        
        data["applications"].append(app)
        data["_meta"]["nextApplicationId"] += 1
        data["_meta"]["updatedAt"] = now
        
        # Create timeline event
        timeline_event = {
            "id": data["_meta"]["nextTimelineId"],
            "applicationId": app_id,
            "deletedApplication": False,
            "eventType": "APPLICATION_SUBMITTED",
            "source": "auto",
            "title": "Application Submitted",
            "description": f"Applied for {job_title} at {company}",
            "eventDate": kwargs.get("interviewDate", ""),
            "eventTime": None,
            "occurredAt": now,
        }
        data["timeline"].append(timeline_event)
        data["_meta"]["nextTimelineId"] += 1
        
        # Create notification
        notification = {
            "id": data["_meta"]["nextNotificationId"],
            "type": "NEW_JOB",
            "applicationId": app_id,
            "deletedApplication": False,
            "kanbanCardId": None,
            "title": job_title,
            "company": company,
            "message": f"New application: {job_title} at {company}",
            "createdAt": now,
            "read": False,
            "readAt": None,
        }
        data["notifications"].append(notification)
        data["_meta"]["nextNotificationId"] += 1
        
        # Create linked Kanban card if requested
        if kwargs.get("create_kanban_card"):
            kanban_id = data["_meta"]["nextKanbanId"]
            kanban_status = APP_TO_KANBAN_STATUS.get(status, "APPLIED")
            
            card = {
                "id": kanban_id,
                "title": f"{job_title} - {company}",
                "date": datetime.date.today().isoformat(),
                "notes": "",
                "imageUrl": "/images/default-company.png",
                "status": kanban_status,
                "applicationId": app_id,
                "createdAt": now,
                "updatedAt": now,
            }
            data["kanban"].append(card)
            app["kanbanCardId"] = kanban_id
            data["_meta"]["nextKanbanId"] += 1
        
        save_data(data_path, data)
    
    print(f"Created application {app_id}: {job_title} at {company}")


def cmd_list_apps(data_path, **kwargs):
    """List applications."""
    data = load_data(data_path)
    apps = data.get("applications", [])
    
    # Apply filters (case-insensitive)
    if kwargs.get("status"):
        apps = [a for a in apps if a.get("status") == kwargs["status"]]
    
    if kwargs.get("company"):
        company_filter = kwargs["company"].lower()
        apps = [a for a in apps if company_filter in a.get("company", "").lower()]
    
    if kwargs.get("job_title"):
        title_filter = kwargs["job_title"].lower()
        apps = [a for a in apps if title_filter in a.get("jobTitle", "").lower()]
    
    # Pagination
    page = kwargs.get("page", 0)
    size = kwargs.get("size", 20)
    start = page * size
    end = start + size
    
    paginated = apps[start:end]
    
    if kwargs.get("json"):
        print(json.dumps({"apps": paginated, "total": len(apps)}, indent=2))
    else:
        print(f"Applications ({len(paginated)} of {len(apps)}):")
        for app in paginated:
            print(f"  {app['id']}: {app['jobTitle']} at {app['company']} ({app['status']})")


def cmd_get_app(data_path, app_id):
    """Get single application."""
    data = load_data(data_path)
    app = next((a for a in data["applications"] if a["id"] == app_id), None)
    
    if not app:
        err_exit(f"Error: application not found: {app_id}", 1)
    
    print(json.dumps(app, indent=2))


def cmd_patch_app(data_path, app_id, **kwargs):
    """Partially update application."""
    with FileLock(data_path + ".lock"):
        data = load_data(data_path)
        rotate_backups(data_path)
        
        app = next((a for a in data["applications"] if a["id"] == app_id), None)
        if not app:
            err_exit(f"Error: application not found: {app_id}", 1)
        
        # Update fields
        now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
        changed = False
        
        for field in ["company", "jobTitle", "description", "resume", "coverLetter", 
                      "appLink", "interviewDate", "interviewTime", "notes", "status"]:
            if field in kwargs and kwargs[field] is not None:
                old_val = app.get(field)
                new_val = kwargs[field]
                if old_val != new_val:
                    app[field] = new_val
                    changed = True
        
        if changed:
            app["updatedAt"] = now
        
        save_data(data_path, data)
    
    print(f"Updated application {app_id}")


def cmd_delete_app(data_path, app_id, confirm=False):
    """Delete application."""
    if not confirm:
        err_exit("Error: --yes required to delete", 2)
    
    with FileLock(data_path + ".lock"):
        data = load_data(data_path)
        rotate_backups(data_path)
        
        app = next((a for a in data["applications"] if a["id"] == app_id), None)
        if not app:
            err_exit(f"Error: application not found: {app_id}", 1)
        
        data["applications"].remove(app)
        
        # Mark timeline events as deleted application
        for event in data.get("timeline", []):
            if event.get("applicationId") == app_id:
                event["deletedApplication"] = True
        
        # Mark notifications as deleted application
        for notif in data.get("notifications", []):
            if notif.get("applicationId") == app_id:
                notif["deletedApplication"] = True
        
        save_data(data_path, data)
    
    print(f"Deleted application {app_id}")


def cmd_create_job(data_path, **kwargs):
    """Create Kanban job card."""
    with FileLock(data_path + ".lock"):
        data = load_data(data_path)
        rotate_backups(data_path)
        
        now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
        kanban_id = data["_meta"]["nextKanbanId"]
        
        title = kwargs.get("title", "")
        status = kwargs.get("status", "APPLIED")
        app_id = kwargs.get("application_id")
        
        # Validate status
        if status not in KANBAN_STATUSES:
            err_exit(f"Error: invalid status: {status}", 2)
        
        # If linked to app, get title from app
        if app_id:
            app = next((a for a in data["applications"] if a["id"] == app_id), None)
            if not app:
                err_exit(f"Error: application not found: {app_id}", 1)
            if not title:
                title = f"{app['jobTitle']} - {app['company']}"
        
        if not title:
            err_exit("Error: title required", 2)
        
        card = {
            "id": kanban_id,
            "title": title,
            "date": kwargs.get("date", datetime.date.today().isoformat()),
            "notes": kwargs.get("notes", ""),
            "imageUrl": kwargs.get("imageUrl", "/images/default-company.png"),
            "status": status,
            "applicationId": app_id,
            "createdAt": now,
            "updatedAt": now,
        }
        
        data["kanban"].append(card)
        data["_meta"]["nextKanbanId"] += 1
        
        # Link to app if provided
        if app_id:
            app["kanbanCardId"] = kanban_id
        
        save_data(data_path, data)
    
    print(f"Created Kanban card {kanban_id}: {title}")


def cmd_list_jobs(data_path, **kwargs):
    """List Kanban jobs."""
    data = load_data(data_path)
    jobs = data.get("kanban", [])
    
    if kwargs.get("status"):
        jobs = [j for j in jobs if j.get("status") == kwargs["status"]]
    
    if kwargs.get("json"):
        print(json.dumps({"jobs": jobs, "total": len(jobs)}, indent=2))
    else:
        print(f"Kanban cards ({len(jobs)}):")
        for job in jobs:
            print(f"  {job['id']}: {job['title']} ({job['status']})")


def cmd_patch_job(data_path, job_id, **kwargs):
    """Partially update Kanban job."""
    with FileLock(data_path + ".lock"):
        data = load_data(data_path)
        rotate_backups(data_path)
        
        job = next((j for j in data["kanban"] if j["id"] == job_id), None)
        if not job:
            err_exit(f"Error: job not found: {job_id}", 1)
        
        # Update fields
        now = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
        changed = False
        
        for field in ["title", "date", "notes", "status", "imageUrl"]:
            if field in kwargs and kwargs[field] is not None:
                old_val = job.get(field)
                new_val = kwargs[field]
                if old_val != new_val:
                    job[field] = new_val
                    changed = True
        
        if changed:
            job["updatedAt"] = now
        
        save_data(data_path, data)
    
    print(f"Updated Kanban card {job_id}")


def cmd_delete_job(data_path, job_id, confirm=False):
    """Delete Kanban job."""
    if not confirm:
        err_exit("Error: --yes required to delete", 2)
    
    with FileLock(data_path + ".lock"):
        data = load_data(data_path)
        rotate_backups(data_path)
        
        job = next((j for j in data["kanban"] if j["id"] == job_id), None)
        if not job:
            err_exit(f"Error: job not found: {job_id}", 1)
        
        data["kanban"].remove(job)
        
        # Unlink from app if linked
        if job.get("applicationId"):
            app = next((a for a in data["applications"] if a["id"] == job["applicationId"]), None)
            if app:
                app["kanbanCardId"] = None
        
        save_data(data_path, data)
    
    print(f"Deleted Kanban card {job_id}")


def cmd_stats(data_path, **kwargs):
    """Display statistics."""
    data = load_data(data_path)
    apps = data.get("applications", [])
    
    total = len(apps)
    by_status = {status: len([a for a in apps if a.get("status") == status]) for status in APP_STATUSES}
    
    if kwargs.get("json"):
        print(json.dumps({
            "total": total,
            "byStatus": by_status,
        }, indent=2))
    else:
        print("Application Statistics:")
        print(f"  Total: {total}")
        for status in APP_STATUSES:
            count = by_status.get(status, 0)
            print(f"    {status}: {count}")


def cmd_export_json(data_path, output_path=None):
    """Export data as JSON."""
    data = load_data(data_path)
    
    if output_path:
        try:
            with open(output_path, 'w') as f:
                json.dump(data, f, indent=2)
            print(f"Exported to {output_path}")
        except Exception as e:
            err_exit(f"Error: failed to write export: {e}", 1)
    else:
        print(json.dumps(data, indent=2))


def cmd_export_csv(data_path, output_path):
    """Export applications as CSV."""
    if not output_path:
        err_exit("Error: --output required for CSV export", 2)
    
    import csv
    data = load_data(data_path)
    apps = data.get("applications", [])
    
    try:
        with open(output_path, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=[
                'id', 'company', 'jobTitle', 'status', 'interviewDate', 'interviewTime',
                'appLink', 'notes', 'createdAt', 'updatedAt'
            ])
            writer.writeheader()
            for app in apps:
                writer.writerow({
                    'id': app.get('id'),
                    'company': app.get('company'),
                    'jobTitle': app.get('jobTitle'),
                    'status': app.get('status'),
                    'interviewDate': app.get('interviewDate'),
                    'interviewTime': app.get('interviewTime'),
                    'appLink': app.get('appLink'),
                    'notes': app.get('notes'),
                    'createdAt': app.get('createdAt'),
                    'updatedAt': app.get('updatedAt'),
                })
        print(f"Exported {len(apps)} applications to {output_path}")
    except Exception as e:
        err_exit(f"Error: failed to write CSV: {e}", 1)


def cmd_check_reminders(data_path, **kwargs):
    """Check for upcoming interviews and overdue follow-ups."""
    data = load_data(data_path)
    apps = data.get("applications", [])
    
    today = datetime.date.today()
    today_str = today.isoformat()
    reminders = []
    
    for app in apps:
        interview_date = app.get("interviewDate", "")
        if interview_date:
            try:
                interview_dt = datetime.datetime.strptime(interview_date, "%Y-%m-%d").date()
                days_until = (interview_dt - today).days
                
                if days_until == 0:
                    reminders.append({
                        "type": "interview_today",
                        "appId": app["id"],
                        "company": app["company"],
                        "jobTitle": app["jobTitle"],
                        "time": app.get("interviewTime", "TBD"),
                        "message": f"Interview today at {app.get('interviewTime', 'TBD')} - {app['jobTitle']} at {app['company']}"
                    })
                elif 0 < days_until <= 1:
                    reminders.append({
                        "type": "interview_tomorrow",
                        "appId": app["id"],
                        "company": app["company"],
                        "jobTitle": app["jobTitle"],
                        "daysUntil": days_until,
                        "message": f"Interview tomorrow - {app['jobTitle']} at {app['company']}"
                    })
                elif 1 < days_until <= 7:
                    reminders.append({
                        "type": "interview_upcoming",
                        "appId": app["id"],
                        "company": app["company"],
                        "jobTitle": app["jobTitle"],
                        "daysUntil": days_until,
                        "message": f"Interview in {days_until} days - {app['jobTitle']} at {app['company']}"
                    })
            except ValueError:
                pass
    
    if kwargs.get("json"):
        print(json.dumps({"reminders": reminders, "total": len(reminders)}, indent=2))
    else:
        if reminders:
            print(f"Reminders ({len(reminders)}):")
            for r in reminders:
                print(f"  - {r['message']}")
        else:
            print("No upcoming reminders")


def cmd_validate_data(data_path):
    """Validate data integrity."""
    data = load_data(data_path)
    errors = []
    
    # Check version
    if data.get("version") != SCHEMA_VERSION:
        errors.append(f"Invalid version: {data.get('version')}")
    
    # Check applications
    app_ids = set()
    for app in data.get("applications", []):
        if app["id"] in app_ids:
            errors.append(f"Duplicate application ID: {app['id']}")
        app_ids.add(app["id"])
        
        if app.get("status") not in APP_STATUSES:
            errors.append(f"Invalid application status: {app.get('status')}")
    
    # Check kanban
    job_ids = set()
    for job in data.get("kanban", []):
        if job["id"] in job_ids:
            errors.append(f"Duplicate job ID: {job['id']}")
        job_ids.add(job["id"])
        
        if job.get("status") not in KANBAN_STATUSES:
            errors.append(f"Invalid kanban status: {job.get('status')}")
    
    if errors:
        print("Validation errors found:")
        for error in errors:
            print(f"  - {error}")
        sys.exit(1)
    else:
        print("Data validation passed")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Job Tracker Standalone")
    parser.add_argument("--data", help="Data file path")
    
    subparsers = parser.add_subparsers(dest="command", help="Command")
    
    # init
    p_init = subparsers.add_parser("init", help="Initialize data file")
    
    # create-app
    p_create_app = subparsers.add_parser("create-app", help="Create application")
    p_create_app.add_argument("--company", required=True)
    p_create_app.add_argument("--job-title", required=True)
    p_create_app.add_argument("--description")
    p_create_app.add_argument("--resume")
    p_create_app.add_argument("--cover-letter")
    p_create_app.add_argument("--app-link")
    p_create_app.add_argument("--interview-date")
    p_create_app.add_argument("--interview-time")
    p_create_app.add_argument("--notes")
    p_create_app.add_argument("--status", default="APPLIED")
    p_create_app.add_argument("--create-kanban-card", action="store_true")
    
    # list-apps
    p_list_apps = subparsers.add_parser("list-apps", help="List applications")
    p_list_apps.add_argument("--status")
    p_list_apps.add_argument("--company")
    p_list_apps.add_argument("--job-title")
    p_list_apps.add_argument("--page", type=int, default=0)
    p_list_apps.add_argument("--size", type=int, default=20)
    p_list_apps.add_argument("--json", action="store_true", help="JSON output")
    
    # get-app
    p_get_app = subparsers.add_parser("get-app", help="Get application")
    p_get_app.add_argument("--id", type=int, required=True)
    
    # patch-app
    p_patch_app = subparsers.add_parser("patch-app", help="Update application")
    p_patch_app.add_argument("--id", type=int, required=True)
    p_patch_app.add_argument("--company")
    p_patch_app.add_argument("--job-title")
    p_patch_app.add_argument("--description")
    p_patch_app.add_argument("--resume")
    p_patch_app.add_argument("--cover-letter")
    p_patch_app.add_argument("--app-link")
    p_patch_app.add_argument("--interview-date")
    p_patch_app.add_argument("--interview-time")
    p_patch_app.add_argument("--notes")
    p_patch_app.add_argument("--status")
    
    # delete-app
    p_delete_app = subparsers.add_parser("delete-app", help="Delete application")
    p_delete_app.add_argument("--id", type=int, required=True)
    p_delete_app.add_argument("--yes", action="store_true")
    
    # create-job
    p_create_job = subparsers.add_parser("create-job", help="Create Kanban job")
    p_create_job.add_argument("--title")
    p_create_job.add_argument("--date")
    p_create_job.add_argument("--notes")
    p_create_job.add_argument("--status", default="APPLIED")
    p_create_job.add_argument("--application-id", type=int)
    p_create_job.add_argument("--image-url")
    
    # list-jobs
    p_list_jobs = subparsers.add_parser("list-jobs", help="List Kanban jobs")
    p_list_jobs.add_argument("--status")
    p_list_jobs.add_argument("--json", action="store_true", help="JSON output")
    
    # delete-job
    p_delete_job = subparsers.add_parser("delete-job", help="Delete Kanban job")
    p_delete_job.add_argument("--id", type=int, required=True)
    p_delete_job.add_argument("--yes", action="store_true")
    
    # patch-job
    p_patch_job = subparsers.add_parser("patch-job", help="Update Kanban job")
    p_patch_job.add_argument("--id", type=int, required=True)
    p_patch_job.add_argument("--title")
    p_patch_job.add_argument("--date")
    p_patch_job.add_argument("--notes")
    p_patch_job.add_argument("--status")
    p_patch_job.add_argument("--image-url")
    
    # stats
    p_stats = subparsers.add_parser("stats", help="Show statistics")
    p_stats.add_argument("--json", action="store_true", help="JSON output")
    
    # export-json
    p_export_json = subparsers.add_parser("export-json", help="Export data as JSON")
    p_export_json.add_argument("--output", help="Output file path (default: stdout)")
    
    # export-csv
    p_export_csv = subparsers.add_parser("export-csv", help="Export applications as CSV")
    p_export_csv.add_argument("--output", required=True, help="Output file path")
    
    # check-reminders
    p_reminders = subparsers.add_parser("check-reminders", help="Check for upcoming interviews")
    p_reminders.add_argument("--json", action="store_true", help="JSON output")
    
    # validate-data
    subparsers.add_parser("validate-data", help="Validate data")
    
    args = parser.parse_args()
    
    # Handle data path
    data_path = None
    if args.command != "init":
        data_path = resolve_data_path(args.data, "JT_DATA_FILE")
    
    # Dispatch commands
    if args.command == "init":
        data_path = resolve_data_path(args.data, "JT_DATA_FILE")
        cmd_init(data_path)
    
    elif args.command == "create-app":
        cmd_create_app(data_path,
            company=args.company,
            job_title=args.job_title,
            description=args.description or "",
            resume=args.resume or "",
            coverLetter=args.cover_letter or "",
            appLink=args.app_link or "",
            interviewDate=args.interview_date or "",
            interviewTime=args.interview_time or "",
            notes=args.notes or "",
            status=args.status or "APPLIED",
            create_kanban_card=args.create_kanban_card or False,
        )
    
    elif args.command == "list-apps":
        cmd_list_apps(data_path,
            status=args.status,
            company=args.company,
            job_title=args.job_title,
            page=args.page,
            size=args.size,
            json=args.json,
        )
    
    elif args.command == "get-app":
        cmd_get_app(data_path, args.id)
    
    elif args.command == "patch-app":
        patch_kwargs = {}
        if args.company is not None:
            patch_kwargs["company"] = args.company
        if args.job_title is not None:
            patch_kwargs["jobTitle"] = args.job_title
        if args.description is not None:
            patch_kwargs["description"] = args.description
        if args.resume is not None:
            patch_kwargs["resume"] = args.resume
        if args.cover_letter is not None:
            patch_kwargs["coverLetter"] = args.cover_letter
        if args.app_link is not None:
            patch_kwargs["appLink"] = args.app_link
        if args.interview_date is not None:
            patch_kwargs["interviewDate"] = args.interview_date
        if args.interview_time is not None:
            patch_kwargs["interviewTime"] = args.interview_time
        if args.notes is not None:
            patch_kwargs["notes"] = args.notes
        if args.status is not None:
            patch_kwargs["status"] = args.status
        
        cmd_patch_app(data_path, args.id, **patch_kwargs)
    
    elif args.command == "delete-app":
        cmd_delete_app(data_path, args.id, confirm=args.yes)
    
    elif args.command == "create-job":
        cmd_create_job(data_path,
            title=args.title or "",
            date=args.date or "",
            notes=args.notes or "",
            status=args.status or "APPLIED",
            application_id=args.application_id,
            imageUrl=args.image_url or "",
        )
    
    elif args.command == "list-jobs":
        cmd_list_jobs(data_path, status=args.status if hasattr(args, 'status') else None, 
                      json=args.json if hasattr(args, 'json') else False)
    
    elif args.command == "delete-job":
        cmd_delete_job(data_path, args.id, confirm=args.yes)
    
    elif args.command == "patch-job":
        patch_kwargs = {}
        if args.title is not None:
            patch_kwargs["title"] = args.title
        if args.date is not None:
            patch_kwargs["date"] = args.date
        if args.notes is not None:
            patch_kwargs["notes"] = args.notes
        if args.status is not None:
            patch_kwargs["status"] = args.status
        if args.image_url is not None:
            patch_kwargs["imageUrl"] = args.image_url
        
        cmd_patch_job(data_path, args.id, **patch_kwargs)
    
    elif args.command == "stats":
        cmd_stats(data_path, json=args.json if hasattr(args, 'json') else False)
    
    elif args.command == "export-json":
        cmd_export_json(data_path, args.output if hasattr(args, 'output') else None)
    
    elif args.command == "export-csv":
        cmd_export_csv(data_path, args.output if hasattr(args, 'output') else None)
    
    elif args.command == "check-reminders":
        cmd_check_reminders(data_path, json=args.json if hasattr(args, 'json') else False)
    
    elif args.command == "validate-data":
        cmd_validate_data(data_path)
    
    else:
        parser.print_help()
        sys.exit(2)


if __name__ == "__main__":
    main()
