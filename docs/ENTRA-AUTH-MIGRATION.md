# Entra authentication migration for AKS

This is the work rollout plan. For the [disposable AKS replay](AKS-PROOF.md),
run the application self-tests with short-lived Kubernetes service-account
tokens and verify them against the AKS issuer. The
[disposable lab receipts](../evidence/aks-bb310db/receipts.md) cover
successful self-tests at `bb310db` only. The merged head requires a fresh run.
A disposable AKS lab on 25 September 2026 (kagent 0.10.1) proved the app-only
path: token issuance, direct AKS federation to the blueprint, and gateway
authorization by Agent ID. The current revision, the Substrate runtime and the
work tenant are unverified, and on-behalf-of access has never been tested.
Validate them in an approved nonproduction tenant before cutover. The
[agent identity desired state](../docs-site/security/agent-identity.md) holds
the target and the lab results.

## Identity and enforcement

| Boundary | Target |
| --- | --- |
| Human to UI or A2A API | Tenant-specific Entra sign-in with Conditional Access. The UI client obtains an access token for the registered API audience. Agentgateway validates the configured issuer, audience, signature and lifetime, then enforces the approved delegated scope or app role and the route's access policy. |
| AKS workload to Entra | A dedicated token holder outside the agent sandbox has its own Kubernetes service account. For the pilot, federate that service account straight to the blueprint with an exact issuer, namespace, service-account subject and exchange audience. Do not put a federated managed identity in between: that chain failed in the lab with `AADSTS700231`. Confirm with Microsoft that a Kubernetes issuer is supported on a blueprint before production. A managed identity assigned to the Azure host is the documented fallback and is untested here. |
| Agent to downstream API | Use a dedicated nonproduction multi-instance blueprint for each trust boundary and a distinct Agent ID for each independently permissioned agent. Multi-instance mode is in preview. Record the blueprint client ID, application object ID, principal object ID, and each Agent ID's client and object IDs separately. The token holder maps the authenticated workload to its assigned Agent ID server-side and exchanges credentials through a supported Microsoft SDK. Grant only the scopes or app roles that identity needs, directly to that Agent ID. Inherited application roles are unproven. |
| Agent acting for a human | Use the supported on-behalf-of flow only for approved delegated tools. Validate both the user and the agent context and require consent for the downstream resource. If consent or delegation fails, deny the request. |
| Internal Kubernetes and mesh traffic | Keep Kubernetes RBAC for Kubernetes MCP, managed Istio mTLS and workload authorization for transport, and MCP tool grants for operations. Entra permission to call an API does not confer Kubernetes privileges. |
| AKS administration | Use Entra groups and scoped Azure or Kubernetes RBAC for operators. Keep deployment automation identities separate from agent runtime and blueprint provisioning identities. |

The blueprint application ID identifies the credential and configuration used
for token acquisition. Route and tool authorization must bind to the intended
user or per-agent identity and its resource permissions. Keep provisioning
privileges off agent workers. Avoid shared blueprint-level downstream grants
unless every child explicitly needs them. Use distinct blueprints for
environments and for agent groups with different trust boundaries.

## Gateway token contract

Record a policy for each pilot route with the Entra tenant ID, exact issuer and
API audience, permitted caller IDs, and required permissions. Delegated routes
require the designated `scp` value and an authorized user and client.
App-only routes require the configured app-only token indicator, an approved
client and service principal, and the exact application `roles` value. A
delegated token can also carry roles, so roles alone cannot select the
app-only policy. Verify the gateway can enforce these predicates before
exposing the canary. Combine the role and the exact Agent ID object ID in one
expression. In the September lab, separate `Allow` expressions acted as OR and
let a rogue agent through (SEC-022).

Keep the A2A API audience independent of the blueprint by default. For
approved user delegation, the client acquires a separate user assertion
addressed to the blueprint client ID. The tenant administrator grants consent for the blueprint's inheritable
downstream delegated permissions. The token holder validates both access tokens
for their own audiences and requires the same tenant and user object ID in
both before starting the on-behalf-of exchange. Keep the
A2A bearer token scoped to the A2A API and the exchanged token scoped to
its downstream resource.

## Pilot and cutover

1. The work tenant owner confirms Agent ID availability, licensing, approved
   API and SDK versions, sponsors, Conditional Access, admin consent, and
   access to audit and sign-in logs. Record the approved tenant, token holder
   ownership, gateway audiences, route permissions and per-agent tool grants.
   Settle how the token holder verifies a Substrate actor and supplies its
   token on the outbound path. Do not build the pilot until this is designed.
2. Register one read-only pilot agent and a test API. Configure the token holder's
   federated trust and test token issuance and an actual downstream call. Keep
   tokens and assertions in memory. Record only correlation IDs, identity
   references and decisions. Verify a different workload cannot exchange for
   the pilot identity, and the pilot cannot select a sibling identity or
   exceed its granted permissions.
3. Add a private Entra-only canary route. Move one authenticated A2A task from
   the lab issuer to Entra. Exercise autonomous calls first, then user
   delegation where required. Test valid access and rejection for expired
   tokens, wrong issuer or tenant, wrong audience, wrong role or scope, missing
   consent, mismatched users between the A2A token and blueprint assertion,
   and a caller or agent targeting an unapproved route or tool. Record one
   authorized delegated API call tied to the intended user, child Agent ID
   and downstream scope. Check
   that identity, policy decision and task correlate across Entra and the
   stack without recording bearer tokens. Repeat the Kubernetes RBAC and
   managed Istio transport checks.
4. Promote by route only after the work tenant owner approves the exact tested
   revision and the evidence. Disable the lab issuer on promoted routes.
   On failure, withdraw the canary route and restore the last approved
   Entra-only configuration. Remove the pilot Agent ID's resource grants and
   its dedicated federation links. Record the AKS service-account to token holder
   and blueprint trust separately from any host managed identity trust. If a
   link is approved for sharing, disable the pilot Agent ID instead of removing
   that shared link. Verify fresh issuance and access fail as intended, check
   existing tokens through expiry, and confirm unrelated identities still work.
   Confirm the lab issuer is rejected on promoted routes after cutover and after
   rollback.

Microsoft references for [blueprints](https://learn.microsoft.com/en-us/entra/agent-id/identity-platform/agent-blueprint),
[AKS workload federation](https://learn.microsoft.com/en-us/azure/aks/workload-identity-overview),
[autonomous agents](https://learn.microsoft.com/en-us/entra/agent-id/autonomous-agent-authentication-authorization-flow),
[user delegation](https://learn.microsoft.com/en-us/entra/agent-id/interactive-agent-authentication-authorization-flow),
and the [Agent ID token SDK](https://learn.microsoft.com/en-us/entra/agent-id/identity-platform/microsoft-entra-sdk-for-agent-identities).
