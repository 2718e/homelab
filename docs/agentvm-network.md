# Host loopback isolation

Use the host justfile for every boot. On this Linux x86_64 host, Lima's
QEMU user network normally lets guest processes reach host loopback through
`192.168.5.2`. Lima's [hostLoopback option](https://lima-vm.io/docs/config/network/user/)
only supports VZ. Guest firewall rules would be removable with guest sudo.

## First boot after upgrading

Save guest work, stop nested VMs, then run `just restart` from the host.
No recreation is required. An already running QEMU process keeps its old
access until stopped. Subsequent boots use the same guard. A stopped
instance's private Lima configuration is updated to disable hostResolver.
This also applies to new instances via agentvm.yaml.

The host needs systemd with delegated cgroup v2, nftables with socket
cgroupv2 support, and sudo for loading the rules. If launching from a login
session outside the user manager, use `systemd-run --user --scope just start`.
Keep this checkout outside guest-writable mounts. Review the rules before
authorizing sudo. Only nft runs as root.

## Scope

The launcher puts QEMU in a dedicated cgroup before it opens sockets.
The per-user inet table rejects locally addressed connections before and
after output DNAT, including host LAN addresses. Replies to host connections
are allowed. Lima's SSH client and forwarding processes remain outside the
group. Normal host access to guest services, including automatic forwarding
and its configured exclusions, stays in effect.

Lima's host DNS proxy needs random loopback ports. Instead QEMU uses the
host's upstream resolver via SLIRP. A local stub resolver, loopback proxy
or split DNS may need a reachable upstream DNS server in Lima's `dns` list.
Check VPN DNS requirements before changing resolvers.

Direct `limactl start`, launching from another checkout without this guard,
or flushing nftables can bypass protection. Restart via just after a firewall
reset. This does not isolate other LAN machines, remote proxies, host
processes acting on guest input, or shared files. Treat guest services
forwarded to the host as untrusted.

## Verification

Run `just test-network` for real IPv4 and IPv6 socket tests in a temporary
network namespace. This needs unprivileged user namespaces and iproute2.
After boot, check the actual driver and firewall on the host.

```sh
pid=$(limactl list agentvm --format '{{.DriverPID}}')
cat "/proc/$pid/cgroup"  # unified path ends in /agentvm-qemu
sudo nft list table inet "agentvm_$UID"
limactl shell agentvm -- getent hosts deb.debian.org
```

For an end-to-end check, serve an empty temporary directory on the host
with `python3 -m http.server 18765 --bind 127.0.0.1 --directory "$(mktemp -d)"`.
Confirm host curl works. Guest curl to `http://192.168.5.2:18765/` with
`--noproxy '*'` should fail and the reject counter should increase. Then
serve an empty directory on guest loopback port 18766 and check that host
curl to `http://127.0.0.1:18766/` succeeds after Lima discovers it.
Stop both test servers with Ctrl-C.

To remove the rules after stopping the VM, run
`sudo nft delete table inet "agentvm_$UID"`. The launcher reinstalls them on
the next boot. Restore the previous DNS default on a stopped instance with
`limactl edit --set 'del(.hostResolver.enabled)' agentvm` if reverting the branch.
