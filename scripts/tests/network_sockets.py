"""Check both connection directions inside the namespace created by scripts/test-network."""

import os
import socket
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
