# Host-side helpers for the Lima agent harness VM.
set shell := ["bash", "-uc"]

default:
    @just --list

# Create the persistent disk once. Never run this to replace an existing disk.
create-persistent-disk size="20GiB":
    limactl disk create agvm-p --size {{size}}

# Create or start the VM and run all guest setup steps.
setup:
    scripts/guard-network uv run --locked --directory scripts python -m vm_tools.start_vm setup ../mountavm.yaml

# Resolve edited harness pins and apply all configured package versions to the VM.
update-packages:
    pnpm --dir agent-config/harness install --lockfile-only
    @just setup

# Backwards-compatible name for the complete setup.
create: setup

# Create or start the VM with only the Lima bootstrap.
provision:
    scripts/guard-network uv run --locked --directory scripts python -m vm_tools.start_vm provision ../mountavm.yaml

start:
    uv run --locked --directory scripts python -m vm_tools.start_vm check-disk
    scripts/guard-network limactl start --timeout=30m agentvm

stop:
    limactl stop agentvm

restart:
    uv run --locked --directory scripts python -m vm_tools.start_vm check-disk
    -limactl stop agentvm
    scripts/guard-network limactl start --timeout=30m agentvm

# Delete, recreate, and set up the VM. Guest state and auth are lost; the separately
# created agvm-p disk is retained. Ensure it exists before deleting the VM.
recreate:
    scripts/guard-network uv run --locked --directory scripts python -m vm_tools.start_vm recreate ../mountavm.yaml

delete:
    limactl delete --force agentvm

# Permanently delete databases, credentials and Tailscale identity. Stop the VM first.
delete-persistent-disk:
    limactl disk delete agvm-p

# Permanently delete the VM and its persistent disk.
[confirm("Permanently delete agentvm AND agvm-p, including databases, credentials and Tailscale identity?")]
nuke:
    @just delete
    @just delete-persistent-disk

shell:
    limactl shell agentvm

status:
    limactl list agentvm

# Sync mountavm.yaml into the stopped instance. Fails if the VM is running.
update-mounts:
    uv run --locked --directory scripts python -m vm_tools.update_mounts agentvm ../mountavm.yaml
    @echo "Mounts updated. Run 'just start'."

# Refresh harness configuration in the guest.
sync-config:
    limactl shell agentvm bash /opt/agent-config/bin/sync-agent-config

# Fetch and build the database source in a running VM, then restart its service.
update-shared-dev-db:
    limactl shell agentvm bash /opt/agent-config/bin/setup-shared-dev-db

# Show the installed tools and the most recent cloud-init status.
doctor:
    limactl shell agentvm bash -lc 'id; for tool in skills just t3 codex agent-browser playwright-cli ast-grep tree-sitter node pnpm uv go docker tmux tailscale; do printf "%s: " "$tool"; command -v "$tool" || true; done; printf "passwordless sudo: "; if sudo -n true; then echo available; else echo unavailable; fi; docker compose version; findmnt /mnt/lima-agvm-p; cloud-init status --long || true'

snapshot:
    limactl snapshot create agentvm --tag baseline

# Run host-side Python tests.
test:
    uv run --locked --directory scripts python -m unittest discover -s tests

# Run the slow nested KVM and Docker integration test in the agent VM.
test-nested:
    limactl shell agentvm -- /usr/bin/sg kvm -c 'bash /opt/agent-config/bin/nested-vm-smoke'

# Validate the standalone browser harness in a nested Debian 13 VM.
test-browser:
    limactl shell agentvm -- /usr/bin/sg kvm -c 'bash /opt/agent-config/bin/nested-browser-smoke'

# Test the QEMU firewall in a disposable Linux network namespace.
test-network:
    scripts/test-network

# Format and lint shell and Python sources in place.
lint:
    uv run --locked --project scripts --group lint bash scripts/lint

# Apply formatting and lint fixes, then run the unit tests.
check: lint test

# Compare the live host guard with current LAN routes and audit the guest.
security-check:
    scripts/security-check

# Enroll with the dedicated machine tag after configuring tailnet policy.
tailscale-tag:
    limactl shell agentvm -- sudo tailscale login --advertise-tags=tag:agentvm --ssh

# Refresh the QEMU firewall after LAN prefix changes without rebooting.
refresh-network:
    scripts/guard-network true
