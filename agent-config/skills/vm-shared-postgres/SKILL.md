---
name: vm-shared-postgres
description: Use when creating a project database, configuring a PostgreSQL connection or troubleshooting the shared PostgreSQL service in the Lima agent VM.
---

# Shared development database

- PostgreSQL is ready on guest loopback. Run `shared-db my_project` from any directory to create a project database; rerunning is safe.
- `SHARED_DEV_DB_BASE_URL` contains the connection credentials and ends with `/`. Use `DATABASE_URL="${SHARED_DEV_DB_BASE_URL}my_project"` for the project's connection.
- For non-login processes, run `. /etc/profile.d/agent-env.sh` first. Never source the persistent connection file. The connection file contains credentials; do not print or commit it.
- The systemd user service is `shared-dev-db.service`. Inspect it with `systemctl --user status shared-dev-db.service` or its user journal.
- The database data and settings persist on a separate disk across VM recreation. Do not delete them or change the instance password as part of project setup.
