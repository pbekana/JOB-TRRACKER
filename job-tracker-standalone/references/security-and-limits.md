# Security and Limits

**Input Validation, Constraints, and Security Considerations**

## Field Length Limits

All string fields have maximum lengths to prevent unbounded growth and resource exhaustion.

| Field | Max Length | Context |
|-------|-----------|---------|
| `company` | 150 chars | Application or Kanban |
| `jobTitle` | 150 chars | Application |
| `title` | 200 chars | Kanban card |
| `description` | 50,000 chars | Application (job description) |
| `resume` | 512 chars | Path to resume file |
| `coverLetter` | 512 chars | Path to cover letter file |
| `appLink` | 1,024 chars | URL to job posting |
| `imageUrl` | 512 chars | Path to Kanban card image |
| `notes` | 20,000 chars | Application or Kanban |
| `timezone` | 64 chars | IANA timezone identifier |

## URL Validation

### Application Link (`--app-link`)

- Must start with `http://` or `https://`
- No embedded credentials (username/password in URL)
- No URL fragments (`#`)
- No query strings beyond job ID
- Max 1,024 chars

**Examples:**
- ✓ `https://jobs.acme.com/backend-123`
- ✓ `http://localhost:3000/jobs/123`
- ✗ `https://user:pass@jobs.acme.com/backend-123` (embedded credentials)
- ✗ `ftp://jobs.acme.com/backend-123` (not http/https)
- ✗ `javascript:alert('xss')` (injected JavaScript)

### Image URL (`--image-url`)

- Relative paths allowed: `/path/to/logo.png` (but no `..` to escape directory)
- Absolute URLs: `https://...` or `http://...`
- Max 512 chars

**Examples:**
- ✓ `/logos/acme.png`
- ✓ `https://cdn.example.com/logo.png`
- ✗ `../../etc/passwd` (escaping parent directories)
- ✗ `/images/../../../etc/passwd` (traversal via `..`)

## Date and Time Format

### Interview Date

- Format: `YYYY-MM-DD`
- ISO 8601 date standard
- Example: `2026-12-25` (Christmas 2026)

**Validation:**
- Year: 1900–2099
- Month: 01–12
- Day: 01–31 (checked against month)
- Invalid dates rejected: `2026-02-30` (no such date)

### Interview Time

- Format: `HH:mm` (24-hour)
- Example: `14:30` (2:30 PM)
- Example: `09:00` (9:00 AM)

**Validation:**
- Hour: 00–23
- Minute: 00–59
- Invalid times rejected: `25:00`, `12:60`

**Constraint:** `interviewTime` requires a non-empty `interviewDate`. You cannot set a time without a date.

## Status Validation

### Application Statuses

- `APPLIED`: Application submitted; awaiting response
- `INTERVIEWING`: In interview process
- `OFFER`: Offer received
- `HIRED`: Offer accepted
- `REJECTED`: Application rejected

Allowed values (case-sensitive): exactly as listed above.

### Kanban Statuses

- `APPLIED`: Card entered pipeline
- `PHONE_SCREEN`: Phone or recruiter screening stage
- `INTERVIEWING`: Active interview
- `OFFER`: Offer stage
- `REJECTED`: Rejected
- `HIRED`: Hired

Allowed values (case-sensitive): exactly as listed above.

## File Path Validation

### Absolute Paths Required

The `--data` path MUST be absolute (start with `/` on Linux/Mac or `C:\` on Windows).

**Examples:**
- ✓ `/home/user/job-tracker/data.json`
- ✓ `/Users/alice/job-search/tracker.json`
- ✓ `C:\Users\bob\jt-data.json`
- ✗ `./data.json` (relative)
- ✗ `~/data.json` (not absolute, though `~` is expanded to home dir)
- ✗ `data.json` (relative)

### No Directory Traversal

Paths cannot contain `..` to prevent escaping the intended directory.

**Examples:**
- ✓ `/home/user/data.json`
- ✗ `/home/user/../../../etc/passwd` (escaping via `..`)

### Resume and Cover Letter Paths

- No validation that files exist
- No validation of file type (PDF, DOCX, etc.)
- Treated as strings; your responsibility to maintain correct paths

**Security note:** Do not store absolute paths to sensitive files. If you accidentally paste `/home/user/.ssh/id_rsa` as a resume path, it will be stored in plain text.

## Timezone Validation

Timezone must be a valid IANA ZoneId (e.g., `America/New_York`, `Europe/London`).

**Valid examples:**
- `UTC`
- `America/New_York`
- `Europe/London`
- `Asia/Tokyo`
- `Australia/Sydney`

**Invalid examples:**
- `EST` (ambiguous; use `America/New_York` or `US/Eastern`)
- `GMT` (ambiguous; use `UTC`)
- `invalid/timezone`
- Spaces or special chars

The timezone is used for:
- Filtering upcoming interviews relative to local time
- Display purposes in future versions

**Note:** The skill stores all timestamps in UTC internally. The timezone is for local display only.

## Security Considerations

### 1. Plain-Text Storage

Your `data.json` is a plain JSON file. Anyone with read access to your filesystem can see:
- Company names and job titles
- Interview dates and times
- Notes, URLs, and file paths
- Attached resume and cover letter paths

**Mitigation:**
- Set file permissions: `chmod 600 data.json` (read/write for owner only)
- Encrypt the filesystem: Use LUKS, BitLocker, or FileVault
- Use `chmod 700` on the parent directory

### 2. No Secrets in Notes

If you paste passwords, API keys, or tokens into the `--notes` field, they will be stored in plain text.

**Mitigation:**
- Never paste secrets into application or notes fields
- Review notes before saving
- If you accidentally saved a secret, edit the file carefully or delete the problematic application

### 3. No HTTPS Validation

The skill does not verify SSL certificates for `--app-link` URLs. If you provide a URL, it is stored as-is without verification.

**Mitigation:**
- Use trusted job posting URLs
- Verify URLs manually before pasting

### 4. File Locking Limitations

File locking works on modern filesystems but not reliably on:
- Network shares (NFS, SMB)
- Cloud-synced folders (Dropbox, OneDrive, Google Drive)
- Some virtual filesystems

**Mitigation:**
- Keep your data file on a local, modern filesystem (ext4, NTFS, APFS)
- Do not store on network shares or cloud-synced folders if you have concurrent updates
- Test on your system before relying on locking

### 5. Backup Copies

The skill creates automatic backups (`data.json.bak.1`, `.bak.2`, `.bak.3`) with file mode `0600`. However, backups are not encrypted and are vulnerable to the same access-control issues.

**Mitigation:**
- Keep backups in a secure location
- Regularly delete old backups outside the retention window
- Consider encrypting backups separately

## Input Validation Examples

### Valid Create-App Call

```bash
python3 jt.py --data /home/user/data.json create-app \
  --company "Acme Corp" \
  --job-title "Engineer" \
  --app-link "https://jobs.acme.com/123" \
  --interview-date 2026-12-25 \
  --interview-time 14:30 \
  --notes "Referred. Salary: $150k-$180k." \
  --status APPLIED
```

**Validation results:** ✓ All fields within limits and correct format.

### Invalid Create-App Calls

```bash
# Company too long (exceeds 150 chars)
python3 jt.py --data /home/user/data.json create-app \
  --company "$(printf 'A%.0s' {1..200})" \
  --job-title "Engineer"
# Error: company too long (exit 2)

# Invalid date format
python3 jt.py --data /home/user/data.json create-app \
  --company "Acme" \
  --job-title "Engineer" \
  --interview-date "12/25/2026"  # Should be YYYY-MM-DD
# Error: interviewDate: format YYYY-MM-DD (exit 2)

# Time without date
python3 jt.py --data /home/user/data.json create-app \
  --company "Acme" \
  --job-title "Engineer" \
  --interview-time 14:30  # No date!
# Error: interviewTime: requires interviewDate (exit 2)

# Relative data path
python3 jt.py --data ./data.json create-app \
  --company "Acme" \
  --job-title "Engineer"
# Error: data path must be absolute: ./data.json (exit 2)

# Invalid URL
python3 jt.py --data /path/data.json create-app \
  --company "Acme" \
  --job-title "Engineer" \
  --app-link "ftp://jobs.acme.com"
# Error: appLink: must start with http:// or https:// (exit 2)
```

## Exit Codes and Error Types

| Exit Code | Error Type | Meaning |
|-----------|-----------|---------|
| `0` | Success | Command succeeded |
| `1` | Runtime Error | I/O error, file not found, app not found, locking failure, database corruption |
| `2` | Validation Error | Invalid input, missing required fields, out-of-range values, bad format, permission denied (delete without --yes) |

**Usage:**
- Exit 1 means something went wrong at runtime (file I/O, state inconsistency)
- Exit 2 means you used the tool incorrectly (bad input, missing flags)

## Recommended Security Practices

1. **Protect your data file:**
   ```bash
   chmod 600 /path/to/data.json
   chmod 700 /path/to/parent-directory
   ```

2. **Encrypt the filesystem:**
   - Linux: `cryptsetup` (LUKS)
   - macOS: FileVault
   - Windows: BitLocker

3. **Regular backups:**
   ```bash
   cp /path/data.json /backup/data.json.$(date +%Y%m%d).bak
   chmod 600 /backup/data.json.*.bak
   ```

4. **Never store secrets:**
   - Do not paste passwords, tokens, or API keys into notes or any field
   - Keep secret URLs (private job boards) out of `--app-link`

5. **Validate before pasting:**
   - Verify URLs are legitimate job postings
   - Check file paths exist and are readable before recording them

---

**Last updated:** 21 December 2026  
**Phase:** 1 (Core implementation)
