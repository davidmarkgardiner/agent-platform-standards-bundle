# Platform requirements

See what an existing cluster must provide to run the reviewed agent stack.<br>
For an engineer or coding agent aligning a receiving repository before deploying.

Compare the receiving cluster with this inventory before rendering a candidate.
Use the exact versions and image digests in the [release lock](../versions.lock.json).
The runnable chart and the older handbook profiles cover different revisions.
Use the [chart prerequisites](../charts/uk8s-agent-stack/README.md) and
[recorded lab boundary](../evidence/stack-proof.md) for the current stack.

## Cluster capabilities

| Capability | Required input and evidence |
| --- | --- |
| Kubernetes | The fresh chart lab ran Kubernetes **v1.37.0** on kind. The separate disposable AKS receipt is limited to the historical release it records. Compatibility and admission in a receiving cluster are unproven. [Chart proof](../evidence/stack-proof.md) · [Disposable replay boundary](AKS-PROOF.md) · [Acceptance](../evidence/aks-bb310db/acceptance.md) |
| Certificate projection | The kind configuration enables the `PodCertificateRequest`, `ClusterTrustBundle` and `ClusterTrustBundleProjection` feature gates and serves `certificates.k8s.io/v1beta1` in runtime configuration. Confirm the served API and projected volumes for the exact runtime. The managed-profile preflight probes the stable `certificates.k8s.io/v1` discovery endpoint for both resource types and requires create, get, list and watch. Treat the kind config and that discovery check as profile-specific inputs. [Kind config](../cluster/kind-config.yaml) · [Certificate preflight](../scripts/stack/aks-preflight.py) · [Chart prerequisites](../charts/uk8s-agent-stack/README.md) |
| Network | A Container Network Interface (CNI) plugin must enforce Kubernetes NetworkPolicy for ingress and egress. Verify approved gateway, DNS, runtime and backend paths, and verify denial outside them. A policy object alone establishes its declaration. The chart proof records sampled drops and inconclusive cases. [Agent network policy](../templates/agent/networkpolicy.yaml) · [Runtime chart proof](../evidence/stack-proof.md) |
| Gateway and mesh | Provide the pinned Gateway API CRDs **v1.7.0**, agentgateway **v1.7.0** and the Istio capabilities used by the mesh policy. The open-source lab used Istio **1.31.4**. Check route attachment and the identity and mutual TLS of each mesh path on the receiving revision. [Release lock](../versions.lock.json) · [Chart installer](../scripts/stack/up.sh) · [Transport evidence](../evidence/stack-proof.md) |
| Composition and add-ons | The lab chart pins kagent **1.0.1** and Agent Substrate **1.0.1**. Its SecureAgent composition uses kro **0.10.0** and the committed ResourceGraphDefinition. The selected cluster must serve the APIs used by these pinned inputs and the admission policies. [Release lock](../versions.lock.json) · [SecureAgent graph](../rgd/uk8s-secure-agent.yaml) · [Admission policy](../policies/admission/uk8s-admission.yaml) |
| Worker nodes | Schedule the digest-pinned Substrate gVisor worker image on compatible nodes. Each default SecureAgent pool asks for 100 millicores and 256 MiB per worker, with a 2 GiB memory limit. Provide the configured snapshot location and enough node capacity for workers and proxies. The limited admission exception is tied to the exact worker shape, including its capabilities and `/var/lib/ate` volume. Verify scheduling, projection and deny cases before promotion. [Worker declaration](../rgd/uk8s-secure-agent.yaml) · [Admission policy](../policies/admission/uk8s-admission.yaml) · [Chart proof](../evidence/stack-proof.md) |
| Substrate signer pools | Provision the named pools in the Substrate namespace. The chart includes the signer controller. Keep signer and identity credentials in the approved secret store and verify worker, service, database and actor trust on the actual target. [Chart prerequisites](../charts/uk8s-agent-stack/README.md) · [Lab prerequisite generator](../scripts/stack/prereqs.py) |
| PostgreSQL and snapshot storage | Provide the configured database, schema-owner and separate read/write roles for Substrate and kagent, and server trust plus projected client certificates for the default chart connection. Provide the snapshot backend and atelet credentials configured in the release. The lab used the bundled PostgreSQL and RustFS setup. An alternative managed database or object store needs target evidence. [Chart values](../charts/uk8s-agent-stack/values.yaml) · [PostgreSQL setup](../scripts/stack/postgres-setup.sql) · [Chart proof](../evidence/stack-proof.md) |
| Entra Agent ID (target) | Not needed by the current stack. Before the pilot, confirm availability, licensing and preview terms in the tenant, the AKS OIDC issuer, support for a Kubernetes issuer on a blueprint, and approved blueprint boundaries, Agent IDs, API audiences and app roles. Use one blueprint per trust boundary. [Desired state](../docs-site/security/agent-identity.md) |

## Plain Kubernetes and environment-specific settings

| Shared resource contract | Configure in the receiving environment |
| --- | --- |
| Namespaces, service accounts, role and binding objects, configuration and Secret references use standard Kubernetes APIs. The template places an agent in a dedicated namespace with scoped access. [Agent template](../templates/agent/README.md) · [Kubernetes tool scopes](REAL-TOOLS.md) | Choose allowed callers, owners, contexts, namespaces and target objects. Use the approved naming convention, retain the service-account scope and test effective Kubernetes permissions. [Naming convention](../naming/CONVENTION.md) · [Settings example](../cluster/settings.example.env) · [Binding verifier](../scripts/stack/bindings-check.sh) |
| Kubernetes workload admission and NetworkPolicy enforce the declared pod and network rules with the selected control plane and CNI. Gateway, Istio, kagent, Substrate and kro resources depend on the cited add-ons. [Admission policy](../policies/admission/uk8s-admission.yaml) · [SecureAgent graph](../rgd/uk8s-secure-agent.yaml) · [Stack](STACK.md) | Set mesh revision and trust domain, injected proxy image references, gateway Service, DNS suffix and protected resolver. Validate the actual admitted worker and traffic path. [Settings example](../cluster/settings.example.env) · [Mesh compatibility rule](../rules/istio.md) · [Production gates](PRODUCTION-READINESS.md) |
| The reviewed model route and named tool grants travel with the catalog contract. [Model routes](../catalog/models.json) · [Tool catalog](../catalog/tools.json) | Supply approved endpoint and model identifiers, allowed audiences and issuers, registry and immutable skills reference, trusted roots and the referenced Secrets. The ready-to-run examples retain placeholders for environment inputs. [Settings example](../cluster/settings.example.env) · [Skills catalog](../catalog/skills.json) · [Chart values](../charts/uk8s-agent-stack/values.yaml) |

## Secret references

Keep only the references in the receiving repository. The names below describe
the checked-in defaults or their settings fields. [Chart prerequisites](../charts/uk8s-agent-stack/README.md) ·
[Stack settings](STACK.md) · [Prerequisite generator](../scripts/stack/prereqs.py)

| Purpose | Default Secret names or name settings |
| --- | --- |
| Signer, identity and egress CA | `service-dns-ca-pool`, `pod-identity-ca-pool`, `postgres-ca-pool`, `actor-id-ca-pool`, `actor-id-ca-certs`, `actor-id-jwt-pool`, `egress-mitm-ca-pool` |
| Database connection references | `substrate-postgres-owner`, `substrate-postgres-readwrite`, `kagent-postgres-owner`, `kagent-postgres-readwrite` |
| Storage | `rustfs-credentials` |
| Model, TLS and readiness | `model.existingSecret`, `gateway.existingTlsSecret`, `substrate.atenetEgress.upstreamCaSecret`, `readiness.existingCredentialsSecret` |
| Application gateway, external ingress and optional GitLab | `APP_GATEWAY_TLS_SECRET_NAME`, `PUBLIC_AGENT_TLS_SECRET_NAME`, `AGENT_LISTENER_CA_SECRET_NAME`, `GITLAB_TOKEN_SECRET_NAME` |

Before accepting a target, collect discovery, positive and denied calls,
effective permissions, transport and readiness receipts for that exact
candidate. Target identity federation, external ingress and production
acceptance remain open. [Production readiness](PRODUCTION-READINESS.md) ·
[Committed evidence](../docs-site/proof.md)
