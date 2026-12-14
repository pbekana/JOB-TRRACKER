# Deployment Guide

This document covers environment configuration required to run the JOB-TRRACKER
Spring Boot application in production.

---

## JWT Secret (`JWT_SECRET`)

### What it does

The backend signs and verifies every authentication token (JWT) using an HMAC-SHA256
key derived from this secret. The key is read at startup via `application.properties`:

```properties
app.jwt.secret=${JWT_SECRET:}
```

### Development vs. production behaviour

| Scenario | Behaviour |
|---|---|
| `JWT_SECRET` is not set (empty) | A random 32-byte key is generated at startup. All existing tokens are invalidated every time the server restarts. Fine for local development. |
| `JWT_SECRET` is set to a fixed value | The same key is used across restarts. Users stay logged in after a redeploy. Required for production. |

### Minimum length

The secret must be at least **32 bytes** (64 hex characters if you generate it as hex).
The application validates this at startup and refuses to start if the value is too short.

### How to generate a secure value

```bash
openssl rand -hex 32
```

This produces a 64-character hex string representing 32 random bytes, for example:

```
a3f1c2e4b5d6a7f8c9e0b1d2f3a4c5e6d7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2
```

### How to supply it

Set the environment variable before starting the server:

```bash
export JWT_SECRET=a3f1c2e4b5d6a7f8c9e0b1d2f3a4c5e6d7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2
./mvnw spring-boot:run
```

Or in a systemd unit, Docker Compose file, or cloud secret manager — anywhere
that injects environment variables at process start. **Never put the secret value
inside `application.properties` or commit it to version control.**

---

## Token expiration (`app.jwt.expiration-ms`)

Default: `86400000` milliseconds = 24 hours.

Override if needed:

```bash
export APP_JWT_EXPIRATION_MS=3600000   # 1 hour
```

---

## Google OAuth (`GOOGLE_CLIENT_ID`)

Required only if Google sign-in is enabled. Set the OAuth 2.0 client ID from the
Google Cloud Console:

```bash
export GOOGLE_CLIENT_ID=<your-client-id>.apps.googleusercontent.com
```

---

## Notes on `application.properties`

- The committed `src/main/resources/application.properties` uses `${VAR:}` syntax
  throughout so that every secret is injected from the environment and no sensitive
  value is stored in the repository.
- Do not add plaintext secrets to `application.properties` or its variants.

---

## Quick-start checklist for a new deployment

1. `export JWT_SECRET=$(openssl rand -hex 32)`
2. `export GOOGLE_CLIENT_ID=...` (if Google OAuth is in use)
3. `./mvnw package -DskipTests`
4. `java -jar target/job-tracker-*.jar`
