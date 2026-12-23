"""Synthetic local echo service. Runs only inside the lab's private directory."""
import os
import socket
import sys
from pathlib import Path


def serve():
    folder = Path(__file__).resolve().parent
    if not (folder.name.startswith("service-lab-") and folder.stat().st_mode & 0o077 == 0):
        raise SystemExit("Use lab.py live")
    os.umask(0o077)
    endpoint = folder / "echo.sock"
    endpoint.unlink(missing_ok=True)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(endpoint))
        listener.listen(4)
        while True:
            client, _ = listener.accept()
            with client:
                client.settimeout(1)
                try:
                    line = client.makefile("rb").readline(80)
                    if line == b"fail\n":
                        return 23
                    if line.startswith(b"echo ") and line.endswith(b"\n"):
                        if (folder / "stale").exists():
                            client.sendall(b"old\n")
                        else:
                            client.sendall(line[5:])
                except OSError:
                    continue


if __name__ == "__main__":
    sys.exit(serve())
