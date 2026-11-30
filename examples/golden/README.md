# Golden secure agents

The complete YAML of every secure agent, to compare a work repository with. The files are generated from the reviewed
catalog by `tools/rebuild/golden.py` and checked by `tests/test_rebuild.py`. They end in `.yaml.txt` so that nobody
applies the folder. They are the reference for shape and controls. Hosts, issuers, images and owners come from your environment.

**Start with [how it should look](REFERENCE.md)**: each control with its YAML, the wrong ways, the check and the result.

| Folder | What it holds | Evidence |
| --- | --- | --- |
| [kro](kro/secure-agent-graph.yaml.txt) | The kro definition, the catalog and grant objects, and the [request](kro/requests/sentinel.yaml.txt) for each agent | Rendered offline. The chart path ran in the lab |
| [platform](platform/frontdoor.yaml.txt) | The platform edge: front door, TLS listener, telemetry. The platform owner's, to compare with | Lab |
| [kagent-1.0.1](kagent-1.0.1/sentinel.yaml.txt) | Seven agents on Agent Substrate, with their catalog self-test | Lab, see [what is proven](../../docs-site/proof.md) |
| [kagent-0.9](kagent-0.9/sentinel.yaml.txt) | Two agents for the 0.9 estate | Rendered offline only |
| [rollout-tests](rollout-tests/rollout.yaml.txt) | The two Jobs every rollout must pass | Run on a throwaway kind cluster against a stub gateway on 30 Nov 2026: passed on a good one, failed on five broken ones. Not run against agentgateway |
| [entra-target](entra-target/agent-id-target.yaml.txt) | Sign-in with Entra Agent ID. **Target. Do not apply** | Not run on these versions |
| [rebuild-identity](rebuild-identity.yaml.txt) | The identity the rebuild runs as | Same test cluster, narrower than the one tested |

## Every object and why it is there

| Object | Control | Rule | How to see it working |
| --- | --- | --- | --- |
| Namespace | One agent per namespace, mesh on, Pod Security audit and warn. It enforces `privileged` for the recorded Substrate worker exception | SEC-007, SEC-010, MSH-011 | A second workload is refused by the admission policies |
| ServiceAccount | No token mounted | SEC-004 | No token file in the pod |
| ModelConfig | Model reached through its gateway with a short actor token, no key | SEC-005 | The pod holds no provider key |
| Harness, WorkerPool | Sandboxed worker (gVisor), image by digest | SEC-013 | Sandbox class and digest on the running pod |
| Agent | Skills by digest, tools by name | SEC-002 | An unlisted tool is not offered |
| RemoteMCPServer, AgentgatewayBackend | Tools only through the gateway | SEC-003, SEC-006 | A direct call to the tool server fails |
| HTTPRoute (agent, tool) | One exact path per agent, HTTPS listener | ENC-001 | Plain HTTP gets no answer |
| AgentgatewayPolicy (agent) | Strict JWT, exact caller and audience in one expression, size and rate limits | SEC-008, SEC-015, SEC-022 | 401 without a token, 403 for another caller |
| AgentgatewayPolicy (tool) | Strict JWT, exact agent, named tools | SEC-003, SEC-007 | An ungranted tool is refused |
| PeerAuthentication | STRICT mutual TLS | MSH-001 | Plaintext to the pod is refused |
| AuthorizationPolicy (two) | Allow nothing, then the gateway's identity only | MSH-002, MSH-003 | Another meshed pod is refused |
| NetworkPolicy | Default deny, then the gateway, DNS and runtime paths | SEC-006, SEC-009 | A direct call from another namespace times out |
| Job and its objects | Fresh challenge answered through the real route | STK-003 | The Job completes |

## Known differences to settle, not to copy

- The generated self-test names end in `-test` (NAM-002), and tool hosts have a server prefix (NAM-011).
- The agent route keeps the caller's token for the kagent controller (`preserveToken`). The
  [identity target](../../docs-site/security/agent-identity.md) drops it there. Decide with the gateway owner.
- The caller audience is checked in the authorization rule, so another audience gives 403 and not 401.
- The sample `uk8s-merge-request-review` skill says to post a note. Lookout has no tool that can.

## Identity for the rebuild

The [rebuild identity](rebuild-identity.yaml.txt) can read what the guard needs and delete namespaces and SecureAgents. It
cannot read Secrets or write the approval. RBAC cannot limit a namespace delete by name, so use it only through
`tools/rebuild/rebuild.py`. GitOps, not this identity, creates the agents.
