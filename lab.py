"""Replay sanitized checkpoints or exercise an isolated systemd user unit."""
import argparse
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES = ("recover", "stale", "limit")
TEXT = {
    "recovered": ("Dienst wiederhergestellt", "Service recovered"),
    "stale": ("Prozess läuft, Antwort falsch", "Running, wrong reply"),
    "limit": ("Startlimit erreicht", "Start limit reached"),
    "unknown": ("Nachweis unvollständig", "Insufficient evidence"),
}
ACTION = {
    "recovered": ("Neustart belegt. Weitere Fehler beobachten.", "Restart verified. Monitor for further failures."),
    "stale": ("Freigabe stoppen und den Antwortpfad prüfen.", "Hold the release and inspect the response path."),
    "limit": ("Keine weiteren Starts. Fehlerursache vor einem neuen Versuch klären.",
              "Stop retries. Find the cause before trying again."),
    "unknown": ("Messung prüfen und kontrolliert wiederholen.", "Check the observations and repeat the test."),
}


def classify(rows):
    """Require a valid baseline and fresh observations, never just an active flag."""
    if not isinstance(rows, list) or not 2 <= len(rows) <= 4:
        return "unknown"
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != {"state", "generation", "probe", "result"}:
            return "unknown"
        if type(row["generation"]) is not int:
            return "unknown"
        if row["state"] == "failed":
            if (i == 3 and row["generation"] == 3 and row["probe"] == "none"
                    and row["result"] == "start-limit-hit"):
                return "limit"
            return "unknown"
        if (row["state"] != "active" or row["generation"] != i + 1
                or row["result"] != "success"):
            return "unknown"
        if row["probe"] == "wrong" and i == len(rows) - 1 and i > 0:
            return "stale"
        if row["probe"] != "match":
            return "unknown"
    return "recovered" if len(rows) == 2 else "unknown"


def command(*args, check=True):
    return subprocess.run(args, capture_output=True, text=True, timeout=6,
                          check=check, env={**os.environ, "LC_ALL": "C"}).stdout.strip()


def exchange(endpoint, message):
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
        client.settimeout(0.6)
        client.connect(str(endpoint))
        client.sendall(message + b"\n")
        with client.makefile("rb") as stream:
            line = stream.readline(80)
        # EOF, empty frames and unterminated lines carry no usable reply.
        if len(line) < 2 or not line.endswith(b"\n"):
            return None
        return line[:-1]


def probe_result(reply, nonce):
    if not reply:
        return "none"
    return "match" if reply == nonce else "wrong"


def confirmed_limit(info, unit):
    """Some managers keep exit-code and log the start rejection separately."""
    if info.get("ActiveState") != "failed":
        return False
    if info.get("Result") == "start-limit-hit":
        return True
    if info.get("Result") != "exit-code" or info.get("NRestarts") != "3":
        return False
    marker = "Start request repeated too quickly."
    for _ in range(10):
        lines = command("journalctl", "--user", "-u", unit, "--no-pager",
                        "-o", "cat", "--grep=too quickly", check=False).splitlines()
        if any(line in (marker, unit + ": " + marker) for line in lines):
            return True
        time.sleep(0.1)
    return False


def live(case):
    if sys.platform != "linux" or os.getuid() == 0 or case not in CASES:
        raise RuntimeError("Linux user session required")
    if not all(shutil.which(x) for x in ("systemd-run", "systemctl")):
        raise RuntimeError("systemd tools missing")
    ctl = ("systemctl", "--user", "--no-pager")
    unit = "service-lab-" + secrets.token_hex(12) + ".service"
    props = ("ActiveState", "Result", "InvocationID", "NRestarts", "LoadState", "Description")
    description = "Isolated echo " + unit
    with tempfile.TemporaryDirectory(prefix="service-lab-", dir="/tmp") as name:
        folder = Path(name)
        worker = folder / "worker.py"
        shutil.copyfile(HERE / "worker.py", worker)
        endpoint = folder / "echo.sock"
        invocations = []
        rows = []

        def observe():
            raw = command(*ctl, "show", unit, "--property=" + ",".join(props), check=False)
            return dict(line.split("=", 1) for line in raw.splitlines() if "=" in line)

        def sample(expect_limit=False):
            deadline = time.monotonic() + 6
            while time.monotonic() < deadline:
                info = observe()
                if info.get("Description") != description:
                    raise RuntimeError("Unit not available")
                state, result = info.get("ActiveState"), info.get("Result")
                if expect_limit and state == "failed":
                    if not confirmed_limit(info, unit):
                        raise RuntimeError("Start limit not confirmed")
                    return dict(state=state, generation=len(invocations),
                                probe="none", result="start-limit-hit")
                identity = info.get("InvocationID")
                if state == "active" and identity and identity not in invocations:
                    nonce = secrets.token_hex(10).encode()
                    try:
                        reply = exchange(endpoint, b"echo " + nonce)
                    except OSError:
                        time.sleep(0.05)
                        continue
                    again = observe()
                    if (again.get("InvocationID") == identity and again.get("ActiveState") == "active"
                            and int(again.get("NRestarts", "-1")) == len(invocations)):
                        invocations.append(identity)
                        return dict(state=state, generation=len(invocations),
                                    probe=probe_result(reply, nonce), result=result)
                time.sleep(0.07)
            raise RuntimeError("No complete checkpoint")

        try:
            command("systemd-run", "--user", "--quiet", "--service-type=exec", "--unit=" + unit,
                    "--description=" + description, "-p", "Restart=on-failure", "-p", "RestartSec=500ms",
                    "-p", "StartLimitIntervalSec=60s", "-p", "StartLimitBurst=3",
                    "-p", "RuntimeMaxSec=30s", "-p", "TimeoutStopSec=3s",
                    "-p", "StandardOutput=null", "-p", "StandardError=null",
                    sys.executable, "-I", "-B", str(worker))
            rows.append(sample())
            if case == "stale":
                (folder / "stale").touch()
            for step in range(3 if case == "limit" else 1):
                exchange(endpoint, b"fail")
                rows.append(sample(expect_limit=step == 2))
        finally:
            info = observe()
            if info.get("Description") == description:
                command(*ctl, "stop", unit, check=False)
                if observe().get("Description") == description:
                    command(*ctl, "reset-failed", unit, check=False)
            final = observe()
            if final.get("LoadState") != "not-found" and final.get("ActiveState") != "inactive":
                raise RuntimeError("Cleanup could not be verified")
        return rows


def main():
    parser = argparse.ArgumentParser(description="systemd lab · Simulierte und echte Messungen / replay and live")
    parser.add_argument("mode", choices=("replay", "live"))
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--lang", choices=("de", "en"), default="en")
    args = parser.parse_args()
    lang = int(args.lang == "en")
    try:
        fixture = json.loads((HERE / "examples" / (args.case + ".json")).read_text("utf8"))
        rows = live(args.case) if args.mode == "live" else fixture
        result = classify(rows)
        expected = {"recover": "recovered", "stale": "stale", "limit": "limit"}[args.case]
        passed = result == expected and rows == fixture
        print(json.dumps({"mode": args.mode, "case": args.case, "observations": rows,
                          "verdict": result, "summary": TEXT[result][lang], "action": ACTION[result][lang],
                          **({"cleanup": "verified"} if args.mode == "live" else {}),
                          "test": "PASS" if passed else "FAIL"}, ensure_ascii=False, indent=2))
        return 0 if passed else 1
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
        print(("Messung unvollständig. Benutzer-Manager und Bereinigung prüfen.",
               "Incomplete run. Check the user manager and cleanup.")[lang], file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
