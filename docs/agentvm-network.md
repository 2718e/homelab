# Host and LAN isolation

Use the host justfile for every boot. The guard runs on Linux x86_64 with
QEMU user networking, systemd delegated cgroup v2, Python 3, iproute2, nftables
with socket cgroupv2 support and sudo for nft. Keep the active harness outside
guest-writable mounts. From outside the systemd user manager use
`systemd-run --user --scope just start`.

## Upgrade an existing VM

Save work and stop nested VMs first. On the host run the following from the
active harness checkout. No VM recreation or persistent disk changes are needed.

```sh
just restart
just setup
just security-check
```

Restart installs the host rules and migrates stopped instances with no explicit
DNS settings. Setup installs the validated database profile and updated tools.
Open a new login shell afterwards. The check reports a missing tag until the
tailnet steps below are complete.

## Tailnet access

Keep a host `just shell` available during policy changes. Incorporate these
example entries into the existing policy, replacing the example device
addresses, email and guest username. Include the trusted devices' Tailscale
IPv6 addresses if you use them. Retain the other rules you still need.
Remove overlapping broad grants and ACLs in **both directions**. Grants
are additive. A tag alone provides no isolation.

```json
{
  "tagOwners": {"tag:agentvm": ["autogroup:admin"]},
  "hosts": {"phone": "100.101.102.103", "laptop": "100.101.102.104"},
  "grants": [
    {"src": ["phone", "laptop"], "dst": ["tag:agentvm"], "ip": ["tcp:*"]}
  ],
  "ssh": [
    {"action": "check", "src": ["you@example.com"], "dst": ["tag:agentvm"],
     "users": ["guest_username"], "checkPeriod": "always"}
  ]
}
```

The network rule allows arbitrary TCP development ports from the listed
devices, including port 22. SSH requires the additional user check. Applications
must listen on a reachable interface or use Serve. Omit grants originating
from the VM unless needed. Check rules for other tags, shared nodes and
subnet routes too. Test access from a trusted device and denial from an
untrusted device in the policy editor before rollout.

For an enrolled VM use **Machines → Edit tags** in the Tailscale admin console
to assign `tag:agentvm` to the existing device. For new enrollment or intentional
reauthentication use `just tailscale-tag` on the host and follow the login link.
Routine setup never reauthenticates. Tagging replaces personal ownership, so
`autogroup:self` rules no longer provide access. Review key expiry and confirm
the effective tag with `just security-check`. Keep Funnel disabled unless
deliberately publishing to the internet.

See [tags](https://tailscale.com/docs/features/tags),
[grants](https://tailscale.com/docs/reference/syntax/grants) and
[Tailscale SSH](https://tailscale.com/docs/features/tailscale-ssh).

## Firewall scope and DNS

The launcher puts QEMU in a dedicated cgroup before it opens sockets. The
per-user inet table rejects local destinations before and after output DNAT,
including host LAN addresses and Docker published ports. It also rejects
private, link-local, carrier-grade NAT, multicast and directly connected LAN
destinations for IPv4 and IPv6. Replies to host connections are allowed.
Forwarding and its existing exclusions remain in effect. Treat forwarded
services as untrusted.

Directly connected prefixes on broadcast interfaces are captured at launch.
After a network or prefix change run `just refresh-network` to refresh them. The
static private ranges stay blocked during changes. The guard does not cover
new public LAN prefixes until refreshed, networks behind remote proxies,
host applications acting on guest input, shared files or encrypted traffic
inside the guest's own Tailscale tunnel. Tailnet policy is essential.

Lima's [host resolver](https://lima-vm.io/docs/config/network/user/) needs
host loopback access. The default here uses Cloudflare DNS over TLS on eth0
(TCP 853, authenticated as cloudflare-dns.com). This avoids opening a LAN
DNS exception and leaves tailscale0 separately managed. Check your VPN's DNS
policy first. Public DNS may bypass split DNS or be blocked. To use a different
resolver, change both the DNS list and boot script in the instance configuration
while stopped. Existing instances with custom DNS retain their settings and
must use a resolver reachable through the firewall. Check `resolvectl status eth0`
in the guest. The boot script sets per-link runtime preferences, which network
reconfiguration can reset.

Direct `limactl start` or flushing nftables can bypass protection. Restart
via just after a firewall reset. Only nft runs with host sudo.

## Verification

`just security-check` compares the driver's cgroup, resolver configuration
and live firewall with the current rules compiled in a disposable namespace.
It requires unprivileged user namespaces. It also runs guest checks for the
harness mount, persistent disk, database profile, Docker, DNS, tag, SSH and Funnel.
Failures return nonzero. Review the reported Serve ports, listeners and
writable mounts. Guest reports cannot establish integrity after guest root
compromise. This command cannot verify the full tailnet policy.

`just test-network` exercises real sockets with synthetic addresses inside an
isolated namespace. To check a real printer, discover IPP services on the
Linux host with `avahi-browse -rt _ipp._tcp` (Debian package `avahi-utils`).
Try `_ipps._tcp` for secure IPP. Use the reported IPv4 address and port in
both shells, first confirming that the host succeeds. This opens a TCP
connection without submitting a print job.

```sh
timeout 5 bash -c 'true > /dev/tcp/192.168.1.42/631'
echo "$?"
```

Expect zero on the host and nonzero in the guest. Check the reject counters
on the host before and after with `sudo nft list chain inet "agentvm_$UID" local_guard`.
A timeout by itself is inconclusive. Test VPN on and off. Also confirm that
the host can still reach a temporary guest development server.

To remove the rules after stopping the VM run
`sudo nft delete table inet "agentvm_$UID"`. The launcher reinstalls them
on the next boot.
