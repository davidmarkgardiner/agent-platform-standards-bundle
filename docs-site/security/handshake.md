# Entra token handshake

Follow the planned exchange from a Kubernetes assertion to a token for one tool API.<br>
For identity owners and reviewers of the nonproduction pilot.

[![Sequence of the token holder checking the agent, authenticating to the blueprint and getting a token for that agent's Agent ID.](../images/sequences/agent-handshake.svg)](../images/sequences/agent-handshake.svg)

1. The agent calls out with its own Substrate actor token.
2. The token holder checks that token and looks up the one Agent ID assigned to the agent. The request cannot name a sibling.
3. The token holder presents its short-lived Kubernetes service-account assertion to Entra. The blueprint's registered trust must match its issuer, subject and audience.
4. Entra returns an exchange token for the selected Agent ID.
5. The token holder exchanges it for a token addressed to the approved MCP API.
6. The gateway checks the audience, the exact Agent ID, the role and the tool. The original caller token goes no further than the agent entry point.

An earlier design put a federated managed identity between the service account and the blueprint. It failed in the September 2026 lab with `AADSTS700231`. [See the options and the desired state](agent-identity.md).

This is the rollout design. Steps 1 and 2 are not designed in detail or tested. A disposable AKS lab ran steps 3 to 6 with kagent 0.10.1, with the agent pod as the token holder. The work tenant must prove all six, including denials, renewal, revocation and rollback.

??? note "Evidence"
    <a href="../docs/ENTRA-AUTH-MIGRATION.html">Entra migration plan and test cases</a> · [Lab and target evidence boundary](../proof.md)
