# Workload identity

See how a running service identifies itself when it reaches a downstream service.<br>
For platform engineers and reviewers responsible for identity and permissions.

![A workload uses its dedicated service account and a registered federation trust to obtain a token for the destination.](../images/workload-identity.svg)

A workload identity belongs to a running program. Use a separate identity for each independently authorized workload. Kubernetes service accounts identify lab callers and Substrate supplies a separate identity for an agent's outbound calls. A role binding grants only the Kubernetes resources the workload needs.

The Entra target uses federation. A short-lived assertion from a dedicated Kubernetes service account is exchanged for a destination-scoped token. The issuer, audience and namespace/service-account subject must match the registered trust. The downstream API still checks its own permission.

For agents, that identity becomes an Entra Agent ID under a blueprint. [See the desired state](agent-identity.md).

[Entra handshake](handshake.md) · [Per-agent tool grants](tool-grants.md) · [Proof boundary](../proof.md)

??? note "Evidence"
    <a href="../docs/ENTRA-AUTH-MIGRATION.html">Entra migration plan</a> defines the target and the pilot denial cases. A disposable lab in September 2026 proved federation and exchange on kagent 0.10.1. The current versions and the work tenant still need a replay.
