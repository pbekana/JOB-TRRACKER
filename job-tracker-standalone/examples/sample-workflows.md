# Sample Workflows for Agent Integration

**How to use Job Tracker Standalone with Agensi agents**

## Workflow 1: Initial Setup and Adding Your First Application

```bash
# Step 1: Initialize the tracker
python3 jt.py --data /home/user/job-search/data.json init
# Output: Initialized: /home/user/job-search/data.json

# Step 2: Create your first application
python3 jt.py --data /home/user/job-search/data.json create-app \
  --company "Acme Corp" \
  --job-title "Backend Engineer" \
  --description "Microservices, Spring Boot, Kubernetes" \
  --app-link "https://jobs.acme.com/backend-123" \
  --resume "/home/user/resumes/resume-2026.pdf" \
  --create-kanban-card
# Output: Created application 1: Backend Engineer at Acme Corp

# Step 3: Verify creation
python3 jt.py --data /home/user/job-search/data.json list-apps
# Output: Shows application 1 in APPLIED status
```

## Workflow 2: Managing Interview Pipeline

```bash
# Start tracking interviews
python3 jt.py --data /home/user/job-search/data.json create-app \
  --company "Acme Corp" \
  --job-title "Backend Engineer" \
  --status APPLIED \
  --create-kanban-card

# Move to interviewing phase
python3 jt.py --data /home/user/job-search/data.json patch-app --id 1 \
  --status INTERVIEWING \
  --interview-date 2026-12-25 \
  --interview-time 14:30 \
  --notes "Phone screen scheduled for 2:30 PM EST"

# Check all applications in interview stage
python3 jt.py --data /home/user/job-search/data.json list-apps --status INTERVIEWING

# Log an offer
python3 jt.py --data /home/user/job-search/data.json patch-app --id 1 \
  --status OFFER \
  --notes "Offer: $150k + 5% bonus, 2 weeks PTO"
```

## Workflow 3: Kanban Pipeline Management

```bash
# Create a Kanban card for a prospect
python3 jt.py --data /home/user/job-search/data.json create-job \
  --title "Senior Engineer - Acme Corp" \
  --date 2026-12-10 \
  --status APPLIED \
  --notes "Recruiter reached out"

# Move through stages
python3 jt.py --data /home/user/job-search/data.json move-job --id 1 --status PHONE_SCREEN
python3 jt.py --data /home/user/job-search/data.json move-job --id 1 --status INTERVIEWING
python3 jt.py --data /home/user/job-search/data.json move-job --id 1 --status OFFER

# Link to application after moving to OFFER
python3 jt.py --data /home/user/job-search/data.json patch-job --id 1 \
  --notes "Official offer received. Negotiating start date."
```

## Workflow 4: Searching and Filtering

```bash
# Find all Acme Corp applications
python3 jt.py --data /home/user/job-search/data.json list-apps --company "Acme"

# Find applications in interview stage
python3 jt.py --data /home/user/job-search/data.json list-apps --status INTERVIEWING

# Get statistics on your job search
python3 jt.py --data /home/user/job-search/data.json stats

# Export as JSON for analysis
python3 jt.py --data /home/user/job-search/data.json list-apps --json > apps.json
```

## Workflow 5: Agent-Driven Status Updates

An Agensi agent can automate status tracking:

```python
# Pseudo-code for agent logic
import subprocess
import json

def update_job_status(app_id, new_status, notes=""):
    """Update job status via jt.py"""
    cmd = [
        "python3", "jt.py",
        "--data", "/home/user/job-search/data.json",
        "patch-app",
        "--id", str(app_id),
        "--status", new_status,
    ]
    if notes:
        cmd.extend(["--notes", notes])
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode == 0:
        return True
    else:
        print(f"Error: {result.stderr}")
        return False

# Update status after a call
update_job_status(1, "INTERVIEWING", "Phone screen completed successfully!")

# Log an offer
update_job_status(1, "OFFER", "Offer: $150k, 3 weeks PTO, home office policy")

# Mark as rejected
update_job_status(1, "REJECTED", "Rejected due to location constraints")
```

## Workflow 6: Batch Operations

```bash
# Create multiple applications at once
for company in "Acme" "BetaCorp" "GammaCo"; do
  python3 jt.py --data /home/user/job-search/data.json create-app \
    --company "$company" \
    --job-title "Engineer" \
    --status APPLIED \
    --create-kanban-card
done

# List all and export to JSON
python3 jt.py --data /home/user/job-search/data.json list-apps --json > job-applications.json

# View JSON
cat job-applications.json | python3 -m json.tool
```

## Workflow 7: Maintenance and Validation

```bash
# Validate data integrity
python3 jt.py --data /home/user/job-search/data.json validate-data

# Back up your data
cp /home/user/job-search/data.json /backup/data.json.$(date +%Y%m%d).bak

# Inspect specific application
python3 jt.py --data /home/user/job-search/data.json get-app --id 1 | python3 -m json.tool

# Delete old rejected applications (with confirmation)
python3 jt.py --data /home/user/job-search/data.json delete-app --id 5 --yes
```

## Workflow 8: Agent-Assisted Job Search Summary

```bash
# Agent can generate a daily summary
#!/bin/bash

DATA="/home/user/job-search/data.json"

echo "=== Daily Job Search Summary ==="
echo ""
echo "Statistics:"
python3 jt.py --data "$DATA" stats

echo ""
echo "Active Interviews:"
python3 jt.py --data "$DATA" list-apps --status INTERVIEWING

echo ""
echo "Offers:"
python3 jt.py --data "$DATA" list-apps --status OFFER

echo ""
echo "Recent Applications:"
python3 jt.py --data "$DATA" list-apps --page 0 --size 5

# Save to file for reference
python3 jt.py --data "$DATA" list-apps --json > /home/user/job-search/summary-$(date +%Y%m%d).json
```

## Integration with Agensi

### Template: Agent Calling jt.py

Agents can invoke jt.py as a subprocess:

```python
import subprocess
import json

class JobTrackerAgent:
    def __init__(self, data_path):
        self.data_path = data_path
        self.jt_script = "path/to/jt.py"
    
    def _run(self, *args):
        cmd = ["python3", self.jt_script, "--data", self.data_path]
        cmd.extend(args)
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"jt.py error: {result.stderr}")
        return result.stdout
    
    def create_app(self, company, job_title, **kwargs):
        args = ["create-app", "--company", company, "--job-title", job_title]
        for key, val in kwargs.items():
            if val:
                flag = "--" + key.replace("_", "-")
                args.extend([flag, str(val)])
        return self._run(*args)
    
    def list_apps(self, **filters):
        args = ["list-apps", "--json"]
        for key, val in filters.items():
            if val:
                flag = "--" + key.replace("_", "-")
                args.extend([flag, str(val)])
        output = self._run(*args)
        return json.loads(output)
    
    def get_stats(self):
        output = self._run("stats", "--json")
        return json.loads(output)

# Usage
agent = JobTrackerAgent("/home/user/job-search/data.json")
agent.create_app("Acme Corp", "Backend Engineer", create_kanban_card=True)
apps = agent.list_apps(status="INTERVIEWING")
print(f"Active interviews: {len(apps['apps'])}")
```

---

**Last updated:** 21 December 2026  
**Phase:** 1 (Core implementation)
