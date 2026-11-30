---
hide:
  - toc
---

# Agent identity: desired state

See how agents should authenticate once Microsoft Entra Agent ID is in place, and what still has to be proven.<br>
For agent builders, platform engineers, and the identity and security owners who approve the pilot.

!!! warning "This is the target"
    Agents in this repository use Kubernetes and Substrate identities today. No work tenant has run this design. Parts of Microsoft Entra Agent ID are in preview.

## In one minute

- A **blueprint** is the registration that authenticates a group of agents. It holds the credential configuration.
- An **Agent ID** is one agent's own identity, created from a blueprint. It is what we grant, audit and disable.
- A **token holder** is a small trusted service outside the agent's sandbox. It gets the agent's tokens so the agent never holds the blueprint credential.

Think of a company pass office. The blueprint is the office, the Agent ID is one person's pass, and the token holder is the desk that issues that person a pass for one door.

## Two questions, two tokens

[![Sequence showing the caller token checked before the agent, and a separate Agent ID token checked before the tool.](../images/sequences/agent-identity.svg)](../images/sequences/agent-identity.svg)

| | May this caller use this agent? | May this agent use this tool? |
| --- | --- | --- |
| Who is checked | The calling application or person | The agent's own Agent ID |
| Token is for | The A2A API | The MCP API |
| Gateway checks | Issuer, audience, caller and role | Issuer, audience, exact Agent ID, role and tool |
| Never | Forwarded to a tool | Used to call another agent |

## Now and target

| Topic | Now, in the lab | Target |
| --- | --- | --- |
| Caller | Short-lived Kubernetes service-account token | Entra token for the A2A API |
| Agent outbound | Substrate actor token, one per agent | Entra token for that agent's Agent ID |
| Who is trusted | The lab issuer | One approved Entra tenant |
| Credential | No provider credential in the sandbox | No blueprint credential in the sandbox and no stored client secret |
| Revoke one agent | Remove its route or grant | Also disable its Agent ID. Issued tokens can last until they expire |
| Acting for a person | Not in use | A separate delegated path, only where needed |

## The rules we want

1. **One Agent ID for each agent** that has its own permissions (<a href="../rules/security.html#sec-019-one-agent-id-per-agent">SEC-019</a>).
2. **One blueprint for each trust boundary.** Never share one across environments. A blueprint credential can select any of its children (<a href="../rules/security.html#sec-020-one-blueprint-per-trust-boundary">SEC-020</a>).
3. **The blueprint credential stays outside the agent.** Each agent is mapped to its Agent ID by the token holder, never by the request (<a href="../rules/security.html#sec-021-the-blueprint-credential-stays-outside-the-agent">SEC-021</a>).
4. **Check the exact Agent ID and the role together, in one expression** (<a href="../rules/security.html#sec-022-agent-id-and-role-checked-together">SEC-022</a>).
5. **App-only is the default** for alert-driven agents. A person's permissions are used only on a separate delegated route.
6. **Grant each Agent ID directly** for the pilot. Inherited application roles are unproven.
7. **Agents cannot create or change identities.** Provisioning belongs to a separate, approved identity.

## How the blueprint is authenticated

| Option | What we know | Position |
| --- | --- | --- |
| Kubernetes service account, federated straight to the blueprint | Worked in the September 2026 AKS lab. The Microsoft pages we read do not document this issuer for a blueprint | **Pilot target.** Confirm support with Microsoft before production |
| Managed identity assigned to the Azure host | Microsoft recommends a managed identity as the blueprint's federated credential. We have not tested it | Fallback if Microsoft does not support the target. Review which pods could use the host's identity |
| Kubernetes service account, then a federated managed identity, then the blueprint | Failed in the same lab with `AADSTS700231`. Microsoft says Entra-issued tokens may not be used for federated identity flows | **Do not use** |
| Client secret | Microsoft advises against it in production | **Do not use** |

## Where the token holder runs

The September lab used kagent 0.10.1, where the agent pod had its own service account. An agent on kagent 1.0.1 runs as a Substrate actor, which has none. Its warm worker pod has a service account, but no token is mounted and it is not the actor's identity. <a href="../rules/security.html#sec-004-no-credentials-in-the-sandbox">SEC-004</a> keeps credentials out of its sandbox, and Microsoft also says not to place the blueprint credential in the agent container.

So the token holder needs its own service account. It checks the agent's Substrate actor token, maps that agent to one Agent ID, and supplies the MCP token on the outbound path. Microsoft publishes a companion service that can acquire tokens. **How it connects to the Substrate outbound path is not designed or tested. This is the first thing the pilot must settle.**

## Write the gateway check as one expression

In the lab, two separate `Allow` expressions behaved as **OR**. A rogue agent that held the role got through and made a tool call. One combined expression fixed it, and both probes then returned 403.

```text
"<REQUIRED_ROLE>" in jwt.roles && jwt.oid == "<AGENT_ID_OBJECT_ID>"
```

Keep the issuer, audience, signature and lifetime checks, and the tool allowlist, as well. Microsoft advises against authorizing on the parent blueprint's ID. For a delegated token `oid` is the person, so this expression is for app-only routes.

## What the September 2026 lab showed

It ran on a disposable AKS cluster with kagent 0.10.1, a model stub and a dummy tool. The receipt is in the source repository at commit `695f2f2f`, dated 25 September 2026. It has not been rerun on the versions in this repository.

| Checked | Result |
| --- | --- |
| Service account to blueprint to Agent ID to MCP token | Passed |
| Approved caller to agent to tool | Passed |
| No token, or wrong audience | 401 |
| Caller token used on the tool route | 403 |
| Rogue agent with the same roles but another Agent ID | 403, after the policy was corrected |
| Forbidden tool | Refused before the tool server |

## Still to prove

- Agent ID availability, licensing, support and preview terms in the work tenant
- Support for federating a Kubernetes service account straight to a blueprint
- The token holder on kagent 1.0.1 and Substrate
- An agent cannot get a sibling's token
- Automatic token renewal, and refusal when a token has expired. The lab changed a Secret and restarted the pod by hand
- Disabling one Agent ID stops that agent and no other
- Audit records that join the caller, Agent ID, tool and decision
- TLS on every hop. The lab used HTTP inside the cluster
- Delegated access for a signed-in person, if it is needed

Templates, SecureAgent and charts stay as they are until the pilot passes.

[Entra handshake](handshake.md) · [Workload identity](workload-identity.md) · [Tool grants](tool-grants.md) · <a href="../docs/ENTRA-AUTH-MIGRATION.html">Rollout plan</a>

??? note "Sources"
    Microsoft Learn, checked 30 November 2026: [blueprints](https://learn.microsoft.com/en-us/entra/agent-id/agent-blueprint), [create a blueprint](https://learn.microsoft.com/en-us/entra/agent-id/create-blueprint), [app-only flow](https://learn.microsoft.com/en-us/entra/agent-id/agent-autonomous-app-oauth-flow), [token claims](https://learn.microsoft.com/en-us/entra/agent-id/agent-token-claims), [inheritable permissions](https://learn.microsoft.com/en-us/entra/agent-id/configure-inheritable-permissions-blueprints), [token companion service](https://learn.microsoft.com/en-us/entra/agent-id/microsoft-entra-sdk-for-agent-identities) and [workload identity federation](https://learn.microsoft.com/en-us/entra/workload-id/workload-identity-federation).
