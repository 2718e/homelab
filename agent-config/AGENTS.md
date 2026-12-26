# VM environment

You are inside a Lima VM. Host access is limited to mounted paths.
Host SSH keys and credentials are unavailable.

## Filesystem

- `/projects/<name>` contains project checkouts. Check mount permissions before editing.
- `/datasets` contains read-only reference data.
- `/new-projects` is writable staging space for new projects.
- `/opt/agent-config` contains read-only harness configuration.
- Respect mount permissions. Never attempt to bypass them.

## System administration

- Passwordless sudo is available. Guest root disk changes are lost on VM recreation.
- Add generally useful system packages to guest provisioning if they should survive recreation.
- User-local installations and project dependencies are fine.
- Use rootless Docker and Docker Compose without sudo.

## Development

- Use uv for Python. Keep project environments in `.venv-agent-container` to protect the host `.venv`.
- Use pnpm for Node. Global installations go under `~/.local`.
- Available tools include rg, fd, ast-grep, tree-sitter, jq, just and codex.
- Git has no remote credentials. Public clones work. Never commit secrets.

## Shared services

- Persistent PostgreSQL runs on guest loopback. Use the `vm-shared-postgres` skill for setup and troubleshooting.
  Never expose credentials, delete shared data or change the instance password during project setup.
- Headless Chromium is available through `agent-browser`. Use the `vm-browser-testing` skill for browser verification.

## Communication preferences

When a prompt appears dictated or is explicitly marked as such, use the
`passive-verbal-communication-coaching` skill alongside the primary task.
