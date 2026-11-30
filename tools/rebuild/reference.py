"""The text of examples/golden/REFERENCE.md. golden.py fills in the YAML from the rendered Sentinel, so it cannot drift.

Each entry: anchor, title, what it is, [(kind, name ending or None)] to show, wrong ways, how to verify, rules.
"""

N = "uk8s-sentinel-investigator"
PROM = 'sum by (source_principal, connection_security_policy) (increase(istio_requests_total{{reporter="destination",{}}}[15m]))'

PARTS = (
    ("Secure agent", (
        ("request", "The request a person writes",
         "This is all an owner writes. kro turns it into every object below. Names derive from team and purpose.",
         ["REQUEST"],
         ["Writing the Agent, route or policy by hand", "A missing `tools` list. Write `[]` for none", "`*` in a tool or caller",
          "A caller that is not one exact subject"],
         [f"python3 tools/catalog/render.py request REQUEST.json --settings SETTINGS.env", f"kubectl get secureagents.kro.run {N}"],
         "`ACTIVE` and `True`. The renderer exits 1 and lists every reason a request would be refused.", "KRO-001, KRO-002, KRO-003"),
        ("namespace", "One namespace for one agent",
         "The labels put it in the mesh, select its admission policies and let it attach a route. It enforces `privileged` only "
         "for the recorded gVisor worker exception, and admission then allows exactly that worker.",
         [("Namespace", None)], ["Two agents in one namespace", "No `istio.io/rev`, or an `istio-injection` label on the AKS add-on",
                                 "Copying `privileged` to a namespace without the admission policies"],
         [f"kubectl get namespace {N} --show-labels", f"kubectl get pods -n {N}"],
         "Only the worker pod. A second pod is refused.", "SEC-007, SEC-010, MSH-005"),
        ("agent", "The agent: instructions, skills by digest, tools by name", "The prompt is data for the model. The grant is enforced elsewhere.",
         [("Agent", "-agent")], ["`tools` without a list, which can mean every tool", "A skill or image by tag", "A credential in the prompt"],
         [f"kubectl get agents.api.kagent.dev -n {N} -o wide"], "`READY True`.", "SEC-001, SEC-002, SEC-013"),
        ("model", "The model, without a key", "The actor presents a short token. The gateway holds the provider key.",
         [("ModelConfig", None)], ["`apiKeySecret` in the agent namespace", "`tokenPassthrough`", "An `http://` model URL"],
         [f"kubectl get secrets -n {N}"], "No Secret with a provider key. Names only: never use `-o`.", "SEC-004, SEC-005"),
        ("tools", "The tool server, through the gateway", "The URL is the gateway's, not the server's, with an actor token made for this agent and server.",
         [("RemoteMCPServer", None), ("AgentgatewayBackend", "k8s-reader-mcp")],
         ["The tool server's own Service URL", "One audience shared by two agents"],
         ["Call the tool server directly from another namespace"], "The connection fails.", "SEC-003, SEC-006"),
    )),
    ("Substrate", (
        ("substrate", "Its own gVisor worker pool and harness", "Worker pods stay warm. The actor is resumed on demand.",
         [("WorkerPool", None), ("Harness", None)],
         ["A shared pool", "The codex, claude or byo runtime", "An image by tag", "A sandbox class other than the reviewed one"],
         [f"kubectl get workerpools.ate.dev,harnesses.api.kagent.dev -n {N}",
          f"kubectl ate get actors -a {N} --token-file YOUR_READ_ONLY_TOKEN"],
         "One pool, one harness. An actor is `SUSPENDED` except during a task. [What it looked like](../../evidence/on-demand.md).",
         "SUB-001, SUB-003, SUB-005"),
    )),
    ("Authentication", (
        ("caller", "Who may call the agent",
         "Strict JWT, then the exact audience, issuer and subject in **one** expression, with path tricks refused.",
         [("HTTPRoute", "-agent-route"), ("AgentgatewayPolicy", "-agent-auth")],
         ["`mode: Optional` or `Permissive`", "Two `matchExpressions` under Allow. They act as OR", "Only a role, or only an audience",
          "A route with no policy attached", "A path prefix shared by two agents"],
         [f"kubectl get agentgatewaypolicies.agentgateway.dev -n {N}", "The two rollout test Jobs"],
         "Accepted and attached. No token 401, damaged token 401, other audience 401 or 403, another caller 403, approved caller "
         "completes a task. HTTP 200 is not enough: read the task state.", "SEC-008, SEC-015, SEC-022, RBD-006"),
        ("tool-auth", "Which agent may use which tool",
         "The route checks the agent. The backend policy checks the agent again, and the tool name.",
         [("AgentgatewayPolicy", "k8s-reader-mcp-auth"), ("AgentgatewayPolicy", "k8s-reader-mcp-tools")],
         ["A Deny list", "A tool name pattern", "A policy that names the tool and not the agent"],
         ["Call one granted and one ungranted tool as the agent"],
         "The granted one answers. The ungranted one is refused by the gateway, before the server.", "SEC-003, SEC-007"),
    )),
    ("Encryption", (
        ("mtls", "Istio: strict mutual TLS",
         "Both sides prove who they are with a certificate. It is namespace-wide and has no port exception.",
         [("PeerAuthentication", None)], ["`PERMISSIVE` without an end date", "`portLevelMtls` that disables a port", "A second policy with a selector"],
         ["kubectl get peerauthentications.security.istio.io -A",
          "Prometheus: " + PROM.format('destination_workload_namespace=~"kagent|uk8s-tools-.*"')],
         "The gateway's calls to the controller and the tool servers are `mutual_tls` with the gateway's principal. The "
         "controller's runtime callbacks are outside the mesh and show `none`: no `/agents/` request may. Do not look for the "
         "agent's own namespace here: its worker ports use Substrate's TLS, so it has no rows. No rows for the controller or "
         "the tools means nothing was observed, so `UNKNOWN`.", "MSH-001, ENC-002"),
        ("mesh-auth", "Istio: allow nothing, then one identity", "The first policy refuses everyone. The second admits the gateway's identity only.",
         [("AuthorizationPolicy", "allow-nothing"), ("AuthorizationPolicy", "allow-gateway")],
         ["An ALLOW policy with no `from`", "A namespace or `*` as the principal", "No allow-nothing policy"],
         ["Call the pod from another meshed pod"], "403, with `rbac_access_denied` in the proxy log.", "MSH-002, MSH-003"),
        ("network", "Kubernetes: default deny", "The network refuses what the mesh does not see, such as a pod without a sidecar.",
         [("NetworkPolicy", "default-deny"), ("NetworkPolicy", "allow")],
         ["Only `Ingress` in `policyTypes`", "An empty `from` or `to`", "A CNI that does not enforce NetworkPolicy"],
         ["Call the pod from a pod without a sidecar in another namespace"],
         "It times out. Show the same call succeeding from the gateway, or the timeout proves nothing.", "SEC-006, SEC-009"),
        ("worker-ports", "The one exception: Substrate's own TLS",
         "Ports 443 and 8443 of the worker carry Substrate's mutual TLS from its router, so the sidecar does not capture them. "
         "It is the only exclusion.",
         ["POOL_ANNOTATIONS"], ["Excluding any other port", "Excluding outbound traffic", "`sidecar.istio.io/inject: \"false\"` on the worker"],
         [f"kubectl get workerpools.ate.dev -n {N} -o yaml"], "Exactly `443,8443`.", "MSH-011, ENC-002"),
    )),
)

HOPS = """| Hop | Protected by | Where it is defined | Evidence so far |
| --- | --- | --- | --- |
| Caller to public front door | HTTPS | [front door](platform/frontdoor.yaml.txt) | Lab |
| Front door to agentgateway | Verified TLS, new connection | [front door](platform/frontdoor.yaml.txt), DestinationRule | Lab |
| Caller or rollout test to agentgateway | HTTPS listener | [listener](platform/app-listener.yaml.txt) | Lab |
| agentgateway to kagent controller | Istio mutual TLS, gateway identity required for `/agents/*` | [chart hardening](../../charts/uk8s-agent-stack/templates/kagent-hardening.tpl) | Lab. The port stays PERMISSIVE for runtime callbacks |
| Substrate router to worker | Substrate mutual TLS on 443 and 8443 | WorkerPool annotations below | Lab. Outside Istio |
| Agent to tool gateway | HTTPS through Substrate egress, actor token | RemoteMCPServer below | Lab |
| agentgateway to tool server | Istio mutual TLS | [tool egress](../../policies/network/uk8s-tool-egress.yaml) and the mesh policies | Lab, sampled |
| Agent to model gateway | HTTPS, actor token | ModelConfig below | Lab. An older lab had plain HTTP here |
| Model gateway to provider | HTTPS | [chart model route](../../charts/uk8s-agent-stack/templates/model.tpl) | Check on your platform |
| Keys (JWKS) to agentgateway | HTTPS with a pinned CA | [chart](../../charts/uk8s-agent-stack/templates/jwks-backends.tpl) | Lab. It was HTTP before 28 Nov |
| Snapshots to object storage | **Unknown.** Ask the owner | SNAPSHOT_LOCATION | None (SUB-004) |
| Telemetry | Istio mutual TLS to the collector | [telemetry](platform/telemetry.yaml.txt) | Lab, partly |
"""

INTRO = """# How it should look

This is how a secure agent is built, authenticated and encrypted, and how to check each part. Use it with the
[rebuild skill](../../skills/rebuild-second-cluster/SKILL.md).

*Generated by `tools/rebuild/golden.py` from the rendered Sentinel. Do not edit. The text is in `tools/rebuild/reference.py`.*

Every part has the YAML, the wrong ways to do it, and a check with the result to expect. A part is done when you have seen
the result, not when the YAML matches. Write `UNKNOWN` for anything you could not see.

## Map

| You need | Look at |
| --- | --- |
| The request an owner writes, for all seven agents | [kro/requests](kro/requests/sentinel.yaml.txt) |
| The kro definition that turns it into objects | [kro/secure-agent-graph.yaml.txt](kro/secure-agent-graph.yaml.txt) |
| The catalog, grant matrix and admission that limit it | [kro/catalog-objects.yaml.txt](kro/catalog-objects.yaml.txt) |
| The complete result, for all seven agents | [kagent-1.0.1](kagent-1.0.1/sentinel.yaml.txt) |
| The edge: public front door, TLS listener, telemetry | [platform](platform/frontdoor.yaml.txt) |
| Admission: worker shape, provenance, mesh | [uk8s-admission](../../policies/admission/uk8s-admission.yaml) |
| Admission: Substrate only | [uk8s-substrate-only](../../policies/admission/uk8s-substrate-only.yaml) |
| Network fence around kagent | [kagent-fence](../../policies/network/kagent-fence.yaml) |
| Wrong YAML that the checkers must refuse | `tests/fixtures/manifests/bad/`, one folder per rule |
| Rollout tests | [rollout-tests](rollout-tests/rollout.yaml.txt) |
| Where sign-in goes next | [entra-target](entra-target/agent-id-target.yaml.txt), a target, not to apply |

The platform, admission and network files belong to the platform owner. Compare them and report. Do not apply them.

## Every hop

Encryption is per connection. Fill in a copy of this table for the second cluster, with what you observed.

"""

VERIFY = """## The order to check in

1. Offline: `rebuild.py compare`, then `python3 tools/check_manifests.py DIR` and the naming and schema checks.
2. Ready: SecureAgent `ACTIVE`, Agent ready, worker pod ready.
3. Allowed: the approved caller completes a task. If this fails, no refusal below proves anything.
4. Refused: the rollout tests, an ungranted tool, another agent's token.
5. Encrypted: the Prometheus rows for each hop, after step 3 sent traffic.
6. Isolated: direct calls to the pod, the controller and the tool server fail, next to one that works.
7. On demand: actor states.
8. `rebuild.py verify`, for the receipt.

## When it does not work

| You see | Usually | Do not |
| --- | --- | --- |
| 401 with a token | Wrong issuer, unreachable JWKS, or an expired token | Set `Optional` |
| 403 for the approved caller | Audience or subject differs by a character | Add a second expression |
| HTTP 200 and no answer | The task failed. A model limit (429) looks like this | Count it as a pass |
| Timeout, not a refusal | NetworkPolicy, or a missing path to the controller on 8083 | Open the namespace |
| Agent never Ready | Golden snapshot not built: image, skill digest or egress | Remove the skill |
| `UnknownIssuer` on a tool call | The gateway certificate's CA is not in Substrate's egress trust | Turn off verification |
| Pod refused at admission | The worker image or proxy image differs from the pinned one | Set the policy to Warn |
| kro reports a name that changed | The name does not equal `uk8s-<team>-<purpose>` | Rename a live resource |
"""
