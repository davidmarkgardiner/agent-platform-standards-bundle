# From the lab to work

The lab runs open-source Istio on kind and is installed by scripts. Work runs AKS with the managed Istio add-on, and deploys through
GitOps. **The Kubernetes layer should end up the same: same guarantees, shown by the same tests. How it gets there is different.**
Copy the result, not the installation. Find out how work is set up before you compare anything, and write it down.

## Must be the same

| Guarantee | Standard | Proof at work |
| --- | --- | --- |
| Every agent is a SecureAgent on Substrate, in its own namespace, on its own gVisor pool | [SUB](rules/substrate.md), [graph](examples/golden/kro/secure-agent-graph.yaml.txt) | Scan with no SUB finding; actor seen starting and suspending |
| Only named callers get in | [SEC](rules/security.md) | 200 with a completed task, 401, 403 |
| Only listed tools, through the gateway | [SEC](rules/security.md) | Listed tool works, another is refused |
| Every hop is encrypted | [ENC](rules/encryption.md), [hop table](examples/golden/REFERENCE.md#every-hop) | The method the table names for that hop |
| Default deny in and out | [golden](examples/golden/README.md) | Needed flow works, another is dropped |
| Naming and labels | [convention](naming/CONVENTION.md) | Scan with no NAM finding |
| Pinned skills, images and versions | [versions](versions.lock.json) | Digest in the live object |
| Tests travel with each agent | [rollout tests](examples/golden/rollout-tests/rollout.yaml.txt) | PASS receipt |
| Docs match the cluster | [checklist, section 6](WORK-CHECKLIST.md#6-docs-match-the-cluster-exactly) | Scheduled scan |

## Is different: translate it

"Documented" is Microsoft's documentation, read on 2026-11-30. "Check" means measure it on the cluster before relying on it.

| Subject | Lab | Work | What to do |
| --- | --- | --- | --- |
| Control plane namespace | `istio-system` | `aks-istio-system` ([documented](https://learn.microsoft.com/en-us/azure/aks/istio-deploy-addon)) | **Replace it in every NetworkPolicy.** The golden files and the SecureAgent graph say `istio-system`. Copied as they are under default deny, sidecars cannot reach istiod on 15012. The scan and `rebuild.py compare` do not catch it. Change the graph once, in a reviewed merge request |
| istiod Service and pod labels | `istiod-<revision>` | Check: Service name, and the labels `app` and `istio.io/rev` on the pods | Make the policy selector match the live labels. Same for `caAddress` in the gateway's parameters |
| Injection | `istio.io/rev` | `istio.io/rev: asm-X-Y`. `istio-injection=enabled` makes injection skip the namespace ([documented](https://learn.microsoft.com/en-us/azure/aks/istio-deploy-addon)) | MSH-005. Use the live revision. Restart a pod only through GitOps and its owner |
| Data plane mode | Sidecar | Sidecar only: no ambient ([documented](https://learn.microsoft.com/en-us/azure/aks/istio-about)) | MSH-004. Remove no sidecar to make something work |
| Version | 1.31.4 | Set by the add-on revision and by AKS releases | Record the real one. Check it against the [support policy](https://learn.microsoft.com/en-us/azure/aks/istio-support-policy) and agentgateway's own matrix |
| Mesh settings | Helm values | `istio-shared-configmap-<revision>` in `aks-istio-system`. Never edit `istio-<revision>`: the add-on reconciles it ([documented](https://learn.microsoft.com/en-us/azure/aks/istio-meshconfig)) | Platform owner's change. Before an upgrade, create the one for the new revision too |
| Field support | All | Supported, for example `outboundTrafficPolicy` and access logs. Allowed but without Azure support: `extensionProviders`, `trustDomain`, `meshMTLS`, `tlsDefaults`. Anything else is blocked ([documented](https://learn.microsoft.com/en-us/azure/aks/istio-meshconfig)) | Check each lab setting against the list. Report one that has no equivalent; do not drop it quietly |
| Resources | All | Blocked: `ProxyConfig`, `WorkloadEntry`, `WorkloadGroup`, `IstioOperator`, `WasmPlugin`. `EnvoyFilter`: allowed, outside support ([documented](https://learn.microsoft.com/en-us/azure/aks/istio-about)) | Use none of them |
| Mesh-wide mutual TLS | Root namespace `istio-system` | Root should be `aks-istio-system`. Microsoft's pages do not say what may be put there. Check | Prefer a STRICT `PeerAuthentication` in each agent and tool namespace. A mesh-wide one is the platform owner's decision |
| Trust domain | `cluster.local` | Check the SPIFFE name in a live certificate | Put the real one in every principal. A wrong one refuses everybody |
| Mesh CA | Self-signed | Self-signed or a plug-in CA from Key Vault. Changing an existing mesh is not supported ([documented](https://learn.microsoft.com/en-us/azure/aks/istio-plugin-ca)) | Record which. Do not plan a change to it here |
| Ingress | Own gateway | `aks-istio-ingress`, or something else in front. Check | Map the real path of one call, and every place TLS ends |
| Sidecar setup | Init container or CNI | Check which. It decides what Pod Security allows | Do not lower a namespace's Pod Security to make injection work. Report it |
| Network policy engine | kind | Azure, Cilium or Calico. Check | Test each rule with a denied flow. Engines differ on IP blocks, nodes and the API server. Prove, do not assume |
| DNS | CoreDNS pods | Check for LocalDNS, node-local DNS and custom forwarding | A rule that selects CoreDNS pods may not match. Allow the real resolvers only |
| Identity | Lab issuer, ServiceAccount tokens | AKS OIDC issuer and Entra | Real issuer, audience and JWKS from their owner. [Agent ID](docs-site/security/agent-identity.md) is a later step and unproven |
| Secrets and certificates | Lab Secrets, lab CA | Key Vault, External Secrets or CSI, company CA. Check | Name the source and rotation. Never put a value in Git |
| Images and charts | Public registries | Private registry, perhaps air-gapped | Mirror by digest. The digest must stay the same as the pin |
| Deployment | `scripts/` | GitOps and review | **Run the bundle's install scripts (`up.sh`, `install.sh`, `catalog-up.sh`) only against your own local cluster, never a work one.** Take the rendered objects through the normal path |
| kro | Installed by script | Check that it runs, its version, and what it may create | Merge the graph before any request. Let Flux or Argo CD own the request only: kro owns what it creates |
| Admission | ValidatingAdmissionPolicy | May be Kyverno or Azure Policy as well | Same allowed and refused cases in whichever one work uses. Not two that disagree |
| Substrate's own hops | Its own mutual TLS | The same | Istio metrics show nothing here. Use the method in the hop table |
| Certificates for Substrate | `PodCertificateRequest` and `ClusterTrustBundle` | Check that this AKS version serves both | If not, find out what V2 uses instead and report it |
| Snapshots | Lab object store | Azure storage. Check encryption, access and retention | Owner's answer, SUB rules |
| Telemetry | Lab Prometheus and Tempo | Azure Monitor, Grafana, or none | Same queries on whichever exists. With none, use the checks that need no telemetry |
| Nodes | One kind node | Node pools, taints, autoscaling, spot | Check that gVisor workers fit on the pool work chose and stay warm enough |

## How to use it

1. Copy the second table into your private notes and fill in the real value for each row, with where you read it. This is the map
   from lab to work. Do it before section 2 of the [checklist](WORK-CHECKLIST.md).
2. For each guarantee, list the lab object and the work object that provide it. They may be different kinds.
3. A row with no work object is a gap. A row with a different object that passes the same proof is **matched**.
4. Where work is stricter or better, keep it, and report it so that the standard can learn from it.
5. Never weaken a work control to look like the lab.

Nothing in the lab proves the add-on: V2 is the first place it is measured. An older disposable AKS run is in
[evidence](evidence/aks-bb310db/acceptance.md), for its own revision only.
