---
hide:
  - toc
---

# Protocols: MCP, A2A, AG-UI and the rest

See what each agent protocol does, which ones this platform uses and whether MCP can replace A2A.<br>
For engineers and architects choosing how a caller, an agent, a tool and a screen should talk.

| Use | Protocol |
| --- | --- |
| Give an agent a task | A2A |
| Let an agent use a tool or data source | MCP |
| Connect an agent to a live user screen | AG-UI, not adopted here |
| Let an agent describe what the screen draws | A2UI, not adopted here |

## Where each one runs

[![Sequence showing A2A from the caller to the agent, MCP from the agent to its tool server, and the model call.](../images/sequences/protocols.svg)](../images/sequences/protocols.svg)

The diagram shows the two protocols in use. The model call is an ordinary HTTPS API, outside both. Telemetry uses OpenTelemetry.

## What each protocol does

| Protocol | Who talks to whom | What it is for | Format and transport | Status here |
| --- | --- | --- | --- | --- |
| MCP, Model Context Protocol | Agent to tools and data | Find and call tools | JSON-RPC. This platform uses Streamable HTTP | In use |
| A2A 1.0, Agent2Agent | Caller or agent to agent | Submit a task, track it and get the result | JSON-RPC, gRPC or HTTP+JSON, with streaming and push notifications | In use, JSON-RPC `SendMessage` |
| AG-UI, Agent-User Interaction | Agent to user application | Live chat, progress, shared state and user input | Events over HTTP or WebSockets | Not adopted |
| A2UI 1.0 | Agent to user interface content | Describe forms and cards from components the app approves | Declarative JSON, not executable code. Works with AG-UI | Not adopted |
| ACP, Agent Client Protocol | Code editor to coding agent | Connect a coding agent to an editor | JSON-RPC over stdio. Remote support is in progress | Not adopted |
| ACP, Agent Communication Protocol | Client or agent to agent | The same job as A2A | REST | Do not adopt. It is now part of A2A |
| Agent Protocol | Client to agent | A general API for runs, tasks and steps | REST | Not adopted |

Two different protocols share the name ACP. Write the full name.

"Not adopted" means this repository has no configuration or rule for it. It does not say whether kagent or agentgateway supports it.

## Can MCP replace A2A?

For a simple call, yes. An agent can be wrapped as an MCP tool, and MCP has a Tasks extension for longer work. On this platform, keep both.

| Need | MCP | A2A |
| --- | --- | --- |
| One quick call with a defined input and output | Best fit | More than needed |
| Discovery | A list of tools | An Agent Card with skills, endpoint and authentication requirements |
| Long-running work | Tasks extension | Built in task states, from submitted to completed or failed |
| A question part way through | Elicitation, where the client supports it | Built in input-required state |
| More authentication part way through | Needs its own design | Built in auth-required state |
| A private agent behind the interface | Possible behind a tool | Designed for it |
| A tool allowlist for each agent | Enforced at the tool gateway | Not its job. The A2A route controls who may call the agent |

1. kagent serves the agents over A2A. The front-door routes and self-tests depend on it.
2. The two checks stay separate. An A2A route decides who may call an agent. An MCP grant decides which tools that agent may use. An agent exposed as a tool would turn a tool grant into permission to delegate work.
3. The wider Warden workflow checks the controller's A2A task history. A plain tool result does not carry that record.

## Which one to choose

- Caller to agent, or agent to agent: A2A. The runnable catalog uses caller to agent. Its requests do not declare sub-agents.
- Agent to Kubernetes, GitLab or another system: MCP.
- A one-shot helper that keeps no state: consider an MCP tool instead of a new agent.
- A future web application: evaluate AG-UI first. Add A2UI only if agents need to draw forms or cards.

A protocol does not make a call safe. Each path still needs the caller, grant and transport checks in [Authentication and security](../security/caller.md) and [Encryption by hop](encryption.md).

[Agent identity: desired state](../security/agent-identity.md) · [Request traffic](request-flow.md) · [Tool calls](tool-flow.md) · [Sequence diagrams](sequences.md) · [What the agents do](../agents-explained.md)

??? note "Sources and limits"
    Checked 30 November 2026: [MCP](https://modelcontextprotocol.io/specification/latest), [A2A](https://a2a-protocol.org/latest/specification/), [AG-UI](https://docs.ag-ui.com/introduction), [A2UI](https://a2ui.org/), [Agent Client Protocol](https://agentclientprotocol.com/) and [Agent Communication Protocol](https://agentcommunicationprotocol.dev/introduction/welcome). Agent Protocol was checked only in a [third-party guide](https://agentprotocol.ai/).

    The A2A specification was read in part. The MCP Tasks and authorization pages were not read. Check them before a design depends on them. Use in this platform comes from the SecureAgent composition in `rgd/` and the A2A call in `docs/CLUSTER.md`.
