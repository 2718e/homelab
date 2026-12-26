---
name: vm-browser-testing
description: Use agent-browser in the Lima agent VM to verify frontend changes, test interactions, inspect layouts or debug browser behaviour.
---

# Browser testing in the VM

- Run `agent-browser --help` for commands. The same CLI is available as `playwright-cli`.
- Start the project's dev server and open its guest loopback URL with
  `agent-browser -s=<unique-task-name> open http://127.0.0.1:<port>`.
  Use the same session name on subsequent commands; separate concurrent tasks.
- Use `snapshot` for element references, `click`/`fill` for interactions,
  `resize` for viewport checks, and `screenshot` to capture rendered output.
  Inspect the screenshot with your harness's image viewer before claiming visual
  verification. Also check `console` and `requests`. Close your session with
  `agent-browser -s=<unique-task-name> close` when finished.
- Chromium runs headlessly inside the VM with its sandbox enabled. Artifacts are written in the working
  directory; avoid committing browser state or screenshots unintentionally.
- The shared CLI has pinned harness dependencies and browser binaries. Projects
  needing repeatable tests should pin their own `@playwright/test` and install
  matching browsers with `pnpm exec playwright install chromium`; don't assume
  their version matches the harness browser cache.
