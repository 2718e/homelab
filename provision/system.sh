#!/bin/bash
# Bootstrap guest administration so setup can run after Lima reports ready.
set -euo pipefail
AGENT_USER="{{.User}}"
# Grant the guest user passwordless sudo, regardless of Lima's sudo group or
# cloud-init policy. Validate the rule before installing it.
sudo_rule=$(mktemp)
trap 'rm -f "$sudo_rule"' EXIT
printf '%s ALL=(ALL:ALL) NOPASSWD: ALL\n' "$AGENT_USER" > "$sudo_rule"
visudo -cf "$sudo_rule"
install -o root -g root -m 0440 "$sudo_rule" /etc/sudoers.d/99-agentvm-user
visudo -c
if ! su - "$AGENT_USER" -c 'sudo -n true' > /dev/null 2>&1; then
    echo "passwordless sudo is unavailable for $AGENT_USER" >&2
    exit 1
fi
