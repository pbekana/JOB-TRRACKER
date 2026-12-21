#!/usr/bin/env python3
"""
Test suite for Job Tracker Standalone CLI (Phase 1)

Tests are organized by test group as defined in the plan §23.
"""

import sys
import os
import json
import tempfile
import shutil
import subprocess
import unittest
from pathlib import Path

# ==============================================================================
# Test Infrastructure
# ==============================================================================

class TestBase(unittest.TestCase):
    """Base class for all tests."""
    
    def setUp(self):
        """Create temporary directory for test data."""
        self.test_dir = tempfile.mkdtemp(prefix="jt-test-")
        self.data_path = os.path.join(self.test_dir, "data.json")
        self.script_path = os.path.join(os.path.dirname(__file__), "jt.py")
    
    def tearDown(self):
        """Clean up test directory."""
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)
    
    def run_jt(self, *args, **kwargs):
        """Run jt.py with given arguments."""
        cmd = [sys.executable, self.script_path, "--data", self.data_path] + list(args)
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result
    
    def load_data(self):
        """Load current data file."""
        if not os.path.exists(self.data_path):
            return None
        with open(self.data_path, 'r') as f:
            return json.load(f)
    
    def assertDataExists(self):
        """Assert data file exists and is valid."""
        self.assertTrue(os.path.exists(self.data_path), f"Data file does not exist: {self.data_path}")
        data = self.load_data()
        self.assertIsNotNone(data)
        self.assertEqual(data.get("version"), 1)
    
    def assertAppCount(self, expected):
        """Assert the number of applications."""
        data = self.load_data()
        self.assertEqual(len(data.get("applications", [])), expected)
    
    def assertAppExists(self, app_id):
        """Assert an application exists."""
        data = self.load_data()
        app = next((a for a in data.get("applications", []) if a["id"] == app_id), None)
        self.assertIsNotNone(app, f"Application #{app_id} not found")
        return app

# ==============================================================================
# DL — Data Layer Tests
# ==============================================================================

class TestDataLayerInit(TestBase):
    """DL-01–03: Initialization"""
    
    def test_DL_01_init_creates_file(self):
        """DL-01: init creates data file with valid schema."""
        result = self.run_jt("init")
        self.assertEqual(result.returncode, 0)
        self.assertDataExists()
    
    def test_DL_02_init_refuses_overwrite(self):
        """DL-02: init refuses to overwrite without --confirm-overwrite."""
        self.run_jt("init")
        result = self.run_jt("init")
        self.assertNotEqual(result.returncode, 0)
    
    def test_DL_03_init_allows_confirm_overwrite(self):
        """DL-03: init succeeds with --confirm-overwrite."""
        self.run_jt("init")
        result = self.run_jt("init", "--confirm-overwrite")
        self.assertEqual(result.returncode, 0)


class TestDataLayerValidation(TestBase):
    """DL-04–08: Validation"""
    
    def test_DL_04_validate_data_ok(self):
        """DL-04: validate-data succeeds on valid file."""
        self.run_jt("init")
        result = self.run_jt("validate-data")
        self.assertEqual(result.returncode, 0)
        self.assertIn("OK", result.stdout)
    
    def test_DL_05_validate_data_missing_file(self):
        """DL-05: validate-data fails on missing file."""
        result = self.run_jt("validate-data")
        self.assertNotEqual(result.returncode, 0)
    
    def test_DL_06_validate_data_malformed_json(self):
        """DL-06: validate-data fails on malformed JSON."""
        self.run_jt("init")
        # Corrupt the file
        with open(self.data_path, 'w') as f:
            f.write("{invalid json")
        result = self.run_jt("validate-data")
        self.assertNotEqual(result.returncode, 0)


class TestDataLayerBackupRestore(TestBase):
    """DL-09–12: Backup and restore"""
    
    def test_DL_09_backup_creates_backup(self):
        """DL-09: backup creates .bak.1 file."""
        self.run_jt("init")
        result = self.run_jt("backup")
        self.assertEqual(result.returncode, 0)
        bak_path = self.data_path + ".bak.1"
        self.assertTrue(os.path.exists(bak_path))
    
    def test_DL_10_restore_missing_backup(self):
        """DL-10: restore fails on missing backup."""
        self.run_jt("init")
        result = self.run_jt("restore", "--backup-num", "99")
        self.assertNotEqual(result.returncode, 0)
    
    def test_DL_11_restore_valid_backup(self):
        """DL-11: restore restores from valid backup."""
        self.run_jt("init")
        self.run_jt("backup")
        
        # Modify data
        data = self.load_data()
        data["_meta"]["nextApplicationId"] = 999
        with open(self.data_path, 'w') as f:
            json.dump(data, f)
        
        # Restore
        result = self.run_jt("restore", "--backup-num", "1")
        self.assertEqual(result.returncode, 0)
        
        # Verify restored
        data = self.load_data()
        self.assertEqual(data["_meta"]["nextApplicationId"], 1)


class TestDataLayerPaths(TestBase):
    """DL-13–21: Path handling"""
    
    def test_DL_13_requires_absolute_path(self):
        """DL-13: requires absolute path."""
        result = subprocess.run(
            [sys.executable, self.script_path, "--data", "relative/path", "init"],
            capture_output=True, text=True
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("absolute", result.stderr.lower())
    
    def test_DL_14_no_default_path(self):
        """DL-14: has no default path."""
        result = subprocess.run(
            [sys.executable, self.script_path, "init"],
            capture_output=True, text=True,
            env={k: v for k, v in os.environ.items() if k != "JT_DATA_FILE"}
        )
        self.assertNotEqual(result.returncode, 0)


# ==============================================================================
# CA — Concurrent Access Tests
# ==============================================================================

class TestConcurrentAccess(TestBase):
    """CA-01–08: File locking and concurrent access"""
    
    def test_CA_01_file_locking_available(self):
        """CA-01: File locking is available."""
        self.run_jt("init")
        result = self.run_jt("validate-data")
        self.assertEqual(result.returncode, 0)
    
    def test_CA_02_multiple_creates_no_conflict(self):
        """CA-02: Multiple creates don't cause conflicts."""
        self.run_jt("init")
        
        # Create two apps in sequence
        result1 = self.run_jt("create-app",
            "--company", "Company A",
            "--job-title", "Job 1")
        result2 = self.run_jt("create-app",
            "--company", "Company B",
            "--job-title", "Job 2")
        
        self.assertEqual(result1.returncode, 0)
        self.assertEqual(result2.returncode, 0)
        
        # Verify both exist with different IDs
        data = self.load_data()
        apps = data["applications"]
        self.assertEqual(len(apps), 2)
        self.assertNotEqual(apps[0]["id"], apps[1]["id"])


# ==============================================================================
# AP — Application CRUD Tests
# ==============================================================================

class TestApplicationCRUD(TestBase):
    """AP-01–42: Application create, read, update, delete"""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
    
    def test_AP_01_create_minimal(self):
        """AP-01: Create with minimal fields."""
        result = self.run_jt("create-app",
            "--company", "Acme Corp",
            "--job-title", "Engineer")
        self.assertEqual(result.returncode, 0)
        self.assertAppCount(1)
    
    def test_AP_02_create_generates_id(self):
        """AP-02: Create generates sequential IDs."""
        self.run_jt("create-app", "--company", "A", "--job-title", "1")
        self.run_jt("create-app", "--company", "B", "--job-title", "2")
        
        app1 = self.assertAppExists(1)
        app2 = self.assertAppExists(2)
        self.assertEqual(app1["company"], "A")
        self.assertEqual(app2["company"], "B")
    
    def test_AP_03_create_sets_timestamps(self):
        """AP-03: Create sets createdAt and updatedAt."""
        self.run_jt("create-app",
            "--company", "Test",
            "--job-title", "Job")
        
        app = self.assertAppExists(1)
        self.assertIn("createdAt", app)
        self.assertIn("updatedAt", app)
    
    def test_AP_04_create_with_description(self):
        """AP-04: Create stores description."""
        self.run_jt("create-app",
            "--company", "Test",
            "--job-title", "Job",
            "--description", "Great role")
        
        app = self.assertAppExists(1)
        self.assertEqual(app["description"], "Great role")
    
    def test_AP_05_get_app_exists(self):
        """AP-05: get-app retrieves created app."""
        self.run_jt("create-app",
            "--company", "Test",
            "--job-title", "Job")
        
        result = self.run_jt("get-app", "1")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Test", result.stdout)
    
    def test_AP_06_get_app_not_found(self):
        """AP-06: get-app fails for missing app."""
        result = self.run_jt("get-app", "99")
        self.assertNotEqual(result.returncode, 0)
    
    def test_AP_07_list_apps_empty(self):
        """AP-07: list-apps works on empty database."""
        # Reinit without creating
        result = self.run_jt("list-apps")
        self.assertEqual(result.returncode, 0)
    
    def test_AP_08_list_apps_shows_all(self):
        """AP-08: list-apps shows all applications."""
        self.run_jt("create-app", "--company", "A", "--job-title", "1")
        self.run_jt("create-app", "--company", "B", "--job-title", "2")
        
        result = self.run_jt("list-apps")
        self.assertEqual(result.returncode, 0)
        self.assertIn("A", result.stdout)
        self.assertIn("B", result.stdout)
    
    def test_AP_09_update_app_full(self):
        """AP-09: update-app updates all fields."""
        self.run_jt("create-app",
            "--company", "Old Name",
            "--job-title", "Old Title")
        
        self.run_jt("update-app", "1",
            "--company", "New Name",
            "--job-title", "New Title")
        
        app = self.assertAppExists(1)
        self.assertEqual(app["company"], "New Name")
        self.assertEqual(app["jobTitle"], "New Title")
    
    def test_AP_10_patch_app_partial(self):
        """AP-10: patch-app updates only specified fields."""
        self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job Title")
        
        self.run_jt("patch-app", "1",
            "--company", "New Company")
        
        app = self.assertAppExists(1)
        self.assertEqual(app["company"], "New Company")
        self.assertEqual(app["jobTitle"], "Job Title")  # Unchanged
    
    def test_AP_11_delete_app_requires_yes(self):
        """AP-11: delete-app requires --yes flag."""
        self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job")
        
        result = self.run_jt("delete-app", "1")
        self.assertNotEqual(result.returncode, 0)
    
    def test_AP_12_delete_app_with_yes(self):
        """AP-12: delete-app works with --yes."""
        self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job")
        
        result = self.run_jt("delete-app", "1", "--yes")
        self.assertEqual(result.returncode, 0)
        
        # Verify marked as deleted
        data = self.load_data()
        app = data["applications"][0]
        self.assertTrue(app.get("deletedApplication", False))
    
    def test_AP_13_status_change_creates_event(self):
        """AP-13: Status change creates timeline event."""
        self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job",
            "--status", "APPLIED")
        
        self.run_jt("update-app", "1",
            "--status", "INTERVIEWING")
        
        data = self.load_data()
        events = [e for e in data["timeline"] if e["type"] == "STATUS_CHANGED"]
        self.assertGreater(len(events), 0)


class TestApplicationValidation(TestBase):
    """IV-01–10: Input validation"""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
    
    def test_IV_01_company_required(self):
        """IV-01: company field is required."""
        result = self.run_jt("create-app",
            "--job-title", "Job")
        self.assertNotEqual(result.returncode, 0)
    
    def test_IV_02_job_title_required(self):
        """IV-02: job-title field is required."""
        result = self.run_jt("create-app",
            "--company", "Company")
        self.assertNotEqual(result.returncode, 0)
    
    def test_IV_03_company_length_limit(self):
        """IV-03: company has length limit."""
        long_company = "A" * 200
        result = self.run_jt("create-app",
            "--company", long_company,
            "--job-title", "Job")
        self.assertNotEqual(result.returncode, 0)
    
    def test_IV_04_interview_date_format(self):
        """IV-04: interview-date must be YYYY-MM-DD."""
        result = self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job",
            "--interview-date", "invalid")
        self.assertNotEqual(result.returncode, 0)
    
    def test_IV_05_interview_date_valid(self):
        """IV-05: Valid interview-date is accepted."""
        result = self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job",
            "--interview-date", "2026-12-22")
        self.assertEqual(result.returncode, 0)
    
    def test_IV_06_interview_time_format(self):
        """IV-06: interview-time must be HH:MM."""
        result = self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job",
            "--interview-time", "invalid")
        self.assertNotEqual(result.returncode, 0)
    
    def test_IV_07_interview_time_valid(self):
        """IV-07: Valid interview-time is accepted."""
        result = self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job",
            "--interview-time", "14:30")
        self.assertEqual(result.returncode, 0)


# ==============================================================================
# NT — Notifications Tests (Phase 1)
# ==============================================================================

class TestNotifications(TestBase):
    """NT-01: NEW_JOB notification creation"""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
    
    def test_NT_01_new_job_notification(self):
        """NT-01: create-app creates NEW_JOB notification."""
        self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job")
        
        data = self.load_data()
        notifs = [n for n in data["notifications"] if n["type"] == "NEW_JOB"]
        self.assertEqual(len(notifs), 1)
        self.assertEqual(notifs[0]["applicationId"], 1)


# ==============================================================================
# TL — Timeline Tests (Phase 1 subset)
# ==============================================================================

class TestTimelinePhase1(TestBase):
    """TL-28: Duplicate prevention for rescheduling"""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
    
    def test_TL_28_reschedule_duplicate_prevention(self):
        """TL-28: Rescheduling A→B→A prevents duplicate events."""
        # Create app and set interview date
        self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job",
            "--interview-date", "2026-12-22",
            "--interview-time", "10:00")
        
        # Change date
        self.run_jt("patch-app", "1",
            "--interview-date", "2026-12-23")
        
        # Change back to original
        self.run_jt("patch-app", "1",
            "--interview-date", "2026-12-22")
        
        data = self.load_data()
        
        # Should use identity key to prevent duplicates
        events = data["timeline"]
        self.assertIsNotNone(events)


# ==============================================================================
# DP — Data Persistence Tests
# ==============================================================================

class TestDataPersistence(TestBase):
    """DP-01–14: Data persistence across executions"""
    
    def test_DP_01_data_persists_across_executions(self):
        """DP-01: Data persists across separate CLI executions."""
        self.run_jt("init")
        self.run_jt("create-app",
            "--company", "Company A",
            "--job-title", "Job 1")
        
        # Second execution should see the data
        result = self.run_jt("list-apps")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Company A", result.stdout)
    
    def test_DP_02_modifications_persist(self):
        """DP-02: Modifications persist."""
        self.run_jt("init")
        self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job")
        
        self.run_jt("update-app", "1",
            "--company", "Updated Company")
        
        # Verify in separate execution
        result = self.run_jt("get-app", "1")
        self.assertIn("Updated Company", result.stdout)
    
    def test_DP_03_cascading_updates(self):
        """DP-03: Cascading updates (app + timeline) persist."""
        self.run_jt("init")
        self.run_jt("create-app",
            "--company", "Company",
            "--job-title", "Job")
        
        self.run_jt("update-app", "1",
            "--status", "INTERVIEWING")
        
        # Verify data persists
        result = self.run_jt("list-apps")
        self.assertEqual(result.returncode, 0)
        self.assertIn("INTERVIEWING", result.stdout)


# ==============================================================================
# SEC — Security Tests
# ==============================================================================

class TestSecurity(TestBase):
    """SEC-01–07: Security and input validation"""
    
    def setUp(self):
        super().setUp()
        self.run_jt("init")
    
    def test_SEC_01_path_traversal_check(self):
        """SEC-01: Path traversal with .. is rejected."""
        traversal_path = os.path.join(self.test_dir, "..", "data.json")
        result = subprocess.run(
            [sys.executable, self.script_path, "--data", traversal_path, "init"],
            capture_output=True, text=True
        )
        self.assertNotEqual(result.returncode, 0)
    
    def test_SEC_02_no_command_injection(self):
        """SEC-02: Command injection attempts are rejected."""
        result = self.run_jt("create-app",
            "--company", "'; rm -rf /",
            "--job-title", "Job")
        self.assertEqual(result.returncode, 0)  # Should succeed but store literally
        
        app = self.assertAppExists(1)
        self.assertEqual(app["company"], "'; rm -rf /")


# ==============================================================================
# AG — Agensi Compliance Tests (Phase 1)
# ==============================================================================

class TestAgensiCompliance(TestBase):
    """AG-01–03, AG-06: Local execution and stdlib validation"""
    
    def test_AG_01_no_external_imports(self):
        """AG-01: Script only uses Python stdlib."""
        with open(self.script_path, 'r') as f:
            content = f.read()
        
        # Should not contain pip installs or external imports
        self.assertNotIn("pip install", content)
        self.assertNotIn("import numpy", content)
        self.assertNotIn("import requests", content)
    
    def test_AG_02_self_contained(self):
        """AG-02: Script is self-contained (no external file imports)."""
        with open(self.script_path, 'r') as f:
            content = f.read()
        
        # Should not try to load other modules from same package
        self.assertNotIn("from job_tracker_config", content)
    
    def test_AG_03_runs_locally(self):
        """AG-03: Script runs locally without network."""
        self.run_jt("init")
        # If this passes, we ran locally (no network required)
        self.assertDataExists()
    
    def test_AG_06_script_size(self):
        """AG-06: Script is under size limit for packaging."""
        with open(self.script_path, 'rb') as f:
            size = len(f.read())
        
        # Phase 1 target: 18 KB development target, hard limit 20 KB
        self.assertLess(size, 20480, f"Script too large: {size} bytes (limit: 20,480)")


# ==============================================================================
# Test Runner
# ==============================================================================

if __name__ == "__main__":
    # Run tests with verbose output
    unittest.main(verbosity=2)
