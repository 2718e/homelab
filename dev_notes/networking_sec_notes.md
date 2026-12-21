# Agents Useful commands for exploring this yourself

What could break?
The most likely issues are:
- Resolution of host-specific names from /etc/hosts.
- VPN split DNS.
- DNS resolution if your host changes to using a loopback-only DNS server.
- Custom host resolver behaviour that QEMU doesn't reproduce.
Given your use of Tailscale and what appears to be a VPN DNS address, this is something I'd explicitly check after restarting.
5. Useful commands for exploring this yourself
None of these commands change configuration.

On the host:
```sh
# See your configured DNS servers
cat /etc/resolv.conf

# See your current process's cgroup
cat /proc/self/cgroup

# Find QEMU's process ID
cat "$(limactl list agentvm --format '{{.Dir}}')/qemu.pid"

# Inspect the firewall rules once installed
sudo nft list table inet "agentvm_$UID"
``` 
Inside the VM:
```sh
# Inspect DNS configuration
cat /etc/resolv.conf
resolvectl status

# Inspect Lima's DNS redirection
sudo iptables -t nat -S

# Test DNS resolution
getent hosts github.com

# Inspect network routes
ip route
```
I'd particularly recommend comparing the DNS and iptables output before and after just restart.
