# What is proven

See which paths were exercised in the lab and which still need a target-environment receipt.<br>
For reviewers deciding what the current evidence can support.

| Area | Observed in the lab | Still open |
| --- | --- | --- |
| Fresh chart build | Seven agents reached Active and passed self-tests. Helm readiness hooks passed for models, the real tool catalog and the agent task after a fix. | A fresh replay of the managed-profile candidate, with its exact revision and sanitized receipts. |
| Authorized requests | Seven front-door tasks completed. Four agents made their own tool calls through the gateway. The lab verified both valid access and refusals for invalid or out-of-scope requests. | Production ingress and production callers. |
| Tools | Lookout read one merge request through the gateway. The GitLab proof refused write and ungranted operations against a matched read control. The Kubernetes tool grant was exercised using real API data. | Work credentials, target ownership, and any authorized real write workflow. |
| Transport | The hardened chart lab sampled controller agent-route mTLS and gateway-to-tool mTLS for the GitLab and Kubernetes servers. The older lab reported a plaintext model route. | Complete target hop-by-hop evidence. Runtime callbacks have their own transport and acceptance needs. |
| Evaluation and operations | The latest chart receipt has 11 of 11 functional checks passing. The connectivity matrix recorded 176 pass, 0 fail, 26 inconclusive and 5 skipped. The defensive probe run recorded 26 pass, 0 fail, 3 inconclusive and 18 skipped. One gateway trace was observed in the lab. | Inconclusive and skipped coverage, full telemetry correlation, global model budgets and target rollout sign-off. |
| Identity | Lab short-lived caller and actor tokens were used for allowed and denied requests. Separately, a September 2026 AKS lab on kagent 0.10.1 proved app-only [Agent ID](security/agent-identity.md) access and refusals. | Agent ID on the current versions, the Substrate token holder, automatic renewal, delegated access and everything in the work tenant. |

## Separate disposable managed-mesh run

The saved managed-mesh run showed seven agent self-tests, the three readiness hooks,
effective Kubernetes permissions and removal of a stale grant. It sampled mutual TLS
on one catalog controller call in the optional profile. That run covers its recorded
lab revision only. The integrated candidate needs a new run. Production permissions,
protected DNS, external ingress, any promoted GitLab access and the Entra canary remain open.

??? note "Evidence"
    - <a href="evidence/aks-bb310db/acceptance.html">Disposable lab acceptance and exact revision</a>.
    - `evidence/stack-proof.md`, chart hardening and chart-path suites rerun, 29 Nov 2026.
    - `evidence/real-tools.md` and `evidence/gitlab-tool.md`, separate earlier lab tool receipts.
    - `evidence/http-hops.md`, the earlier replica transport findings.
    - <a href="docs/AKS-PROOF.html">Managed mesh profile</a> and <a href="docs/ENTRA-AUTH-MIGRATION.html">Entra migration plan</a>.
