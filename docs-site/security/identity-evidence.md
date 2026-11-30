# Identity evidence

See the caller and workload identity checks that ran, and the checks due on the next target.<br>
For reviewers deciding whether an identity configuration can advance.

![The gateway checks the caller's token before routing a task. The worker uses its own identity for approved outbound calls.](../images/caller-auth.svg)

The chart lab accepted signed, correctly scoped caller tokens and refused missing
tokens, wrong audiences, altered signatures and calls to an unapproved path.
Four agents made their own tool calls using their outbound identity. The
gateway and the tool backend checked different parts of that access.

A separate disposable managed-mesh run accepted seven fresh agent self-tests
and verified effective Kubernetes grants on its recorded revision. It used the
lab service-account issuer. An Entra production flow needs its own route,
federation, sibling-identity isolation, consent where it applies and rollback
evidence. Verify that old tokens expire and that the lab issuer cannot call the
Entra-only route.

A disposable AKS lab on 25 September 2026 proved the app-only Agent ID path on
kagent 0.10.1. It does not cover the current versions or the work tenant.
[Results and open items](agent-identity.md#what-the-september-2026-lab-showed).

[Caller tokens](caller.md) · [Workload identity](workload-identity.md) · [Tool grants](tool-grants.md)

??? note "Evidence"
    [Lab and production boundaries](../proof.md) ·
    <a href="../evidence/aks-bb310db/acceptance.html">Disposable acceptance</a> ·
    <a href="../docs/ENTRA-AUTH-MIGRATION.html">Entra canary and rollback plan</a>.
