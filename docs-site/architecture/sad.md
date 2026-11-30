---
hide:
  - toc
---

# Agent-as-a-Service solution architecture (SAD)

Read the service design and the decisions each owner makes at onboarding and runtime.<br>
For application teams, platform operators, and tool and data owners.

![Solution architecture showing the team request, shared gateway and runtime, and separate tool and model routes.](../images/system-overview.svg)

The service allows several teams to run task-specific agents with a shared controller. Each team requests an agent, a supported runtime, named callers and the tools and skills it needs. The team owns the agent behaviour and where the agent fits in its workflow. Platform operators own shared infrastructure and the controls that each agent inherits. Tool and data owners approve access and enforce it at the destination.

| Stage | Design | Accountable owner |
| --- | --- | --- |
| Register | Submit the team, namespace, runtime, tools, skills and caller identities in a reviewed change. | Application team and onboarding owner |
| Compose | KRO expands the approved request. Platform policy constrains what teams can change. | Platform operator |
| Invoke | The gateway verifies the caller and authorizes the route to the named agent. | Gateway and agent service owners |
| Use tools | Approved bindings name each operation. The gateway checks the agent identity and the backend checks resource access. | Tool and data owners |
| Use skills | Load reviewed instructions from a pinned artifact and record their version. | Catalog and agent owners |
| Operate | Correlate the request, deployed version, tool calls and result. Route approved writes through an authorized workflow and review where required. | Service and workflow owners |

## One request in sequence

[![Sequence of one agent task with the caller check, the tool grant check, both refusals and the returned answer.](../images/sequences/end-to-end.svg)](../images/sequences/end-to-end.svg)

## Adding an agent in sequence

[![Sequence of an agent request through Git review, KRO, admission policy and acceptance tests.](../images/sequences/onboarding.svg)](../images/sequences/onboarding.svg)

[Sequence diagrams for every agent](sequences.md) · [What the agents do](../agents-explained.md)

## Agent identity target

The target gives each agent its own Entra Agent ID under a blueprint for its trust boundary. The layer 2 drawings below predate that decision and show the earlier proposal. [Read the desired state](../security/agent-identity.md).

[![Sequence showing a caller token checked before the agent and a separate Agent ID token checked before the tool.](../images/sequences/agent-identity.svg)](../images/sequences/agent-identity.svg)

## Design layers

These are the original SAD drawings. They show the proposed design, with each layer adding to the one before. Select a drawing to open it full size. [What is proven](../proof.md) states which controls ran.

### Layer 1: signed caller tokens

The gateway validates the caller token and authorizes the requested agent.

[![Layer 1: signed caller tokens. The gateway validates the caller token and authorizes the requested agent.](../handbook/architecture-layers/01-jwt.svg)](../handbook/architecture-layers/01-jwt.svg)

### Layer 2: Entra workload identity

A federated workload gets short-lived tokens for each destination.

[![Layer 2: Entra workload identity. A federated workload gets short-lived tokens for each destination.](../handbook/architecture-layers/02-entra-workload-identity.svg)](../handbook/architecture-layers/02-entra-workload-identity.svg)

### Layer 2 in detail: the identity handshake

The steps that exchange a projected assertion for a destination token.

[![Layer 2 in detail: the identity handshake. The steps that exchange a projected assertion for a destination token.](../handbook/architecture-layers/02a-entra-handshake.svg)](../handbook/architecture-layers/02a-entra-handshake.svg)

### Layer 3: observability

Gateway, agent and tool signals join one trace.

[![Layer 3: observability. Gateway, agent and tool signals join one trace.](../handbook/architecture-layers/03-observability.svg)](../handbook/architecture-layers/03-observability.svg)

### Layer 4: evaluation

Release cases and runtime checks produce reviewable evidence.

[![Layer 4: evaluation. Release cases and runtime checks produce reviewable evidence.](../handbook/architecture-layers/04-evaluation.svg)](../handbook/architecture-layers/04-evaluation.svg)

[Step through the layers interactively](../handbook/architecture-layers/index.html)

[Components](components.md) · [Deployment](deployment.md) · [Identity](../security/caller.md) · [Isolation](../security/isolation.md) · [Lab evidence](../proof.md)

??? note "Design layers and acceptance"
    1. Establish the shared gateway and runtime.
    2. Require a signed caller token, scoped to the route and checked independently of the worker's outbound identity.
    3. For a tenant that uses Entra, verify its identity and token exchange in that tenant.
    4. Use the reviewed catalog for versioned skills and approved tools.
    5. Test permitted and denied requests on the exact revision before promotion.
    6. Join task and policy signals without recording credentials or unrelated business data.
    7. Save readiness, an allowed invocation and a backend receipt, plus matched denial and revocation results.

    The diagram presents the service design. The evidence page states which controls ran in the chart lab and what still needs a rollout receipt.
