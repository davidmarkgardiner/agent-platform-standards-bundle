# Caller authentication at the gateway

See how the gateway decides whether a caller can start a task.<br>
For developers sending requests and reviewers checking route access.

![A caller gets a signed token. The gateway verifies its public key, intended audience and lifetime, then allows or refuses the route.](../images/caller-auth.svg)

A JSON Web Token (JWT) carries signed facts about who created it, who is calling, which service it is for and when it expires. The gateway checks the signature against the issuer's public keys, the expected issuer, the audience and the lifetime. The route then allows only its authorized caller identities. These are separate decisions. An otherwise valid token for another agent can still be refused.

Send the token on the HTTPS request to the named route. The lab uses short-lived service-account tokens for its test callers. Keep the caller token separate from the worker's [outbound tool token](tool-grants.md).

??? note "Evidence"
    `evidence/stack-proof.md` records no-token, changed-signature, wrong-audience, wrong-path and authorized checks. See [what is proven](../proof.md) and the <a href="../docs/AKS-PROOF.html">managed-profile replay</a> for the release boundary.
