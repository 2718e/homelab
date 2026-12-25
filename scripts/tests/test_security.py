import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path

from render_network import lan_rules

ROOT = Path(__file__).resolve().parents[2]
read_url = runpy.run_path(str(ROOT / "agent-config/bin/db_url.py"))["read_url"]


class DatabaseProfileTests(unittest.TestCase):
    def test_only_generated_loopback_exports(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "connection.env"
            key = "export SHARED_DEV_DB_BASE_URL="
            url = "postgresql://user:secret%23@127.0.0.1:5432/"
            for value in [url, "'" + url + "'", url.replace("127.0.0.1", "[::1]")]:
                path.write_text(key + value + "\n")
                self.assertEqual(read_url(path), value.strip("'"))
            for value in [
                url + "\nexit 1",
                url + "; id",
                url.replace("user", "$(id)"),
                url.replace("secret", "`id`"),
                url.replace("127.0.0.1", "example.org"),
                url.replace("5432", "65536"),
                url.replace("secret", "x" * 9000),
            ]:
                path.write_text(key + value + "\n")
                with self.assertRaises(ValueError):
                    read_url(path)
            link = Path(directory) / "link"
            link.symlink_to(path)
            with self.assertRaises(OSError):
                read_url(link)


class NetworkTests(unittest.TestCase):
    def test_only_direct_lan_prefixes(self):
        links = [{"ifname": "wifi", "flags": ["BROADCAST"]}, {"ifname": "vpn", "flags": ["POINTOPOINT"]}]
        routes = [
            {"dev": "vpn", "dst": "0.0.0.0/1"},
            {"dev": "wifi", "dst": "default"},
            {"dev": "wifi", "dst": "203.0.113.0/24", "gateway": "192.0.2.1"},
            {"dev": "wifi", "dst": "2001:db8:1::/64"},
            {"dev": "wifi", "dst": "192.0.2.0/24"},
        ]
        self.assertEqual(
            list(lan_rules(links, routes)),
            [
                "        ip daddr 192.0.2.0/24 counter reject",
                "        ip6 daddr 2001:db8:1::/64 counter reject",
            ],
        )


class LoginTests(unittest.TestCase):
    def test_login_never_executes_persistent_input(self):
        setup = (ROOT / "agent-config/bin/setup-system").read_text()
        profile = setup.split("/etc/profile.d/agent-env.sh << 'EOF'\n")[1].split("\nEOF")[0]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            connection = root / "connection.env"
            helper = root / "db_url.py"
            helper.write_text(
                (ROOT / "agent-config/bin/db_url.py")
                .read_text()
                .replace("/mnt/lima-agvm-p/config/connection.env", str(connection))
            )
            profile = profile.replace("/mnt/lima-agvm-p/config/connection.env", str(connection))
            profile = profile.replace("/usr/local/lib/agentvm-db-url.py", str(helper))
            shell = root / "login"
            shell.write_text(profile + '\nprintf "%s" "${SHARED_DEV_DB_BASE_URL-unset}"\n')
            url = "postgresql://user:secret@127.0.0.1:5432/"
            connection.write_text(f"export SHARED_DEV_DB_BASE_URL={url}\n")
            self.assertEqual(subprocess.check_output(["sh", shell], text=True), url)
            marker = root / "executed"
            connection.write_text(f"export SHARED_DEV_DB_BASE_URL={url}\ntouch {marker}\n")
            result = subprocess.run(["sh", shell], capture_output=True, text=True, check=True)
            self.assertEqual(result.stdout, "unset")
            self.assertNotIn(url, result.stderr)
            self.assertFalse(marker.exists())
