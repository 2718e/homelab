"""Render the QEMU firewall, including directly connected public LAN prefixes."""

import ipaddress
import json
import os
import subprocess
import sys
from pathlib import Path


def ip_json(*args):
    return json.loads(subprocess.check_output(["ip", "-j", *args]))


def lan_rules(links, routes):
    # Ignore point-to-point VPN routes (some cover half the internet).
    interfaces = {link["ifname"] for link in links if "BROADCAST" in link["flags"]}
    networks = set()
    for route in routes:
        if route.get("dev") not in interfaces or "gateway" in route or "via" in route:
            continue
        if route.get("dst", "default") == "default" or route.get("type", "unicast") != "unicast":
            continue
        networks.add(ipaddress.ip_network(route["dst"], strict=False))
    for network in sorted(networks, key=lambda net: (net.version, net)):
        family = "ip" if network.version == 4 else "ip6"
        yield f"        {family} daddr {network} counter reject"


if __name__ == "__main__":
    routes = [route for family in ("-4", "-6") for route in ip_json(family, "route", "show", "table", "all")]
    rules = lan_rules(ip_json("link"), routes)
    template = Path(__file__).with_name("agentvm.nft").read_text()
    uid = int(sys.argv[1]) if len(sys.argv) > 1 else os.getuid()
    print(template.replace("@UID@", str(uid)).replace("@LAN_RULES@", "\n".join(rules)))
