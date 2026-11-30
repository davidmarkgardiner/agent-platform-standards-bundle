# Substrate rules

Every agent runs on Agent Substrate. [How it works and what to show](../docs-site/architecture/substrate.md).

## SUB-001: Every agent runs on Substrate

- **MUST:** Every agent MUST be a kagent 1.x Agent whose own harness uses the agent's own WorkerPool with the reviewed gVisor sandbox class and a worker image pinned by digest, and nothing except that pool's worker pods may run in the agent's namespace; pre-1.0 `kagent.dev` agents, which run as ordinary Deployments, MUST be refused.
- **Why:** The sandbox, the actor identity and the egress path are what the other controls stand on.
- **Check:** `tools/rebuild/rebuild.py` (verify), `policies/admission/uk8s-substrate-only.yaml` and `tests/test_substrate.py`
- **Status:** upstream-recommended, work-unverified
- **Source:** kagent v1.0.1 architecture, https://github.com/kagent-dev/kagent/tree/v1.0.1/docs/architecture, tag commit `558e3d761d8e`, checked 2026-11-30 ("Substrate Actors run the agent processes"); Agent Substrate v1.0.1, https://github.com/agent-substrate/substrate/tree/v1.0.1, tag commit `20778a6dbb01`, checked 2026-11-30 ("Plain Linux containers are not supported").
- **Specialist:** kagent, Substrate and agentgateway

## SUB-002: Only the reviewed path makes an agent

- **MUST:** An agent, its harness and its pool MUST be created only by kro from a reviewed SecureAgent, in its own `uk8s-` namespace; the codex, claude and byo runtimes, shared agent templates, standalone sandboxes and agents in other namespaces MUST be refused by admission, except platform defaults a person has listed.
- **Why:** kagent installs extra harnesses and lets anyone with write access add an agent; a single unreviewed one bypasses every grant check.
- **Check:** `tools/rebuild/rebuild.py` (verify), `policies/admission/uk8s-substrate-only.yaml` and `tests/test_substrate.py`
- **Status:** upstream-recommended, work-unverified
- **Source:** kagent v1.0.1 architecture, https://github.com/kagent-dev/kagent/tree/v1.0.1/docs/architecture, tag commit `558e3d761d8e`, checked 2026-11-30 (a Harness "selects exactly one runtime variant—kagent, Codex, Claude, or BYO").
- **Specialist:** kagent, Substrate and agentgateway

## SUB-003: On demand is proven with actors

- **MUST:** A claim that an agent runs on demand MUST be supported by the actor's own states: suspended before the call, running on a worker of the agent's own pool during it, suspended after it, the same actor for the same conversation and another actor for another one, while the worker pods stay the same.
- **Why:** Worker pods stay warm. A pod count says nothing about whether an agent was started on demand.
- **Check:** Reviewer: kagent, Substrate and agentgateway
- **Status:** upstream-recommended, work-unverified
- **Source:** Agent Substrate v1.0.1 `kubectl ate` reference, https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/reference/kubectl-ate.md, tag commit `20778a6dbb01`, checked 2026-11-30 (actor states); kagent v1.0.1 architecture, https://github.com/kagent-dev/kagent/tree/v1.0.1/docs/architecture, checked 2026-11-30 ("names one Substrate Actor").
- **Specialist:** kagent, Substrate and agentgateway

## SUB-004: Snapshot storage is protected

- **MUST:** The snapshot location MUST be private storage with encryption at rest, reached over TLS, readable only by Substrate, with a retention period and an owner; until that is shown it MUST be reported as unknown.
- **Why:** A suspended agent's files are in its snapshot. Substrate 1.0.1 lists per-actor encryption as future work.
- **Check:** Reviewer: Kubernetes security and encryption
- **Status:** upstream-recommended, work-unverified
- **Source:** Agent Substrate v1.0.1 security, https://github.com/agent-substrate/substrate/blob/v1.0.1/docs/security/security.md, tag commit `20778a6dbb01`, checked 2026-11-30 ("Future (Per-Actor Encryption)").
- **Specialist:** Kubernetes security and encryption

## SUB-005: People use their own identity for Substrate

- **MUST:** `kubectl ate` MUST be run with `--token-file` and a read-only identity that names the person or job; the right to create tokens for `ate-system/ate-client` MUST be limited to a named platform group.
- **Why:** Without the flag the tool uses a shared client identity, so nobody can tell who read or changed an actor.
- **Check:** Reviewer: Kubernetes security and encryption
- **Status:** upstream-recommended, work-unverified
- **Source:** `kubectl ate` v1.0.1 warning text, https://github.com/agent-substrate/substrate/releases/tag/v1.0.1, observed 2026-11-30 ("acting as the shared identity system:serviceaccount:ate-system:ate-client rather than as yourself").
- **Specialist:** Kubernetes security and encryption
