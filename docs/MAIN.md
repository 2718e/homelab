# Agent VM and persistent storage

See [host and LAN isolation](agentvm-network.md) for Linux firewall prerequisites. For an existing VM run `just restart`, then `just setup` and `just security-check`.

With Lima, uv, just, and virtiofsd installed on the host, run from this directory:

```sh
just setup
```

This creates the persistent 20 GiB `agvm-p` disk if missing, boots `agentvm`,
then runs guest setup and waits for PostgreSQL to become healthy. `just create`
is an alias. The first setup can take a while as it downloads packages and
builds the database image. The launcher reports when the VM is ready and guest
setup begins. If guest setup fails, rerun `just setup` on the same VM.

Use `just provision` to create or boot the VM with only the Lima bootstrap.
Once booted, `just setup` applies the current guest setup scripts from the
mounted checkout. From a guest shell, the equivalent setup command is
`bash /opt/agent-config/bin/setup-agent-vm`. Setup installs missing packages,
applies changed pinned versions or harness configuration, and leaves a healthy
database running. Use `just update-shared-dev-db` to fetch and apply database
source updates explicitly.

No `mountavm.yaml` is needed for the base VM and database. To add project mounts,
copy `mountavm.example.yaml` to `mountavm.yaml` and edit the paths before setup.
The guest fetches the public shared-dev-db repository when the database needs
initialization or the local image is missing. The launcher supplies
`/opt/agent-config` from this harness checkout. Keep the harness checkout
available while the VM runs, since its config mount is live. Do not mount the
active harness checkout as a writable project; use a separate clone instead.
Conflicting and overlapping mounts are rejected.

Lima waits up to 30 minutes for the VM to boot. Guest setup runs after this
wait. If boot times out, check `limactl list agentvm` before recreating the VM.
If it is running, inspect `limactl shell agentvm -- cloud-init status --long`
and `limactl shell agentvm -- sudo tail -100 /var/log/cloud-init-output.log`.

## Guest memory

The QEMU launcher used by `just setup`, `just start` and `just restart` enables
virtio balloon free-page reporting for `agentvm`. Debian can return free pages
to the Linux host automatically and reuse memory as demand grows, up to the
configured 8 GiB. The guest's page cache can still hold memory, and several VMs
can still exhaust the host's RAM if their workloads peak together.

Run `just restart` on the host to enable this for an existing instance. To
observe reclaim, compare the QEMU process's `Pss` in
`/proc/<DriverPID>/smaps_rollup` before, during and after a memory-heavy guest
workload. Get the PID with `limactl list --format '{{.DriverPID}}' agentvm`.
Allow a few seconds after the workload exits for the guest to report free pages.

## Harness configuration and skills

Guest setup builds **spud** (Skill Provisioner and UPdater) from the
[installer fork](https://github.com/2718e/skill-installer) and installs it as
`/usr/local/bin/spud`. Setup follows the `main` branch configured in
`agent-config/versions.env`.
Setup always fetches the published branch from GitHub and ignores local clones.
Run `spud --version` to see the installed commit.
Each setup run syncs `opinionated-setup`, `does-this-exist` and
`passive-verbal-communication-coaching`
into `~/.agents/skills` from the
[public skills repository](https://github.com/2718e/skills). Edit
`agent-config/skills.toml` to change the machine selection. To reapply it, run
`spud sync --config /opt/agent-config/skills.toml`. Sync runs without pruning,
so removing an entry leaves the installed skill in place. The machine manifest
is separate from the default personal manifest in `~/.claude/skills.toml`.

To edit the skills repository from the VM, add a local checkout as a writable
project mount in `mountavm.yaml`. For an existing VM, stop it and run
`just update-mounts` to apply mount changes.

Guest setup and `just sync-config` refresh Codex configuration and link the
VM-specific skills under `agent-config/skills/` into `~/.agents/skills/`.
Sync stops if a different skill already occupies the same path.
`just sync-config` skips the GitHub sync. Restart Codex after changing installed skills.

## Go development

The guest installs Debian's `golang-go` package, providing the Go compiler,
standard library, and tools. Its version follows the guest distribution. Run
`go version` to check it. `go install` places commands in `~/go/bin` by
default, which is on the login shell PATH; Go may download a newer toolchain
when a module requires one.

## Shared database

The VM provides a shared PostgreSQL server. See [shared_dev_db.md](shared_dev_db.md)
for connecting, refreshing it, and extensions.

## Remote access

New VMs have Tailscale installed, its daemon enabled, and Tailscale SSH
configured. The guest user is the Tailscale operator. Configure [tag:agentvm and access rules](agentvm-network.md#tailnet-access), then run `just tailscale-tag` on the host and
follow the sign-in link. A background service enables Tailscale SSH after
the VM connects; this can take a few seconds. Install Tailscale on your remote device and sign it
into the same tailnet, then connect using `ssh GUEST_USER@VM_TAILSCALE_NAME`.
The tailnet's network and SSH access rules must allow the connection.

Tailscale has an upstream issue where an operator configured before the first
login may still be denied access to `tailscale up` or `tailscale login`. If
that happens, run `just tailscale-tag` from the host. Tailscale state lives on the
persistent disk and survives recreation. Key expiry,
revocation or tailnet policy may still require reauthentication. Never run two
VMs using copies of the same Tailscale identity.

### T3 Code

The guest has a pinned T3 Code CLI and `just`. Log in to Codex as the guest
user, then start T3 from a guest shell or tmux session:

```sh
codex login --device-auth
t3 serve --tailscale-serve
```

Follow the pairing link or code shown by T3 on a device in the same tailnet.
Tailscale HTTPS and Serve must be enabled for your tailnet, and its policies
must permit access. Stop the foreground server with Ctrl-C; a tmux session can
keep it running after disconnect. Alternatively, use T3's desktop-managed SSH
connection over Tailscale. See the [T3 remote access guide](https://github.com/pingdotgg/t3code/blob/main/docs/user/remote-access.md).
T3 state, Codex login and sessions, and tmux sessions are lost on VM recreation;
Tailscale SSH and tmux remain available independently of T3.

## Persistence and lifecycle

`just stop` and `just start` handle normal use; the database starts at boot.
`just delete` removes only the VM. `just recreate` rebuilds guest state and
logins while retaining `agvm-p`, and refuses to delete an existing VM if its
persistent disk is missing. Both setup and recreation validate the proposed
configuration before creating disks or deleting an instance.

For a fresh database, stop the VM and run `just delete-persistent-disk` to permanently
delete the entire `agvm-p` disk, including all databases, credentials and the Tailscale identity.
`just nuke` asks for confirmation before deleting the VM first, then that disk.
Declining or providing no answer leaves both intact. Run `just setup` afterward
to create both from scratch. These commands do not affect a host-side database.

Lima keeps the disk under `LIMA_HOME`, rather than
`/media/dan/data/databases`; check available storage there. To choose another
initial size, run `just create-persistent-disk 40GiB` before `just setup`. The automatic
path never resizes or replaces an existing disk. Never delete `agvm-p` while its
data is needed. Back up PostgreSQL independently; a separate disk is not a backup.

The persistent disk stores:

- `tailscale/`: root-only Tailscale device state and credentials.
- `postgres18/`: PostgreSQL data, mounted at `/var/lib/postgresql` in the container.
- `config/shared-dev-db.env`: instance settings and generated password.
- `config/connection.env`: shell export of the connection base URL.
- `config/rootless-identity`: guest UID/GID and subordinate ID mapping.
- `shared-dev-db/`: a snapshot of the source repository's Compose file, Dockerfile and runtime scripts.

For database updates and migration safeguards, see
[shared_dev_db.md](shared_dev_db.md).

Use `just setup` to apply package, tool, and service changes to an existing VM.
After editing package pins, run `just update-packages` on the host to refresh
the harness pnpm lockfile and run setup. Review and commit both manifest and
lockfile changes. Codex and its platform binaries are exempt from pnpm's
minimum release age; other packages retain the configured or default policy.
T3 is installed using npm from the version in `agent-config/versions.env`, so
the pnpm policy does not apply to it. Restart running T3 and Codex processes to
use updated binaries. This command applies pins; it does not discover newer
versions. It also runs the other normal setup steps.
Changes to the Lima definition, such as boot provisioning, apply when creating
a new instance. Use `just update-mounts` for shared directory mount changes in
a stopped VM, then `just start` to use them.

To add a guest capability, wire its setup into
`agent-config/bin/setup-agent-vm` or `agent-config/bin/setup-system` for root
operations. Check for the desired state before downloading packages, replacing
files, or restarting a service. Keep `provision/system.sh` limited to the
bootstrap that lets the guest user run setup with sudo.

## Runtime and troubleshooting

The guest user has passwordless sudo, including when running Codex. Guest root
can read or change persistent Tailscale credentials and databases, modify guest
security settings, and interact with mounted projects. Take care when deciding
which host directories to mount into the VM.

Docker and Compose default to rootless Docker as the guest user. The system
daemon and socket are initially masked; a user with sudo can change that. User
lingering starts the rootless services at boot.

The systemd user service checks the persistent mount and configuration, then
waits for Compose health. It retries failed startup; the container's own restart
policy is disabled to prevent Docker starting it before the disk is mounted.
To restart after a container crash, run
`systemctl --user restart shared-dev-db.service` in the guest.

```sh
just doctor
just shell
systemctl --user status docker.service shared-dev-db.service --no-pager
journalctl --user -u shared-dev-db.service
```

`docker info --format '{{json .SecurityOptions}}'` should include `rootless`.
`sudo -n true` should succeed, while `docker -H unix:///var/run/docker.sock info`
should fail under the default rootless configuration.
A writable project mount can be tested by creating a throwaway file directly and
in a rootless container, then comparing numeric owners with `stat` on host and
guest. Images running as non-root may produce subordinate IDs; test your actual
project images.

Run `just test` for host-side tests. They check mount merging, setup reruns, and
refusal before destructive recreation. A full persistence check requires Lima:
create a project database and test table, run `just recreate`, then query it in
the new VM. Recreation deletes the primary VM disk and logins.

### Transition from the old disk

The disk is named `agvm-p` so its `lima-` prefixed ext4 label fits in
16 bytes. Some Lima versions can silently reformat longer-named disks on boot.
In particular, `agentvm-persist` is affected: do not restart a VM using it.
The old `agentvm-persist` and `agentvm-db` disks and the existing instance are
not renamed or deleted automatically. The setup, recreate, start and restart
helpers refuse to proceed while either legacy disk exists. Direct `limactl`
commands bypass that guard.

If the current database and Tailscale identity on `agentvm-persist` are not
needed, stop and delete the old VM, delete that disk, then create the new setup:

```sh
limactl stop agentvm
limactl delete --force agentvm
limactl disk delete agentvm-persist
just setup
```

These commands permanently discard the old guest, its logins and old disk
contents. Enroll Tailscale once on the new VM. If the old disk is `agentvm-db`,
substitute that name in the disk deletion command. If data or the Tailscale
identity is needed, back it up while the current VM is still running before
stopping it. Migration is not automated. The legacy `pgdata` disk is untouched.
