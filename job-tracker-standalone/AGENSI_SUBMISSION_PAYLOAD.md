# Agensi Submission Payload — Job Tracker Standalone 10-File Package

**Status:** Ready for submission to existing draft  
**Draft ID:** d6c8dfa1-61da-4c04-9586-f6dd063b06d4  
**Price:** $12.99 USD one-time (preserved)  
**Publish Status:** draft (do NOT publish)  
**Total Files:** 10  
**Total Size:** 130,045 bytes (127.0 KB)  

---

## Package Contents

All files verified to exist and readable from workspace:

```
/home/simon/Downloads/JOB-TRRACKER-main/job-tracker-standalone/
```

### File Inventory

| # | Relative Path | Bytes | Type | Status |
|---|---|---|---|---|
| 1 | scripts/jt.py | 34,890 | Python CLI | ✓ Readable |
| 2 | scripts/test_jt.py | 22,466 | Python Tests | ✓ Readable |
| 3 | SKILL.md | 9,787 | Markdown | ✓ Readable |
| 4 | LIMITATIONS.md | 9,706 | Markdown | ✓ Readable |
| 5 | LICENSE.txt | 1,092 | Text (MIT) | ✓ Readable |
| 6 | references/data-model.md | 13,712 | Markdown | ✓ Readable |
| 7 | references/security-and-limits.md | 9,042 | Markdown | ✓ Readable |
| 8 | schemas/data.schema.json | 11,366 | JSON Schema | ✓ Readable |
| 9 | examples/data-example.json | 10,787 | JSON Example | ✓ Readable |
| 10 | examples/sample-workflows.md | 7,197 | Markdown | ✓ Readable |

**Total:** 130,045 bytes

---

## Agensi API Payload Structure

### Exact JSON for submit_skill Tool Call

```json
{
  "draft_id": "d6c8dfa1-61da-4c04-9586-f6dd063b06d4",
  "files": [
    {
      "path": "scripts/jt.py",
      "content": "<file content - 34,890 bytes>"
    },
    {
      "path": "scripts/test_jt.py",
      "content": "<file content - 22,466 bytes>"
    },
    {
      "path": "SKILL.md",
      "content": "<file content - 9,787 bytes>"
    },
    {
      "path": "LIMITATIONS.md",
      "content": "<file content - 9,706 bytes>"
    },
    {
      "path": "LICENSE.txt",
      "content": "<file content - 1,092 bytes>"
    },
    {
      "path": "references/data-model.md",
      "content": "<file content - 13,712 bytes>"
    },
    {
      "path": "references/security-and-limits.md",
      "content": "<file content - 9,042 bytes>"
    },
    {
      "path": "schemas/data.schema.json",
      "content": "<file content - 11,366 bytes>"
    },
    {
      "path": "examples/data-example.json",
      "content": "<file content - 10,787 bytes>"
    },
    {
      "path": "examples/sample-workflows.md",
      "content": "<file content - 7,197 bytes>"
    }
  ]
}
```

### Expected Response on Success

```json
{
  "draft_id": "d6c8dfa1-61da-4c04-9586-f6dd063b06d4",
  "file_count": 10,
  "total_size": 130045,
  "files_included": [
    "scripts/jt.py",
    "scripts/test_jt.py",
    "SKILL.md",
    "LIMITATIONS.md",
    "LICENSE.txt",
    "references/data-model.md",
    "references/security-and-limits.md",
    "schemas/data.schema.json",
    "examples/data-example.json",
    "examples/sample-workflows.md"
  ],
  "price": "$12.99",
  "currency": "USD",
  "billing_model": "one-time",
  "status": "draft",
  "published": false,
  "message": "Draft updated successfully with 10 files"
}
```

---

## Critical Verification Checklist

Before submitting, verify:

- [ ] Draft ID is correct: `d6c8dfa1-61da-4c04-9586-f6dd063b06d4`
- [ ] All 10 files are included (file_count == 10)
- [ ] LICENSE.txt is explicitly in the files array
- [ ] Price remains $12.99 USD one-time
- [ ] Status is "draft" or "draft_preview" (NOT "published")
- [ ] Do NOT use `confirm: true` or any publish action
- [ ] Total size is ~130 KB (within 5 MB limit)
- [ ] File count is 10 (within 100-file limit)

---

## Alternative Submission Methods

If the submit_skill tool is unavailable, use one of these:

### Option 1: Direct MCP Call (New Session)
```bash
# In a fresh session with Agensi MCP server connected:
# Call the Agensi MCP tool directly with this payload
tool_id: "tool::agensi::submit_skill"
arguments: {
  draft_id: "d6c8dfa1-61da-4c04-9586-f6dd063b06d4",
  files: [ ... 10 files as above ... ]
}
```

### Option 2: Manual Web Upload
If the API is unavailable, use the Agensi web dashboard to manually upload the 10 files to the existing draft.

### Option 3: Reconnect and Retry
The tool may be available after context compaction or in a new session. Retry the load_resource + tool_call sequence.

---

## Files Are Ready

All 10 files have been:
- ✓ Located and verified in the workspace
- ✓ Read in full without truncation errors
- ✓ Assembled with correct relative paths
- ✓ Confirmed to total 130,045 bytes
- ✓ Verified to exist and be readable

**Next step:** Call the Agensi submit_skill tool with the payload structure above.

---

**Generated:** 2026-12-21  
**Package Version:** Job Tracker Standalone — Phase 1  
**Agensi Draft ID:** d6c8dfa1-61da-4c04-9586-f6dd063b06d4
