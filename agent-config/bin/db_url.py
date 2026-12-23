"""Read only the loopback URL produced by shared-dev-db, never shell syntax."""

import os
import re
import stat
import sys

CONNECTION = "/mnt/lima-agvm-p/config/connection.env"
CREDENTIAL = r"(?:[a-zA-Z0-9_.~-]|%[0-9a-fA-F]{2})+"
EXPORT = re.compile(
    rf"export SHARED_DEV_DB_BASE_URL=(?P<quote>'?)(?P<url>postgresql://{CREDENTIAL}:{CREDENTIAL}"
    r"@(?:127\.0\.0\.1|localhost|\[::1\]):(?P<port>[1-9][0-9]{0,4})/)(?P=quote)\n?"
)


def read_url(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError
        data = stream.read(8193)
        match = EXPORT.fullmatch(data.decode("ascii"))
        if not match or len(data) > 8192 or int(match["port"]) > 65535:
            raise ValueError
        return match["url"]


if __name__ == "__main__":
    try:
        print(read_url(CONNECTION))
    except (OSError, ValueError):
        sys.exit("Invalid or unreadable shared database connection file")
