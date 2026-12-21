# Manual Web Upload Instructions for Agensi Draft

**Situation:** The MCP tool is blocked by authentication. Complete the upload manually via the Agensi web interface.

## Step-by-Step Instructions

### 1. Open Agensi Creator Dashboard
- Go to: https://agensi.io/creator/skills
- Log in with your Agensi account (you should already be authenticated from earlier)

### 2. Find Your Draft
- Locate draft: **d6c8dfa1-61da-4c04-9586-f6dd063b06d4**
- Click to open it

### 3. Upload All 10 Files
Upload the following files from `/home/simon/Downloads/JOB-TRRACKER-main/job-tracker-standalone/`:

1. **scripts/jt.py** — Main CLI script (34 KB)
2. **scripts/test_jt.py** — Test suite (22 KB)
3. **SKILL.md** — Skill metadata and CLI reference (10 KB)
4. **LIMITATIONS.md** — Design trade-offs and known limitations (10 KB)
5. **LICENSE.txt** — MIT License (1 KB)
6. **references/data-model.md** — Data schema documentation (14 KB)
7. **references/security-and-limits.md** — Security and validation rules (9 KB)
8. **schemas/data.schema.json** — JSON Schema v1 (11 KB)
9. **examples/data-example.json** — Example data file (11 KB)
10. **examples/sample-workflows.md** — Integration workflows (7 KB)

**Total:** 10 files, ~130 KB

### 4. Verify Package
After upload, confirm in the web UI:
- [ ] **File Count:** 10 files displayed
- [ ] **LICENSE.txt:** Listed with .txt extension
- [ ] **Price:** $12.99 USD one-time
- [ ] **Billing Model:** One-time purchase
- [ ] **Status:** draft or draft_preview (NOT published)
- [ ] **Payout:** Zoneless, active

### 5. Save Changes
- Click **Save** or **Update Draft** button
- Confirm that the draft is updated

### 6. Report Results
Once complete, provide:
- Confirmation that all 10 files appear in the draft
- Current status (draft/unpublished)
- Price confirmation ($12.99 USD)
- Any errors or upload warnings

## If You Encounter Issues

### File Already Exists
If Agensi says a file already exists, it's safe to overwrite it. Click "Replace" or "Update".

### Upload Fails
- Clear browser cache
- Try uploading files one at a time
- Refresh the page and retry

### Price Changed
If the price shows as different from $12.99:
- Do NOT proceed
- Report immediately — pricing may need manual correction

### Status Shows "Published"
If the draft shows as published:
- Do NOT submit for review
- Contact Agensi support or use the web UI to unpublish

## After Upload Confirmation

Once you confirm the web upload is complete, the workflow will:
1. Verify the draft contains all 10 files
2. Confirm the $12.99 price is preserved
3. Confirm the draft remains unpublished
4. Mark this step as complete

---

**Workspace Location:** `/home/simon/Downloads/JOB-TRRACKER-main/job-tracker-standalone/`

**Draft ID:** d6c8dfa1-61da-4c04-9586-f6dd063b06d4

**Files Ready:** Yes, all 10 verified locally (130,045 bytes total)
