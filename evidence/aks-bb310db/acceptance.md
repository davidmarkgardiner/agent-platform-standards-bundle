# Disposable AKS acceptance at bb310db

Codex accepted the disposable proof on 28 November 2026 after examining the saved
captures and source for `bb310db6371ebdbff66f85005e853211773cf15b`. The review
confirmed catalog health and seven fresh authenticated self-tests, effective
Kubernetes permissions, one isolated catalog controller mutual TLS sample, and
successful stale Kubernetes grant revocation. A separate hook capture records the
three Substrate readiness hooks passing. See the [sanitized receipts](receipts.md).

This acceptance applies only to the disposable lab and exact recorded commit.
Codex was the sole reviewer. Production gates remain open:

1. Rerun permission and release verification on the intended target and exact
   release candidate. Obtain sign-off on its evidence.
2. Verify protected DNS and the external HTTPS source for skills.
3. Verify approved external ingress from the intended client network, including
   a fresh authenticated A2A task.
4. If GitLab access is promoted, prove the authorized read, effective denial
   after grant revocation, and invalidation of the credential upstream.
5. Complete the approved Entra canary. Verify route claims, federation, sibling
   isolation, any delegated consent and caller binding, and rollback through
   existing-token expiry, including rejection of the lab issuer.
