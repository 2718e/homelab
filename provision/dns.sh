#!/bin/sh
# cloud-init bootcmd runs before D-Bus. Install a per-boot script ordered
# before 00-lima.boot.sh, which needs DNS for its first package downloads.
set -eu
directory=/var/lib/cloud/scripts/per-boot
install -d -m 0755 "$directory"
cat > "$directory/00-agentvm-dns" << 'EOF'
#!/bin/sh
set -eu
resolvectl dns eth0 1.1.1.1#cloudflare-dns.com 1.0.0.1#cloudflare-dns.com
resolvectl dnsovertls eth0 yes
# Discard failed plain DNS probes cached before the link switched to TLS.
resolvectl reset-server-features
EOF
chmod 0755 "$directory/00-agentvm-dns"
