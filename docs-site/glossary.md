# Glossary

Look up the platform terms used in the tour and diagrams.<br>
For engineers and reviewers new to the service.

| Term | Meaning here |
| --- | --- |
| [A2A](architecture/protocols.md) | Agent-to-Agent, the protocol used to submit and track a task. A human-facing app can also use it. |
| Agentgateway | The gateway implementation that receives caller or tool requests, checks policy and routes the request. |
| [Agent ID](security/agent-identity.md) | One agent's own identity in Microsoft Entra, created from a blueprint. A target, not in use yet. |
| [Actor](architecture/substrate.md) | One conversation with an agent, in its own sandbox, resumed on demand. Its signed token is for an outbound destination. |
| Admission policy | A Kubernetes check that rejects a resource before it can be created or changed. |
| Audience | The intended recipient of a token. A token for one service is refused at another. |
| [Blueprint](security/agent-identity.md) | The Entra registration that authenticates a group of Agent IDs and holds their credential configuration. |
| Catalog | Reviewed entries for agents, tools, skills and model routes, with declared access and provenance. |
| CNI | The Kubernetes network plugin. It must enforce the NetworkPolicy rules the platform relies on. |
| Controller | A Kubernetes service that manages resources. The kagent controller also starts and tracks agent tasks. |
| Entra | Microsoft's identity service. Its federation and token exchange are a separate target-environment acceptance step. |
| Gateway API | Kubernetes resource types for expressing listeners and routes. |
| GitOps | Applying reviewed configuration from Git and keeping the declared and running state aligned. |
| Helm chart | A package of Kubernetes resources and the settings used to render them. |
| Ingress | The entry point through which traffic reaches the cluster. It may sit in front of the application gateway. |
| Istio | The service mesh. It supplies proxy identity, transport protection and authorization policies on enrolled paths. |
| JWT | JSON Web Token, a signed bundle of claims such as the caller, issuer, audience and expiry. |
| JWKS | JSON Web Key Set, an issuer's public keys used to verify a signed token. |
| kagent | The controller and resource types that run and manage agents on Kubernetes. |
| Kubernetes | The system that schedules platform workloads and applies resource and network policy. |
| KRO | Kubernetes Resource Orchestrator. It expands a reviewed request into related Kubernetes resources. |
| [MCP](architecture/protocols.md) | Model Context Protocol. The agent uses it to discover and call approved tools. |
| Model route | The gateway path and policy that identify the model provider, deployment and limits. |
| Namespace | A named scope for resources and policies in Kubernetes. |
| NetworkPolicy | A Kubernetes policy for permitted network peers and ports. The network plugin applies it. |
| OCI | A standard format for publishing images and other artifacts such as versioned skills. |
| OpenTelemetry | A standard for sending traces and other operating signals. |
| RBAC | Role-based access control. Kubernetes uses roles and bindings to decide which resources an identity may use. |
| Sandbox | An isolated execution environment for a worker. This lab uses gVisor for the worker sandbox. |
| SecureAgent | The small owner request that KRO expands into an agent and its approved supporting resources. |
| <a href="skills/index.html">Skill</a> | Reusable instructions for a task. A skill does not give a worker tool access. |
| Substrate | The runtime that assigns work to isolated workers and controls their identity and network access. |
| TLS / mTLS | TLS encrypts a connection and normally authenticates the server. Mutual TLS also authenticates the client. |
| Trace | A record of related steps in one request, used to see where it went and where it slowed or failed. |
| Workload identity | An identity for a running program, such as a Kubernetes service account. |
