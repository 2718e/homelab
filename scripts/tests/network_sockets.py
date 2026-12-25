"""Check both connection directions inside the namespace created by scripts/test-network."""

import json
import os
import socket
import subprocess
from pathlib import Path

for family, address in [(socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")]:
    with socket.socket(family) as host:
        host.bind((address, 0))
        host.listen()
        host.settimeout(2)
        reader, writer = os.pipe()
        pid = os.fork()
        if not pid:
            os.close(reader)
            Path(os.environ["AGENTVM_CGROUP"], "cgroup.procs").write_text(str(os.getpid()))
            with socket.socket(family) as guest:
                guest.settimeout(2)
                try:
                    guest.connect(host.getsockname())
                except ConnectionRefusedError:
                    pass
                else:
                    raise AssertionError("guest reached host")
            with socket.socket(family) as guest:
                guest.bind((address, 0))
                guest.listen()
                guest.settimeout(2)
                os.write(writer, str(guest.getsockname()[1]).encode())
                with guest.accept()[0] as conn:
                    conn.sendall(b"ok")
            os._exit(0)
        os.close(writer)
        port = int(os.read(reader, 32))
        os.close(reader)
        with socket.create_connection((address, port), timeout=2) as conn:
            assert conn.recv(2) == b"ok"
        assert os.waitpid(pid, 0)[1] == 0
        print(address, "guest blocked, host connected and received reply")


def rejections():
    table = "agentvm_" + os.environ["HOST_UID"]
    data = json.loads(
        subprocess.check_output(["/usr/sbin/nft", "-j", "list", "chain", "inet", table, "local_guard"])
    )
    return sum(
        expr["counter"]["packets"]
        for entry in data["nftables"]
        for expr in entry.get("rule", {}).get("expr", [])
        if "counter" in expr
    )


# These addresses route through a dummy interface in the isolated namespace.
# No remote machines are involved. Verify actual firewall counters, not timeouts.
Path(os.environ["AGENTVM_CGROUP"], "cgroup.procs").write_text(str(os.getpid()))
for address in [
    "10.1.2.3",
    "172.18.1.1",
    "192.168.1.1",
    "100.80.0.1",
    "169.254.1.1",
    "fd00::2",
    "192.0.2.42",
    "2001:db8:1::42",
    "203.0.113.7",
    "198.51.100.1",
    "2001:db8:2::42",
]:
    blocked = address not in ("198.51.100.1", "2001:db8:2::42")
    before = rejections()
    with socket.socket(socket.AF_INET6 if ":" in address else socket.AF_INET, socket.SOCK_DGRAM) as guest:
        try:
            guest.sendto(b"test", (address, 443))
        except PermissionError:
            if not blocked:
                raise
    assert rejections() - before == int(blocked), address
    print(address, "blocked" if blocked else "allowed")
