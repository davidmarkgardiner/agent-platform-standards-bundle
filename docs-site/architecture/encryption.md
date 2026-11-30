# Encryption hop by hop

See where connections are encrypted, where plaintext is known, and where evidence is still due.<br>
For reviewers checking the transport of a specific release.

![Ten numbered connection groups. The caller and optional ingress connect to the gateway and controller. The worker calls tools and models on separate routes. Other lines represent agent-to-agent calls, identity and telemetry.](../images/encryption-hops.svg)

TLS protects a connection and normally verifies the server. Mutual TLS (mTLS) also verifies the client. Review each connection separately. When a proxy terminates TLS, the next connection has its own protection.

| Hop | Connection | Chart lab and target notes |
| --- | --- | --- |
| H1 | Caller to ingress or directly to the application listener | Verified HTTPS in the chart lab, including refusal with an untrusted certificate authority. If a separate edge exists, test it from the real client network. |
| H2 | Ingress to agentgateway | The chart lab front-door setup uses HTTPS to the application gateway. On a direct listener path this hop is absent. On other ingress paths verify routing and certificate validation separately. |
| H3 | Agentgateway to agent or controller | The hardened chart lab observed Istio mTLS on selected controller agent routes. The explicitly enabled disposable baseline uses restricted plaintext HTTP on port 8083. Its optional controller profile has one earlier mTLS sample. The integrated managed chart defaults to controller mTLS and needs its own deployment evidence. Substrate's router-to-worker tunnel uses its own mTLS. Controller runtime callbacks still have their separate transport, including plaintext HTTP on the internal callback connection where configured. |
| H4 | Worker to the tool gateway | Chart catalog uses verified HTTPS and a scoped actor token through Substrate egress. Four agents' calls were exercised in the chart proof. |
| H5 | Tool gateway to MCP server | Istio mTLS was observed on the real Kubernetes and GitLab chart paths. |
| H6 | MCP server to its backend | The real tool integrations use HTTPS to the Kubernetes API and the configured GitLab API. Test each backend's trust and access checks in its target environment. |
| H7 | Worker to model gateway | The chart model route uses verified HTTPS. The older shared replica model route was recorded as plaintext HTTP. |
| H8 | Model gateway to provider | The chart configures HTTPS with certificate verification. Confirm the provider and certificate behaviour for the exact deployment. |
| H9 | Agent to agent | There is no approved sibling call in the chart path. The tested sibling requests were refused and one was inconclusive. An approved future path needs its own complete review. |
| H10 | Identity keys, token exchange and telemetry | The hardened chart uses HTTPS for public key retrieval. The older lab's initial key fetch was HTTP before the fix. Entra exchange is unverified. The telemetry receipt shows a delivered trace. It does not establish TLS on every exporter, collector or storage connection. |

[Earlier traffic sequence diagrams](../handbook/traffic/encryption-sequences.html)
show the target exchanges in detail. This page describes the observed and
configured behaviour of the standards stack.

??? note "Evidence"
    - `rules/encryption.md` gives the complete hop checklist and the rule for reporting absent or unknown paths.
    - `evidence/stack-proof.md` contains the dated chart transport and function results.
    - `evidence/mesh-tls.md` and `evidence/http-hops.md` record older replica paths and fixes.
    - <a href="../docs/AKS-PROOF.html">Managed profile replay</a> records the optional controller profile and required receipts.
