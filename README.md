**[Open demo](https://matesc4.github.io/github-showcase/projects/linux-service-reliability-lab/index.html?lang=en)** · [Core logic](lab.py) · [Tests](test_lab.py) · **English** · [Deutsch](README.de.md)

# Linux Service Reliability Lab

*Personal lab · Download the project and open the [offline file](index.html?lang=en) locally.*

A service restarts after a failure and reports `active`. Can support close the incident? The deciding question is whether the new process **answers a fresh request correctly**. This lab checks both signals independently.

[**Live systemd record**](evidence/live-stale.json) · `python3 lab.py live stale --lang en` · Process 1 replies correctly. After the restart, process 2 returns an old value for a fresh request. Keep the incident open. Cleanup was verified.

An empty or truncated reply leaves the evidence incomplete (`unknown`). A wrong reply (`wrong`) requires a complete, nonempty line.

**[Support case · Service active, wrong reply](SUPPORT-CASE.md)** — customer update, release decision and handoff.

[Offline CI runs](https://github.com/matesc4/linux-service-reliability-lab/actions/workflows/ci.yml) cover the replay, bilingual CLI and preview. Live systemd checks run separately.

![Process 1 responds correctly. After exit 23, process 2 is active but returns the wrong reply.](preview.svg)

## Try it in a minute

Open `index.html` locally and select **EN**. The demo opens on **Wrong reply** at **Restart 1**. Process 2 is active but replies with `old`. For comparison, select **Recovery**, then **Restart 1**. Here process 2 echoes the requested value correctly. This offline view uses fixed samples and starts no services.

| Case | Observation | Support recommendation |
| --- | --- | --- |
| `recover` | Two distinct processes, both replies correct | Confirm recovery at the checkpoint and monitor for further failures |
| `stale` | Process 2 is active but returns an old value | Hold the release and inspect the response path |
| `limit` | Three processes reply, a fourth start is blocked | Stop retries and identify the cause |

## Reproduce locally

Use Python 3.10 or later. No additional packages are needed. Run these commands in the project directory. On Windows, use `python` if `python3` is unavailable.

~~~sh
python3 lab.py replay recover --lang en
python3 lab.py replay stale --lang en
python3 lab.py replay limit --lang en
python3 -B -m unittest discover -v
~~~

`replay` reads the [fixtures](examples) and checks the sequence. Use `--lang de` for a German summary. `PASS` means the test detected the expected outcome. An intentionally unhealthy service can therefore pass the test. Read `verdict` for service health. Exit code 0 means expected result, 1 means mismatch, and 2 means invalid invocation or incomplete run.

## Run the real systemd exercise

Use an isolated Linux test environment with an active systemd user manager and a regular, non-root account. You need `systemd-run`, `systemctl`, writable `/tmp` and, on some systems, access to the user journal via `journalctl`. No packages need to be installed in the tested environment. Deliberate test failures leave entries in the system journal.

~~~sh
python3 lab.py live recover --lang en
python3 lab.py live stale --lang en
python3 lab.py live limit --lang en
~~~

1. [lab.py](lab.py) copies only [worker.py](worker.py) into a private temporary directory and creates a randomly named transient user unit. The service uses a local Unix socket with no network port.
2. Before and after failure, the client checks a fresh random challenge. It verifies `InvocationID` on both sides of the probe and checks `NRestarts`. Output uses sequence numbers in place of process identities.
3. The worker deliberately exits with code 23. `Restart=on-failure` requests a restart after 500 ms. In the `stale` case, the next worker deliberately returns an old value.
4. In `limit`, the manager allows three starts in 60 seconds. After the third failure, the lab requires either `start-limit-hit` or a matching journal entry for this exact unit. An `exit-code` alone is insufficient. Missing evidence aborts the run.
5. Cleanup stops only the generated unit, resets its failed state if needed and checks that it is inactive or unloaded. The temporary directory is then removed. A hard interruption may prevent cleanup. Each worker also has a 30-second runtime limit.

## Observations and limits

All three live cases produced the expected normalized sequences on Ubuntu under WSL2 with systemd 259 and Python 3.14.4. The journal confirmed the start limit in the third case. The automated tests run without a live service. They cover missing replies, repeated process generations, incomplete observations and an unrelated journal message.

Point-in-time probes cannot establish continuous availability. The exercise concerns a synthetic echo service. It makes no claim about customer environments, high availability or a specific enterprise distribution.

## Related lab

[Monitoring with systemd, Prometheus and Grafana](https://github.com/matesc4/github-showcase/blob/main/operations/monitoring/README.md). How can you tell a failed readiness check from a gap in observations? Try the five-minute synthetic trace.
