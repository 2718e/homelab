# Security review

**The VM provides meaningful isolation, but I would currently treat it as a trusted workstation with access to sensitive infrastructure.** A compromised agent, development dependency or sufficiently privileged remote session could have consequences well beyond the VM.

I reviewed the repository at commit `6c9b9be` and inspected the running guest's configuration, listening services, Tailscale policy and filesystem mounts. This was a defensive, read-only review. I haven't changed anything.

## Executive summary

| Finding | Risk | Priority |
|---|---|---|
| Broad tailnet network permissions and exposed development services | High | Immediate |
| Writable host checkouts provide a path back to host execution | High | Immediate |
| Guest compromise can survive VM recreation | High | Immediate |
| Host network isolation leaves LAN and other network destinations accessible | High | High |
| Every agent effectively has guest root | High | High |
| Tailscale identity and application credentials share the agent's security boundary | High | High |
| Unpinned dependencies and provisioning supply chain | Medium–High | High |
| Automatic port forwarding expands the host's exposure | Medium | Medium |
| Firewall protection depends on the correct launch procedure | Medium | Medium |
| Shared database and backups lack independent isolation | Medium–High | High |

The severity ratings reflect potential impact in your environment, assuming a compromised agent, dependency or tailnet device. They aren't claims that an exploitation attempt succeeded.

## 1. What happens if someone gets access to the tailnet?

I checked the running VM, which revealed more than the repository alone.

### Current exposure

| Service | Listening address | Tailnet exposure |
|---|---|---|
| Tailscale SSH | Port 22 | Enabled, subject to SSH policy |
| T3 Code | Loopback 3773 | Published through Tailscale Serve on 443 |
| Python HTTP server | Loopback 4183 | Published through Tailscale Serve on 8443 |
| Vite development server | All interfaces, 5173 | Directly reachable under current network permissions |
| PostgreSQL | Loopback 5432 | No direct tailnet exposure observed |

I also confirmed that Tailscale Funnel is disabled, which is good. The Serve endpoints are intended for the tailnet.

### High — Broad tailnet access

The effective network filter delivered to this VM permits all destination ports from very broad Tailscale address ranges. The guest firewall also accepts incoming traffic from `tailscale0`.

That means newly started development servers can become accessible to other permitted tailnet devices without an explicit decision to publish them.

The running Vite server is a concrete example. The Python HTTP server is another example of a service published without its own application authentication.

This matters because development servers frequently assume a trusted environment.

### SSH is better protected

The effective SSH policy I inspected:

- Restricts connections to specific node addresses.
- Requires a Tailscale authentication check.
- Allows root and ordinary Unix accounts for matching principals.

There was one visible peer, belonging to the same owner.

**An arbitrary tailnet member does not automatically have an SSH shell under the policy I observed.** However, compromise of an authorized device or account is substantially more serious.

Tailscale separates network permissions from SSH authorization, and its check mode can require periodic or per-connection authentication. [Tailscale SSH documentation](https://tailscale.com/docs/features/tailscale-ssh)

The project also explicitly enables SSH, including a service to re-enable it after enrollment, in [setup-system:155–193](/projects/homelab_a/agent-config/bin/setup-system:155).

### Recommendations

I would make the following tailnet changes first.

- Give the VM a dedicated identity such as `tag:agentvm`, with tightly controlled tag ownership.
- Replace broad network access with explicit grants.
- Permit SSH and T3 only from designated administrative devices.
- Require SSH reauthentication on every connection if practical.
- Restrict SSH to the intended guest account.
- Deny inbound access to development ports by default.
- Review the existing Serve endpoint on 8443 and remove it when unnecessary.
- Enable strong MFA and device approval for the tailnet.
- Add policy tests covering both permitted and forbidden connections.

The desired policy would look approximately like this.

| Source | Destination | Permission |
|---|---|---|
| Trusted administrative devices | Agent VM SSH | Allow with reauthentication |
| Trusted administrative devices | Agent VM T3 HTTPS | Allow |
| Other tailnet devices | Agent VM | Deny |
| Agent VM | Host administration services | Deny |
| Agent VM | Other tailnet infrastructure | Deny by default |
| Agent VM | Explicitly required services | Allow individually |

I'd also add a guest firewall as defence in depth against accidental exposure. Guest root can remove that firewall, so it cannot provide the ultimate containment boundary.

## 2. If someone compromises the VM, can they compromise the host?

**Potentially, yes. The most concerning path is through shared files.** It doesn't require a hypervisor vulnerability.

### High — Writable host checkouts

Your example configuration explicitly allows writable project mounts in [mountavm.example.yaml](/projects/homelab_a/mountavm.example.yaml:10).

The running guest currently has writable mounts covering:

- Multiple project checkouts, including this checkout
- `/new-projects`
- `/mixed-projects`
- `/mnt/shared-dev-db-backups`

I confirmed that this checkout's `.git` directory is also present on the writable mount.

A compromised guest can modify material that the host subsequently trusts and executes.

| Shared material | Potential host consequence |
|---|---|
| Git configuration and hooks | Code execution during subsequent Git operations |
| Build scripts and justfiles | Execution when the developer runs project commands |
| Dependency manifests and lockfiles | Execution during installation or builds |
| Editor and workspace configuration | Execution through trusted development tooling |
| Shell scripts and environment configuration | Execution during ordinary development |
| Backup files | Destruction or corruption of recovery data |

This is particularly important given how the host launches this harness. [guard-network:30](/projects/homelab_a/scripts/guard-network:30) passes repository-controlled firewall configuration to a privileged host command.

You already warn against mounting the active harness checkout, which is a good precaution. I couldn't establish from inside the guest whether this writable checkout is the same one used by the host launcher.

Even with separate clones, changes flowing from a compromised checkout into a trusted host checkout deserve review.

### Recommended architecture

For stronger isolation, I would move agent development into VM-local storage and transfer reviewed changes back to the host.

| Approach | Isolation |
|---|---|
| Writable host home directory | Very poor |
| Writable host project checkout | Limited |
| Dedicated disposable host clone | Better |
| VM-local clones with reviewed changes exported | Strong |
| Separate disposable VM per trust domain | Strongest of these options |

A reasonable compromise for your workflow would be:

1. Keep the active harness entirely outside guest-writable storage.
2. Use VM-local Git clones for sensitive projects.
3. Export commits or patches for review.
4. Keep host Git credentials exclusively on the host.
5. Make reference datasets read-only.
6. Keep backups outside guest-writable mounts.

Your current design already implements parts of this.

## 3. VM recreation is not a security reset

This is one of the most important findings.

The persistent disk intentionally survives VM deletion and recreation. It contains Tailscale identity, database credentials, database data and executable configuration.

### High — Persistent executable configuration

In [setup-system:362–364](/projects/homelab_a/agent-config/bin/setup-system:362), the guest's profile automatically sources a file from the persistent disk.

```bash
if [ -r /mnt/lima-agvm-p/config/connection.env ]; then
    . /mnt/lima-agvm-p/config/connection.env
fi
```

Sourcing a shell file executes its contents.

That file is stored in a directory managed for the guest user. A compromised guest can modify it, and the modification can survive recreation.

There is another persistent execution boundary in [setup-system:289](/projects/homelab_a/agent-config/bin/setup-system:289), where a systemd user service operates on Compose configuration stored on the persistent disk.

The system also retains scripts in that storage, as shown in [setup-shared-dev-db](/projects/homelab_a/agent-config/bin/setup-shared-dev-db:39).

### High — Persistent device identity

The Tailscale state is deliberately stored on the same persistent disk.

While its directory has restrictive permissions, the agent has passwordless sudo. A guest compromise can therefore potentially compromise that device identity.

Recreating the guest while retaining the identity does not establish that the identity is still trustworthy.

### Recommendations

- Parse persistent configuration as strictly validated data instead of sourcing shell code.
- Keep executable scripts, Compose definitions and service definitions on trusted disposable storage.
- Separate database storage from machine identity.
- Provide a distinct recovery procedure for suspected compromise.
- Revoke the Tailscale device and rotate exposed credentials during incident recovery.
- Restore database data only from independently protected backups.

I would explicitly distinguish two operations in the project.

| Operation | Intended purpose |
|---|---|
| Normal recreation | Refresh the development environment while preserving state |
| Security recovery | Establish a new trusted environment, identity and credentials |

Currently `just recreate` provides the first.

## 4. Host network isolation

Your existing QEMU network guard is a thoughtful design.

Relevant files include [agentvm.nft](/projects/homelab_a/scripts/agentvm.nft), [guard-network](/projects/homelab_a/scripts/guard-network), and [guarded-qemu](/projects/homelab_a/scripts/guarded-qemu).

### What you've done well

- Enforcement happens on the host.
- QEMU enters a dedicated cgroup before opening sockets.
- The firewall considers IPv4 and IPv6.
- Filtering occurs before and after destination NAT.
- Replies to host-initiated connections are permitted.
- The guest's passwordless sudo cannot directly remove the host firewall.
- You have actual socket-based tests.

This addresses a real issue with Lima's [default user-mode networking](https://lima-vm.io/docs/config/network/user/).

### High — The protection is limited to locally addressed destinations

The core restriction is:

```nft
fib daddr type local counter reject
```

That protects addresses the host considers local. It doesn't generally restrict access to other machines.

A compromised VM could potentially communicate with:

- Other computers on the home network
- Routers and network management interfaces
- NAS devices
- Other development or production infrastructure
- Services reachable through host networking and VPN routes
- Arbitrary internet destinations

Actual reachability depends on external routing and firewall policies, which I couldn't inspect from the guest.

The distinction concerning VPN routes is particularly important. You should account for both the VM's own Tailscale connection and traffic carried through the host's network stack.

### Recommendation

Extend host-side containment to restrict guest-originated connections to private infrastructure unless explicitly required.

Include IPv4 and IPv6 in the design and account for:

- Private LAN ranges
- Link-local networks
- Tailnet addresses
- Internal VPN routes
- Container networks
- Network management services
- Required DNS resolvers

For a higher-security setup, place the VM in a separate network namespace or dedicated network segment with independently enforced egress policy.

Retain ordinary internet access as necessary for development, while recognizing that unrestricted internet access also permits data exfiltration.

### Medium — The guard can be bypassed operationally

As [your network documentation](/projects/homelab_a/docs/agentvm-network.md) acknowledges, the protection depends on the launch procedure.

Direct Lima startup, firewall resets or configuration drift can invalidate assumptions.

I would add:

- Automatic verification after every boot.
- Verification of the actual QEMU process and its cgroup.
- Verification that the expected firewall rules remain installed.
- Integration with host firewall reloads.
- A prominent failure when isolation cannot be established.

I couldn't verify the live host firewall or QEMU cgroup from this guest.

## 5. Every agent effectively has root

[provision/system.sh:9](/projects/homelab_a/provision/system.sh:9) explicitly grants:

```text
ALL=(ALL:ALL) NOPASSWD: ALL
```

[Codex configuration](/projects/homelab_a/agent-config/codex/config.toml:1) also explicitly sets:

```toml
approval_policy = "never"
sandbox_mode = "danger-full-access"
```

I confirmed passwordless sudo is available in the running guest.

This is consistent with the original purpose of the project. The broader threat model makes its consequences more significant.

Any arbitrary code executing as the agent user can potentially:

- Access guest machine credentials.
- Modify guest security controls.
- Access other projects and databases.
- Change Tailscale settings.
- Establish persistence.
- Modify guest system services.

Rootless Docker remains useful, particularly for ordinary container isolation, but it cannot contain a compromised user who also has unrestricted sudo.

### Recommendation

Introduce separate operating profiles.

| Capability | Everyday development | Disposable infrastructure VM |
|---|---|---|
| Full-access agent | Yes | Yes |
| Passwordless sudo | No | Yes |
| Rootless Docker | Yes | Yes |
| Persistent Tailscale identity | Protected from agent | Disposable or absent |
| Sensitive project mounts | Minimal | None |
| Persistent databases | Restricted | Disposable |
| LAN access | Restricted | Restricted |

This preserves the convenience of autonomous agents while reducing the consequences of a routine project compromise.

I would also reconsider trusting entire project parent directories in the Codex configuration. Trusting individual reviewed repositories gives you a more useful boundary when importing unfamiliar code.

## 6. T3 and remote administration

The project intentionally runs T3 inside the same environment as the full-access agent.

T3 is effectively a remote administration interface for this VM because of what its sessions can authorize.

I found no reason to conclude that T3 authentication has been bypassed. Nevertheless, its exposure deserves particularly careful treatment.

I recommend:

- Restricting access to named administrative devices.
- Reviewing and revoking unused pairings.
- Treating pairing codes as credentials.
- Keeping the service on loopback behind Tailscale Serve.
- Maintaining an explicit security update process for T3.
- Avoiding unrelated web applications sharing its access permissions.

Tailscale authentication and T3 pairing provide useful independent layers. Preserve both.

## 7. Provisioning and software supply chain

There are several good practices here, alongside some inconsistent ones.

### Medium–High — Moving source revisions

[setup-spud](/projects/homelab_a/agent-config/bin/setup-spud:6) prefers a development checkout under `/new-projects` and otherwise resolves a remote branch.

The selected source is compiled and installed into `/usr/local/bin`.

The local checkout currently exists, and it lives under a writable mount.

[setup-shared-dev-db:13](/projects/homelab_a/agent-config/bin/setup-shared-dev-db:13) also fetches `main` by default and executes Python from the downloaded source.

[skills.toml](/projects/homelab_a/agent-config/skills.toml:1) references a GitHub source without an explicit immutable revision.

This means a trusted setup operation can incorporate unreviewed changes.

### Medium — Inconsistent integrity verification

In [setup-system](/projects/homelab_a/agent-config/bin/setup-system:299):

- Node downloads are checked against a pinned SHA-256 digest.
- Lima has a pinned digest.
- The uv archive is downloaded and installed without an equivalent digest check.
- T3 and pnpm are installed globally using npm.
- Repository signing keys are downloaded over HTTPS without a separately pinned fingerprint.

Version pinning is helpful, but reproducible and verified dependency resolution would improve this further.

### Recommendations

- Pin Git dependencies to reviewed commit IDs.
- Make local development source overrides explicit.
- Verify release archive checksums consistently.
- Pin signing key fingerprints.
- Use lockfiles for globally installed Node applications where practical.
- Maintain a regular update and vulnerability-review schedule.
- Review skills as executable or behaviour-changing dependencies.

I confirmed that Debian unattended upgrades are enabled in the current guest. That's a positive finding, although it doesn't cover every separately installed tool.

## 8. Database security and backups

The current PostgreSQL configuration has several sensible controls.

- It listens on guest loopback.
- Lima explicitly excludes port 5432 from forwarding.
- Docker runs rootlessly.
- Persistent configuration directories have restrictive permissions.

However, the shared database credential is loaded into ordinary guest shell environments. Multiple independent projects therefore share a security boundary.

A compromised project dependency can potentially access data belonging to another project.

The writable backup mount is also concerning. A backup that can be modified or deleted by the system it protects provides limited protection against compromise.

I would:

- Issue separate PostgreSQL roles and passwords per project.
- Avoid globally exporting administrative database credentials.
- Separate sensitive databases from general development workloads.
- Have an independently controlled system collect backups.
- Retain immutable or offline backup generations.
- Regularly test restoration.

## 9. Automatic forwarding and host browser access

[agentvm.yaml:39](/projects/homelab_a/agentvm.yaml:39) excludes PostgreSQL and explicitly forwards the Codex callback port, while otherwise retaining Lima's normal forwarding behaviour.

This is convenient but creates additional trust relationships.

A guest process can cause services to become available on the host's loopback interface. Host applications and browsers may then interact with content controlled by the guest.

Your existing firewall intentionally permits responses to host-initiated connections, so this remains relevant even when the network guard works perfectly.

I would favour explicit forwarding for necessary services and a deliberate opt-in mechanism for development servers.

For higher-risk projects, continue using the isolated guest browser harness you already built.

## What I would change first

### Phase 1 — Reduce immediate exposure

1. Restrict tailnet network grants and SSH permissions.
2. Review existing Tailscale Serve endpoints.
3. Default development servers to loopback.
4. Remove guest write access to independently retained backups.
5. Confirm that the host launcher checkout is entirely inaccessible for guest writes.
6. Verify the live host QEMU firewall configuration.

### Phase 2 — Improve containment

1. Extend host network restrictions to private infrastructure.
2. Remove passwordless sudo from the everyday agent profile.
3. Separate persistent identity, executable configuration and database data.
4. Replace shell-sourced persistent configuration.
5. Introduce project-level database credentials.
6. Make host port forwarding explicitly controlled.

### Phase 3 — Harden the architecture

1. Move sensitive development checkouts into VM-local storage.
2. Establish reviewed change transfer to the host.
3. Pin and verify provisioning dependencies.
4. Introduce disposable VMs for unfamiliar repositories and infrastructure work.
5. Automate security configuration verification.
6. Document and test recovery from a compromised VM.

## Overall assessment

The original design has several strong foundations. In particular, the host-enforced QEMU firewall, read-only harness configuration, absence of host SSH credentials, rootless Docker and isolated browser are all valuable.

The biggest architectural improvement would be to **treat the guest as potentially compromised from the moment it starts executing project code**.

That leads to three principles I'd prioritise throughout this project:

- The guest shouldn't be able to modify anything the host automatically trusts.
- The guest shouldn't be able to reach unrelated infrastructure.
- Destroying a compromised guest should provide a reliable way to return to a trusted state.

Those changes would substantially improve protection against malicious dependencies, compromised agents, unauthorized remote access and ordinary development mistakes.

**Review limitations:** I inspected the effective guest-side Tailscale policy, but couldn't inspect the complete administrative tailnet policy, host configuration, host-specific mount configuration or live host firewall. I didn't attempt exploitation, scan other devices, retrieve credentials or modify services. No repository files were changed.