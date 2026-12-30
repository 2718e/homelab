# Browser capability for agents

VM creation installs the pinned `@playwright/cli` harness dependency and its
matching Chromium and Firefox binaries, Linux libraries and fonts. `agent-browser` and
`playwright-cli` are available in `/usr/local/bin`, including in non-login
shells. The browser runs headlessly inside the guest with its sandbox enabled.
No T3 session, MCP connection, host browser, desktop or display server is needed.

The wrapper sets the browser cache to `/opt/harness/browsers` and defaults to
Chromium. Both the harness packages and downloaded browsers are root-owned.
The exact dependency graph is in the harness lockfile; the upstream CLI may
depend on a prerelease Playwright version, which is pinned there too. Install
the browser through the CLI that will use it to keep the revisions aligned.

## Agent workflow

Start the frontend server in the guest, then use a unique session for the task:

```sh
agent-browser -s=my-task open http://127.0.0.1:5173
agent-browser -s=my-task snapshot
# Use the current snapshot's element references for click/fill commands.
agent-browser -s=my-task resize 390 844
agent-browser -s=my-task screenshot
agent-browser -s=my-task console
agent-browser -s=my-task requests
agent-browser -s=my-task close
```

Run `agent-browser --help` or `agent-browser <command> --help` for details.
The provisioned agent instructions describe this workflow. Any agent with shell
access can use the CLI; visual assessment also requires its harness to support
viewing the resulting image. DOM assertions and screenshot generation alone
do not establish that a design looks correct.

Artifacts and session metadata can appear under `.playwright` and
`.playwright-cli` in the working directory. Keep them out of commits unless
they are intentional project artifacts. Use separate sessions for concurrent
tasks and close only your own sessions.

## Firefox and extensions

Use a separate session for a Firefox page test. Chromium remains the default.

```sh
agent-browser -s=my-task-ff open http://127.0.0.1:5173 --browser=firefox
agent-browser -s=my-task-ff snapshot
agent-browser -s=my-task-ff close
```

For extension tests, provisioning also installs Debian Firefox ESR. Point
Mozilla's `web-ext` at the directory containing the built `manifest.json`.
From the project root, for example, run

```sh
MOZ_HEADLESS=1 pnpm dlx web-ext@10.10.0 run --firefox=/usr/bin/firefox-esr --source-dir=dist --start-url=http://127.0.0.1:5173
```

The first run needs network access to fetch the tool. Use `pnpm exec web-ext`
instead if the project pins it. This launches a separate temporary profile.
Check for an extension-specific effect, such as a request to a local test
server, then stop the runner with Ctrl+C. A successful Playwright page test
alone does not verify that the extension loaded or ran.

## Project tests

The shared CLI provides interactive browser automation without adding a
dependency to every frontend project. Projects that need repeatable tests
should separately pin `@playwright/test`, keep their test configuration and
baselines in the repository, and install their matching browsers:

```sh
pnpm exec playwright install chromium firefox
pnpm exec playwright test
```

The wrapper's browser cache setting applies only to the CLI process and its
children. Project commands use their own normal Playwright cache. Include a
Firefox project in the test configuration to exercise that browser.

## Applying to existing VMs

New VMs receive this during system provisioning. `just sync-config` alone does
not install packages or browsers. In an existing VM, run the installer from an
updated agent-config mount, or from this checkout's `agent-config` directory:

```sh
sudo bash /opt/agent-config/bin/setup-agent-harness
```

This requires the provisioned Node and pnpm. It refreshes the frozen harness
dependencies and browser installation. Recreating the outer VM is unnecessary
for this targeted update.

## Nested validation

From the host use `just test-browser`. From inside the outer VM and this
checkout, use:

```sh
bash agent-config/bin/nested-browser-smoke
```

The check needs KVM access, network access, about 3 GiB of available RAM and a
16 GiB virtual disk. It owns `~/.lima-nested-browser`, refuses to use an
unmarked home or running instance, mounts agent-config read-only, and stops
its guest on exit. It uses Debian 13, the pinned Node/pnpm versions and the
same `setup-agent-harness` and `setup-agent-browser` scripts as provisioning.
It exercises browser setup twice and runs as the ordinary guest user with
the wrapper environment initially unset.

The test serves a local page, clicks a button, asserts desktop/mobile CSS,
saves screenshots and diagnostics, and checks Chromium's launch arguments for
sandbox use. It also verifies the Firefox user agent and button interaction
and checks that Firefox ESR reports its version. Artifacts are copied to
`~/.local/state/agent-browser-smoke` in the outer VM. This validates the browser
and harness installation, not the full outer VM's database, Docker, Tailscale
or authentication provisioning. The separate existing `test-nested` Docker
check is unchanged.

## Validation record: 2026-12-06

The clean starting checkout matched public GitHub `main` at
`0fad38977cb35418c5af74c17e1ee41f71afe00d`. Changes were made on
`feat/agent-browser`.

- `just test`: all 26 existing tests passed.
- Shell syntax checks and `git diff --check`: passed.
- Frozen harness lockfile verification: passed.
- `bash agent-config/bin/nested-browser-smoke`: passed in a newly created
  Debian 13 guest with KVM acceleration. Both initial browser setup and its
  second invocation succeeded.
- The ordinary guest user opened a guest-local HTTP page, clicked its button,
  checked desktop/mobile computed CSS, and saved 1280×720 and 390×844 PNGs.
  Both images were inspected and rendered as expected. Browser console output
  reported zero errors and warnings. Chromium launch arguments did not contain
  `--no-sandbox`.
- Screenshots and diagnostics were copied to
  `/home/dan.guest/.local/state/agent-browser-smoke` in the outer VM. The full
  run log is `/tmp/homelab-nested-browser.log`. The nested guest was confirmed
  stopped after completion.

The first run took about eleven minutes, mostly initial VM and package setup.
Lima emitted an experimental virtiofs warning and a forwarding warning for an
already-used local port 5355; neither prevented boot or browser verification.
The outer VM's live harness was not upgraded during this test. Apply the
existing-VM installer above, or recreate through normal provisioning, to enable
the commands there. Full outer-VM provisioning was not rerun.
