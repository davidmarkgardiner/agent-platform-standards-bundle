# On-demand actors, home lab, 30 November 2026

Observed on the home lab kind cluster with kagent 1.0.1, Agent Substrate 1.0.1 and agentgateway 1.7.0, approved by David.
Agent: `uk8s-platform-hello`, called through the gateway's HTTPS listener with the server certificate verified, over a
port-forward. Tokens were minted from the lab test issuer. Actor states were read with `kubectl ate` v1.0.1 (checksum
verified). No configuration changed. Session IDs and node names are left out. This is not work evidence.

| # | Step | Observed | Result |
| --- | --- | --- | --- |
| 1 | Before | One worker pod, active, 0 actors. 111 earlier actors of this agent, all suspended, none running | Pass |
| 2 | New conversation | SUSPENDED, RESUMING, RUNNING on this agent's own worker, all within one second (12:03:22 UTC) | Pass |
| 3 | After the task | SUSPENDING (12:03:24), then SUSPENDED with no worker. Call time 2.5 s | Pass |
| 4 | Second message, same conversation | No new actor | Pass |
| 5 | Another conversation | One new actor, suspended afterwards | Pass |
| 6 | Worker pod | Same pod, same UID, 0 restarts | Pass |
| 7 | No token | 401 | Pass |
| 8 | Valid token, caller not approved | 403 | Pass |
| 9 | Approved caller, token for another agent | 403 | Pass |
| 10 | After the three refusals | No new actor | Pass |
| 11 | The second message remembers the first | The model route answered 429, so there was no answer to check | **Not proven** |
| 12 | Another conversation does not know the first | Same | **Not proven** |
| 13 | A hand-written agent is refused | The Substrate policies are not installed there | **Not run** |

Rows 2 and 3 are from one call, and rows 4 to 10 from a run just before it. Every task ended `TASK_STATE_FAILED` because of the
429, and the gateway answered **HTTP 200** each time. The states of a task that completes were not observed.

## What it taught

- HTTP 200 carried a failed task. The rollout test reads the task state, so it would fail this agent.
- `kubectl ate` without `--token-file` acts as the shared identity `ate-system/ate-client`, and says so. These reads did.
  At work use `--token-file` with a read-only identity (SUB-005).
- Every conversation leaves a suspended actor with stored files, 111 for one agent in under three days. Retention and storage
  protection matter (SUB-004).
- kagent's install brings a sample agent in `kagent` and the `claude-default` and `codex-default` harnesses. Expect them at
  work, and have the platform owner decide about each.

Left behind: three suspended sessions, which kagent's idle limit clears (7 days by default, not observed).
