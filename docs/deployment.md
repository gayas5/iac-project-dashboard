# Deployment Guide

## Local Preview

```powershell
cd "\\INBANDC01\DFSCommon$\04_PROJECT\EDA_UDT\IAC Project Dashboard"
python server.py
```

Open `http://127.0.0.1:8765`.

## Configuration

| Environment Variable | Default | Purpose |
| --- | --- | --- |
| `DDMS_HOST` | `127.0.0.1` | Bind address |
| `DDMS_PORT` | `8765` | HTTP port |
| `DDMS_SECRET` | development value | Token signing secret. Change for every non-local deployment. |
| `DDMS_DATA_DIR` | `<project>/data` | SQLite data directory. Override to run an isolated instance (tests, staging) without touching another instance's database. |

## Schema Migration on Deploy

`server.py` stores a schema version in the `meta` table. If the deployed code's `SCHEMA_VERSION` doesn't match the on-disk database, the existing database file is renamed to `iac_platform.db.bak-<timestamp>` in the same data directory (never deleted, with a retry-and-copy fallback if the file is briefly locked) and a fresh database is created and reseeded automatically before the server starts accepting connections. On a shared/network-mounted data directory, ensure only one server process targets a given `DDMS_DATA_DIR` at a time during a version bump, since the old process holding the file open can delay (though not break, thanks to the retry) the migration. Backup files accumulate across version bumps by design — schedule periodic cleanup of old `.bak-*` files as an operational task.

## Production Hardening

1. Replace the local Python HTTP server with FastAPI or NestJS behind Nginx.
2. Move SQLite to PostgreSQL.
3. Put `DDMS_SECRET` in a secret manager.
4. Enable HTTPS and secure cookies.
5. Add SSO through Azure AD, Okta, LDAP, or Google SSO.
6. Add MFA for Admin, Head, and Lead roles.
7. Add object storage for documents and attachments.
8. Add background workers for report generation, notifications, and connector sync.
9. Add observability: structured logs, metrics, traces, audit retention, and alerting.
10. Run load testing before scaling beyond pilot users.

## Docker Roadmap

A production Docker setup should include:

- `web`: React or Next.js frontend.
- `api`: FastAPI or NestJS backend.
- `db`: PostgreSQL.
- `worker`: report, notification, connector, and AI jobs.
- `nginx`: TLS termination and static asset caching.
- `storage`: S3-compatible object store or enterprise file connector.