**English** · [Deutsch](SUPPORT-CASE.de.md) · [Back to the lab](README.md)

# Service active, wrong reply

**Decision — keep the incident open and hold the release.** After a restart, systemd reports a running process. A new request returns the wrong value. Anyone relying on that reply could act on outdated information.

This is a fictional support case using the lab’s echo service. No customer data or production system is involved.

## Customer update

> The service restarted, but our latest check returned the wrong answer. We are holding the release while we check which requests are affected. We will update you after we repeat the check and compare the results with the application team, or sooner if the impact changes.

## Reproduce the decision

Run these commands from the project directory with Python 3.10+ and no running service.

~~~sh
python3 lab.py replay stale --lang en
python3 lab.py replay recover --lang en
python3 lab.py replay limit --lang en
~~~

All three tests should print `PASS`. That means the lab recognized the expected pattern. Use `verdict` to decide what to do. Each row is a separate scenario.

| Evidence | Verdict | Support decision |
| --- | --- | --- |
| [Process 1 matches, process 2 is active but replies incorrectly](examples/stale.json) | `stale` | Hold the release. Give the application team the failing probe and a working comparison. |
| [Two distinct processes return the expected value](examples/recover.json) | `recovered` | Confirm recovery at this checkpoint. Check the affected operation again before closing. |
| [Three starts succeed, the fourth is blocked](examples/limit.json) | `limit` | Stop retries. Escalate to platform operations with evidence of the start limit. |

## Handoff and limits

- **Evidence to retain.** Record the time, unit, process generation, expected and actual responses with sensitive values removed, and the affected operation. The replay shows normalized observations only.
- **When evidence is missing.** A repeated generation or missing reply leaves recovery unconfirmed. Keep the case open. An exit code alone does not establish a start limit. Check the unit result or matching journal entry.
- **Cause and remaining risk.** In this exercise [the worker](worker.py) deliberately returns `old` when a marker file exists. In a real incident a mismatched reply alone cannot identify the cause or the number of affected requests. Compare the direct service response with the customer-facing path. One successful probe cannot establish continuous availability.
