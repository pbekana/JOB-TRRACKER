#!/usr/bin/env python3
"""
Automated test suite for Job Tracker Standalone (jt.py)
Uses temporary directories and files; no live I/O or existing data modification.
"""
import unittest
import tempfile
import os
import json
import sys
import subprocess
import csv
import datetime
from pathlib import Path

# Add parent directory to path to import jt module
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

class JobTrackerTestCase(unittest.TestCase):
    """Base test case with temp directory and cleanup."""
    
    def setUp(self):
        """Create temporary directory for test files."""
        self.temp_dir = tempfile.mkdtemp()
        self.data_file = os.path.join(self.temp_dir, "test-data.json")
    
    def tearDown(self):
        """Clean up temporary files."""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def run_jt(self, *args):
        """Run jt.py with arguments."""
        cmd = [sys.executable, os.path.join(os.path.dirname(__file__), "jt.py"),
               "--data", self.data_file] + list(args)
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result
    
    def load_data(self):
        """Load current data file."""
        if not os.path.exists(self.data_file):
            return None
        with open(self.data_file, 'r') as f:
            return json.load(f)


class InitTests(JobTrackerTestCase):
    """Tests for init command."""
    
    def test_init_creates_file(self):
        """Test that init creates a data file."""
        result = self.run_jt("init")
        self.assertEqual(result.returncode, 0)
        self.assertTrue(os.path.exists(self.data_file))
        
        data = self.load_data()
        self.assertIsNotNone(data)
        self.assertEqual(data["version"], 1)
        self.assertIn("preferences", data)
        self.assertIn("applications", data)
        self.assertIn("kanban", data)
    
    def test_init_refuses_overwrite(self):
        """Test that init refuses to overwrite existing file."""
        # Create first time
        result1 = self.run_jt("init")
        self.assertEqual(result1.returncode, 0)
        
        # Try again - should fail
        result2 = self.run_jt("init")
        self.assertNotEqual(result2.returncode, 0)


class CreateAppTests(JobTrackerTestCase):
    """Tests for create-app command."""
    
    def setUp(self):
        super().setUp()
        # Initialize file for each test
        self.run_jt("init")
    
    def test_create_app_basic(self):
        """Test creating a basic application."""
        result = self.run_jt("create-app",
                           "--company", "Test Corp",
                           "--job-title", "Engineer")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        self.assertEqual(len(data["applications"]), 1)
        app = data["applications"][0]
        self.assertEqual(app["company"], "Test Corp")
        self.assertEqual(app["jobTitle"], "Engineer")
        self.assertEqual(app["status"], "APPLIED")
        self.assertEqual(app["id"], 1)
    
    def test_create_app_with_all_fields(self):
        """Test creating app with all optional fields."""
        result = self.run_jt("create-app",
                           "--company", "Acme",
                           "--job-title", "Senior Engineer",
                           "--description", "Microservices team",
                           "--app-link", "https://jobs.acme.com/123",
                           "--interview-date", "2026-12-25",
                           "--interview-time", "14:30",
                           "--notes", "Referred by friend",
                           "--status", "INTERVIEWING")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        app = data["applications"][0]
        self.assertEqual(app["company"], "Acme")
        self.assertEqual(app["description"], "Microservices team")
        self.assertEqual(app["interviewDate"], "2026-12-25")
        self.assertEqual(app["status"], "INTERVIEWING")
        
        # Check timeline event was created
        self.assertGreater(len(data["timeline"]), 0)
        event = data["timeline"][0]
        self.assertEqual(event["eventType"], "APPLICATION_SUBMITTED")
    
    def test_create_app_with_kanban(self):
        """Test creating app with linked Kanban card."""
        result = self.run_jt("create-app",
                           "--company", "Test Corp",
                           "--job-title", "Engineer",
                           "--create-kanban-card")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        app = data["applications"][0]
        self.assertIsNotNone(app["kanbanCardId"])
        
        # Verify card exists
        job = next((j for j in data["kanban"] if j["id"] == app["kanbanCardId"]), None)
        self.assertIsNotNone(job)
        self.assertEqual(job["applicationId"], app["id"])
    
    def test_create_app_missing_required_fields(self):
        """Test that missing required fields are rejected."""
        result = self.run_jt("create-app", "--company", "Test")
        self.assertNotEqual(result.returncode, 0)
        
        result = self.run_jt("create-app", "--job-title", "Engineer")
        self.assertNotEqual(result.returncode, 0)
    
    def test_create_app_invalid_status(self):
        """Test that invalid status is rejected."""
        result = self.run_jt("create-app",
                           "--company", "Test",
                           "--job-title", "Engineer",
                           "--status", "INVALID")
        self.assertNotEqual(result.returncode, 0)


class ListAppTests(JobTrackerTestCase):
    """Tests for list-apps command."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
        
        # Create test applications
        self.run_jt("create-app", "--company", "Corp A", "--job-title", "Engineer")
        self.run_jt("create-app", "--company", "Corp B", "--job-title", "Manager", "--status", "INTERVIEWING")
        self.run_jt("create-app", "--company", "Corp C", "--job-title", "Designer", "--status", "REJECTED")
    
    def test_list_all_apps(self):
        """Test listing all applications."""
        result = self.run_jt("list-apps")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Applications", result.stdout)
        self.assertIn("Engineer", result.stdout)
        self.assertIn("Manager", result.stdout)
    
    def test_list_apps_with_status_filter(self):
        """Test filtering by status."""
        result = self.run_jt("list-apps", "--status", "INTERVIEWING")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Manager", result.stdout)
        self.assertNotIn("Engineer", result.stdout)
    
    def test_list_apps_with_company_filter(self):
        """Test filtering by company."""
        result = self.run_jt("list-apps", "--company", "Corp A")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Engineer", result.stdout)
        self.assertNotIn("Manager", result.stdout)
    
    def test_list_apps_json_output(self):
        """Test JSON output format."""
        result = self.run_jt("list-apps", "--json")
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertIn("apps", data)
        self.assertEqual(len(data["apps"]), 3)


class GetAppTests(JobTrackerTestCase):
    """Tests for get-app command."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
        self.run_jt("create-app", "--company", "Test", "--job-title", "Engineer")
    
    def test_get_app(self):
        """Test getting a single application."""
        result = self.run_jt("get-app", "--id", "1")
        self.assertEqual(result.returncode, 0)
        app = json.loads(result.stdout)
        self.assertEqual(app["id"], 1)
        self.assertEqual(app["company"], "Test")
    
    def test_get_app_not_found(self):
        """Test getting non-existent application."""
        result = self.run_jt("get-app", "--id", "999")
        self.assertNotEqual(result.returncode, 0)


class PatchAppTests(JobTrackerTestCase):
    """Tests for patch-app command."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
        self.run_jt("create-app", "--company", "Original Corp", "--job-title", "Engineer")
    
    def test_patch_app_company(self):
        """Test partial update of company field."""
        result = self.run_jt("patch-app", "--id", "1", "--company", "New Corp")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        app = data["applications"][0]
        self.assertEqual(app["company"], "New Corp")
        self.assertEqual(app["jobTitle"], "Engineer")  # Unchanged
    
    def test_patch_app_status(self):
        """Test partial update of status."""
        result = self.run_jt("patch-app", "--id", "1", "--status", "OFFER")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        app = data["applications"][0]
        self.assertEqual(app["status"], "OFFER")
    
    def test_patch_app_multiple_fields(self):
        """Test updating multiple fields at once."""
        result = self.run_jt("patch-app", "--id", "1",
                           "--company", "Updated Corp",
                           "--notes", "Updated notes")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        app = data["applications"][0]
        self.assertEqual(app["company"], "Updated Corp")
        self.assertEqual(app["notes"], "Updated notes")


class DeleteAppTests(JobTrackerTestCase):
    """Tests for delete-app command."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
        self.run_jt("create-app", "--company", "Test", "--job-title", "Engineer")
    
    def test_delete_app_requires_yes(self):
        """Test that delete without --yes is rejected."""
        result = self.run_jt("delete-app", "--id", "1")
        self.assertNotEqual(result.returncode, 0)
        
        # App should still exist
        data = self.load_data()
        self.assertEqual(len(data["applications"]), 1)
    
    def test_delete_app_with_confirmation(self):
        """Test deleting with --yes flag."""
        result = self.run_jt("delete-app", "--id", "1", "--yes")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        self.assertEqual(len(data["applications"]), 0)


class KanbanTests(JobTrackerTestCase):
    """Tests for Kanban commands."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
    
    def test_create_job(self):
        """Test creating a Kanban job."""
        result = self.run_jt("create-job",
                           "--title", "Test Job",
                           "--notes", "Test notes")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        self.assertEqual(len(data["kanban"]), 1)
        job = data["kanban"][0]
        self.assertEqual(job["title"], "Test Job")
        self.assertEqual(job["status"], "APPLIED")
    
    def test_create_job_with_app_link(self):
        """Test creating job linked to application."""
        # First create app
        self.run_jt("create-app", "--company", "Test", "--job-title", "Engineer")
        
        # Create linked job
        result = self.run_jt("create-job",
                           "--application-id", "1",
                           "--status", "INTERVIEWING")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        job = data["kanban"][0]
        self.assertEqual(job["applicationId"], 1)
        self.assertEqual(job["status"], "INTERVIEWING")
        
        # App should be linked to job
        app = data["applications"][0]
        self.assertEqual(app["kanbanCardId"], 1)
    
    def test_list_jobs(self):
        """Test listing jobs."""
        self.run_jt("create-job", "--title", "Job 1")
        self.run_jt("create-job", "--title", "Job 2", "--status", "INTERVIEWING")
        
        result = self.run_jt("list-jobs")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Job 1", result.stdout)
        self.assertIn("Job 2", result.stdout)
    
    def test_delete_job(self):
        """Test deleting a job."""
        self.run_jt("create-job", "--title", "Job 1")
        
        result = self.run_jt("delete-job", "--id", "1", "--yes")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        self.assertEqual(len(data["kanban"]), 0)


class StatsTests(JobTrackerTestCase):
    """Tests for stats command."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
        
        # Create apps with different statuses
        self.run_jt("create-app", "--company", "A", "--job-title", "E1", "--status", "APPLIED")
        self.run_jt("create-app", "--company", "B", "--job-title", "E2", "--status", "INTERVIEWING")
        self.run_jt("create-app", "--company", "C", "--job-title", "E3", "--status", "OFFER")
        self.run_jt("create-app", "--company", "D", "--job-title", "E4", "--status", "REJECTED")
    
    def test_stats_display(self):
        """Test statistics display."""
        result = self.run_jt("stats")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Total", result.stdout)
        self.assertIn("APPLIED", result.stdout)
        self.assertIn("INTERVIEWING", result.stdout)
        self.assertIn("OFFER", result.stdout)
        self.assertIn("REJECTED", result.stdout)
    
    def test_stats_json(self):
        """Test JSON statistics."""
        result = self.run_jt("stats", "--json")
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertEqual(data["total"], 4)
        self.assertEqual(data["byStatus"]["APPLIED"], 1)
        self.assertEqual(data["byStatus"]["INTERVIEWING"], 1)


class ValidateDataTests(JobTrackerTestCase):
    """Tests for validate-data command."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
    
    def test_validate_data_valid(self):
        """Test validation of valid data."""
        self.run_jt("create-app", "--company", "Test", "--job-title", "Engineer")
        
        result = self.run_jt("validate-data")
        self.assertEqual(result.returncode, 0)
        self.assertIn("passed", result.stdout)


class PersistenceTests(JobTrackerTestCase):
    """Tests for data persistence across CLI invocations."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
    
    def test_persistence_across_operations(self):
        """Test that data persists across separate CLI calls."""
        # Create app
        self.run_jt("create-app", "--company", "Test", "--job-title", "Engineer")
        
        # Verify in separate invocation
        data = self.load_data()
        self.assertEqual(len(data["applications"]), 1)
        
        # Patch in another invocation
        self.run_jt("patch-app", "--id", "1", "--status", "INTERVIEWING")
        
        # Verify again
        data = self.load_data()
        self.assertEqual(data["applications"][0]["status"], "INTERVIEWING")
    
    def test_backup_rotation(self):
        """Test that backup files are created."""
        # Create and modify several times to trigger backups
        for i in range(3):
            self.run_jt("create-app", "--company", f"Corp{i}", "--job-title", f"Job{i}")
        
        # Check that backup was created
        backup1 = self.data_file + ".bak.1"
        self.assertTrue(os.path.exists(backup1))


if __name__ == "__main__":
    unittest.main()


class PatchJobTests(JobTrackerTestCase):
    """Tests for patch-job command."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
    
    def test_patch_job_status(self):
        """Test updating job status."""
        self.run_jt("create-job", "--title", "Test Card", "--status", "APPLIED")
        result = self.run_jt("patch-job", "--id", "1", "--status", "INTERVIEWING")
        self.assertEqual(result.returncode, 0)
        
        # Verify update
        data = self.load_data()
        self.assertEqual(data["kanban"][0]["status"], "INTERVIEWING")
    
    def test_patch_job_notes(self):
        """Test updating job notes."""
        self.run_jt("create-job", "--title", "Test Card")
        result = self.run_jt("patch-job", "--id", "1", "--notes", "Updated notes")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        self.assertEqual(data["kanban"][0]["notes"], "Updated notes")
    
    def test_patch_job_multiple_fields(self):
        """Test updating multiple fields at once."""
        self.run_jt("create-job", "--title", "Original")
        result = self.run_jt("patch-job", "--id", "1", "--title", "Updated", "--status", "OFFER")
        self.assertEqual(result.returncode, 0)
        
        data = self.load_data()
        self.assertEqual(data["kanban"][0]["title"], "Updated")
        self.assertEqual(data["kanban"][0]["status"], "OFFER")


class ExportTests(JobTrackerTestCase):
    """Tests for export commands."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
        self.run_jt("create-app", "--company", "Acme", "--job-title", "Engineer")
        self.run_jt("create-app", "--company", "Beta", "--job-title", "Designer")
    
    def test_export_json_stdout(self):
        """Test JSON export to stdout."""
        result = self.run_jt("export-json")
        self.assertEqual(result.returncode, 0)
        
        # Verify it's valid JSON
        try:
            output = json.loads(result.stdout)
            self.assertIn("applications", output)
            self.assertEqual(len(output["applications"]), 2)
        except json.JSONDecodeError:
            self.fail("Export output is not valid JSON")
    
    def test_export_json_file(self):
        """Test JSON export to file."""
        export_file = os.path.join(self.temp_dir, "export.json")
        result = self.run_jt("export-json", "--output", export_file)
        self.assertEqual(result.returncode, 0)
        
        self.assertTrue(os.path.exists(export_file))
        with open(export_file, 'r') as f:
            data = json.load(f)
            self.assertEqual(len(data["applications"]), 2)
    
    def test_export_csv(self):
        """Test CSV export."""
        export_file = os.path.join(self.temp_dir, "apps.csv")
        result = self.run_jt("export-csv", "--output", export_file)
        self.assertEqual(result.returncode, 0)
        
        self.assertTrue(os.path.exists(export_file))
        with open(export_file, 'r') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["company"], "Acme")
            self.assertEqual(rows[1]["company"], "Beta")


class CheckRemindersTests(JobTrackerTestCase):
    """Tests for check-reminders command."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
    
    def test_check_reminders_no_interviews(self):
        """Test reminders when no interviews scheduled."""
        self.run_jt("create-app", "--company", "Acme", "--job-title", "Engineer")
        result = self.run_jt("check-reminders")
        self.assertEqual(result.returncode, 0)
        self.assertIn("No upcoming reminders", result.stdout)
    
    def test_check_reminders_today(self):
        """Test reminders for today's interviews."""
        today = datetime.date.today().isoformat()
        self.run_jt("create-app", "--company", "Acme", "--job-title", "Engineer",
                   "--interview-date", today, "--interview-time", "14:00")
        result = self.run_jt("check-reminders")
        self.assertEqual(result.returncode, 0)
        self.assertIn("today", result.stdout.lower())
    
    def test_check_reminders_tomorrow(self):
        """Test reminders for tomorrow's interviews."""
        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        self.run_jt("create-app", "--company", "Beta", "--job-title", "Designer",
                   "--interview-date", tomorrow)
        result = self.run_jt("check-reminders")
        self.assertEqual(result.returncode, 0)
        self.assertIn("tomorrow", result.stdout.lower())
    
    def test_check_reminders_json(self):
        """Test reminders JSON output."""
        today = datetime.date.today().isoformat()
        self.run_jt("create-app", "--company", "Acme", "--job-title", "Engineer",
                   "--interview-date", today)
        result = self.run_jt("check-reminders", "--json")
        self.assertEqual(result.returncode, 0)
        
        try:
            output = json.loads(result.stdout)
            self.assertIn("reminders", output)
            self.assertGreater(len(output["reminders"]), 0)
        except json.JSONDecodeError:
            self.fail("Reminder JSON output is invalid")


class CaseInsensitiveFilterTests(JobTrackerTestCase):
    """Tests for case-insensitive filtering."""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
        self.run_jt("create-app", "--company", "Acme Corp", "--job-title", "Backend Engineer")
        self.run_jt("create-app", "--company", "Beta Inc", "--job-title", "Frontend Developer")
    
    def test_case_insensitive_company_filter(self):
        """Test case-insensitive company filtering."""
        # Test lowercase match
        result = self.run_jt("list-apps", "--company", "acme")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Acme Corp", result.stdout)
        
        # Test mixed case
        result = self.run_jt("list-apps", "--company", "BETA")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Beta Inc", result.stdout)
    
    def test_case_insensitive_title_filter(self):
        """Test case-insensitive job title filtering."""
        result = self.run_jt("list-apps", "--job-title", "backend")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Backend Engineer", result.stdout)
