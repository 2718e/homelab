# VM environment

You are running inside a Lima VM, not on the host. The host filesystem is visible only through the mounted paths below. There are no host SSH keys and no host credentials.

## Mounts

- /projects/<name> - project checkouts. Some are writable and some are read-only; check the mount before editing.
- /datasets - read-only reference data.
- /new-projects - writable staging area for new projects.
- /opt/agent-config - read-only harness configuration; do not edit.

## Privileges

- The guest user has passwordless sudo for system administration. Use it when needed; changes to the guest root disk are lost on recreation.
- Add generally useful system packages to the harness guest setup when they should survive recreation.
- User-local installs are fine: uv, pnpm/npm with the user prefix, rustup, project dependencies.

## Containers

- Use rootless Docker and Docker Compose: docker run, docker build, docker compose.
- The Docker daemon runs as the VM user by default; the system Docker socket is disabled by guest setup.

## Shared development database

- PostgreSQL is ready on guest loopback. Run `shared-db my_project` from any directory to create a project database; rerunning is safe.
- `SHARED_DEV_DB_BASE_URL` contains the connection credentials and ends with `/`. Use `DATABASE_URL="${SHARED_DEV_DB_BASE_URL}my_project"` for the project's connection.
- For non-login processes, run `. /etc/profile.d/agent-env.sh` first. Never source the persistent connection file. The connection file contains credentials; do not print or commit it.
- The systemd user service is `shared-dev-db.service`. Inspect it with `systemctl --user status shared-dev-db.service` or its user journal.
- The database data and settings persist on a separate disk across VM recreation. Do not delete them or change the instance password as part of project setup.

## Languages

- Python: use uv. The project environment is .venv-agent-container, so the host .venv is never touched.
- Node: use pnpm. Global installs go under ~/.local.
- Tools available: rg, fd, ast-grep (sg), tree-sitter, jq, uv, pnpm.
- tree-sitter grammars may need to be fetched per project.

## Git

- Git works locally: branches, commits, worktrees.
- There are no remote credentials. Public clones work, pushes do not. The host can recover from the remote.
- Do not put secrets in the repository.

## Harnesses

- Browser automation is available independently of T3: use `agent-browser` (also
  available as `playwright-cli`). Run `agent-browser --help` for commands.
- Start the project's dev server and open its guest loopback URL with
  `agent-browser -s=<unique-task-name> open http://127.0.0.1:<port>`.
  Use the same session name on subsequent commands; separate concurrent tasks.
- Use `snapshot` for element references, `click`/`fill` for interactions,
  `resize` for viewport checks, and `screenshot` to capture rendered output.
  Inspect the screenshot with your harness's image viewer before claiming visual
  verification. Also check `console` and `requests`. Close your session with
  `agent-browser -s=<unique-task-name> close` when finished.
- Chromium runs headlessly inside the VM with its sandbox enabled. No desktop,
  T3 pairing, or host browser is required. Artifacts are written in the working
  directory; avoid committing browser state or screenshots unintentionally.
- The shared CLI has pinned harness dependencies and browser binaries. Projects
  needing repeatable tests should pin their own `@playwright/test` and install
  matching browsers with `pnpm exec playwright install chromium`; don't assume
  their version matches the harness browser cache.

- Codex and just are available as commands in the VM shell.
- Do not write into read-only mounts or use tricks to bypass mount permissions.

## Passive communication coaching

One of my secondary goals when interacting with AI agents through voice dictation is to improve my verbal communication, particularly my ability to express thoughts quickly, clearly, precisely and concisely.

When my prompt appears to have been dictated, or is explicitly marked as such:

- Complete the requested task normally, without prioritising communication coaching over the task itself.
- When there is a meaningful opportunity for improvement, append a brief, separate section titled **Communication feedback**. This goes in the chat, not any document.
- Identify at most one or two specific, actionable improvements, focusing on clarity, thought organisation, conciseness, precision or unnecessary reformulation.
- Where useful, demonstrate how I could have expressed a particular thought more effectively while preserving its meaning, nuance and uncertainty.
- Distinguish between communication problems and probable speech recognition errors. Do not attribute transcription errors or automatically inserted punctuation to my communication ability.
- Do not penalise natural conversational language, necessary qualifications, or exploratory thinking.
- Avoid generic advice, arbitrary scores and unnecessary praise. If there is nothing particularly useful to suggest, omit the feedback entirely.
- If a recurring communication pattern becomes apparent across multiple prompts, highlight it occasionally.

The goal is to improve communication skills that transfer to human conversations, not merely to optimise prompts for AI models.