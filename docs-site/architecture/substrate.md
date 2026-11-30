---
hide:
  - toc
---

# Agents on Substrate, on demand

See what starts when an agent is called, why every agent runs this way and how to show it.<br>
For anyone running or presenting the agents.

!!! note "In one sentence"
    The worker pods stay warm. The **actor**, which is the agent itself in its sandbox, is resumed when it is called and suspended when the task settles.

[![Sequence of a call resuming a suspended actor on a warm worker and suspending it afterwards.](../images/sequences/on-demand.svg)](../images/sequences/on-demand.svg)

## The words

| Word | What it is | Always running? |
| --- | --- | --- |
| Agent | The reviewed definition: instructions, skills, tools, model | It is a file, not a process |
| Golden snapshot | The prepared starting point of the agent. The agent is Ready once it exists | Stored |
| WorkerPool and worker pods | Warm, sandbox-capable pods for one agent | **Yes** |
| Actor | One conversation with the agent, in its own gVisor sandbox with its own network | **No. On demand** |
| Session | kagent's record of the conversation. Its ID is the A2A `contextId` | Stored, 7 days idle by default |

## What on demand means, and does not

- A new conversation gets a new actor. The next message in it resumes the same actor.
- After the task settles the actor is suspended. Its files are kept. Process memory is not: kagent resumes fresh containers with the saved files.
- **Calling an agent does not start a pod.** Do not promise scale to zero: upstream documents no autoscaler for the pool. Setting the pool to zero is the kill switch, and takes the agent away.
- Several actors can share a worker, each in its own sandbox. Every agent here has its own pool, so agents never share one.
- Do not quote start times from a README. Measure them on your cluster.

## What is blocked

| Attempt | Stopped by |
| --- | --- |
| A pre-1.0 agent, which is an ordinary Deployment | `uk8s-no-legacy-agents` |
| An agent written by hand, or outside its own namespace | `uk8s-substrate-only` |
| The codex, claude or byo runtime | `uk8s-substrate-only` |
| A shared pool, another sandbox class, or an image by tag | `uk8s-substrate-pool` |
| Any other pod in an agent namespace | `uk8s-agent-pod-shape` |
| A pool or worker made by anyone but kro and Substrate | `uk8s-worker-provenance` |

The first three policies are in `policies/admission/uk8s-substrate-only.yaml`. They start as warnings, so a platform owner can see what they would refuse before turning them on. On 30 November 2026 all 32 cases behaved as intended on a throwaway Kubernetes API server with stand-in CRDs. They have not run on a cluster with kagent and Substrate.

They cannot recognise an agent hidden in an ordinary Deployment elsewhere. That pod gets no agent route, no actor identity and no tool grant.

## Show it

Use one agent and a harmless task. Record every line with its time.

| # | Do | Show | It proves |
| --- | --- | --- | --- |
| 1 | `kubectl ate get workers` and `kubectl get pods -n AGENT_NAMESPACE` | Warm workers, and their pod UIDs | What is always running |
| 2 | `kubectl ate get actors -A` | No running actor for this agent | Nothing is running yet |
| 3 | Call the agent through the gateway, in a new conversation | `ACTOR_STATE_RESUMING`, then `RUNNING`, on a worker of this agent's pool | Started on demand |
| 4 | Wait for the answer, then list the actors again | `ACTOR_STATE_SUSPENDED` | It stopped using the worker |
| 5 | Send a second message with the same `contextId` that needs the first answer | The same actor, and a correct reply | The conversation survived |
| 6 | Start another conversation and ask about the first | Another actor, which does not know | Conversations are separate |
| 7 | `kubectl get pods -n AGENT_NAMESPACE` | The same pod UIDs as step 1 | No pod was started |
| 8 | Call without a token, and as a caller that is not approved | 401 and 403, and no new actor | A refused call starts nothing |
| 9 | Try to apply a hand-written agent | Refused by admission | Nothing runs off Substrate |

`kubectl ate` is a separate checksum-published download. Always pass `--token-file` with your own approved, read-only identity (SUB-005). Without it the tool acts as a shared identity. Do not show prompts or answers that hold real data.

## What the home lab showed

On 30 November 2026, on kagent 1.0.1 and Substrate 1.0.1, rows 1 to 4, 7 and 8 behaved as described. The actor went from suspended to running within a second, and back to suspended about two seconds later. A refused call started nothing. The model was out of quota, so every task failed, and each failure arrived as HTTP 200. The record is `evidence/on-demand.md`. It is not work evidence.

## Still to prove

- The table above, on the second engineering cluster.
- Rows 5 and 6, memory within a conversation and separation between two. The home lab's model answered 429, so there was nothing to check.
- Row 9. The policies are not installed on the home lab.
- Snapshot storage: encryption at rest, access and retention. Substrate 1.0.1 lists per-actor encryption as future work.
- Behaviour when a worker dies in the middle of a task, and when the pool is full.

[What the agents do](../agents-explained.md) · [Milestones](../milestones.md) · [Protocols](protocols.md) · [Agent identity: desired state](../security/agent-identity.md)

??? note "Sources"
    Checked 30 November 2026 at v1.0.1: Substrate [architecture](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/concepts/architecture.md), [glossary](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/reference/glossary.md), [kubectl ate](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/reference/kubectl-ate.md) and [security](https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/security/security.md); kagent [architecture](https://github.com/kagent-dev/kagent/tree/v1.0.1/docs/architecture). The home lab observations are separate, above.
